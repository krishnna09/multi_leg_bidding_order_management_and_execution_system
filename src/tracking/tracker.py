"""
Order tracking module for the Bidding System.
"""

import time
import datetime
import traceback
from typing import Dict, Any, Optional, Tuple
from threading import Event
from src.utils.logger import logger
from src.utils.api_helpers import fetch_quote_safe, get_bid_ask_with_retry
from src.utils.csv_manager import save_order_to_csv, reset_order_details, get_csv_fieldnames


class OrderTracker:
    """Monitors and tracks order status and pricing."""
    
    def __init__(self, redis_client, orders_csv_path: str = 'output/OMS_orders_global.csv'):
        """
        Initialize OrderTracker.
        
        Args:
            redis_client: Redis client instance
            orders_csv_path: Path to save order CSV
        """
        self.redis_client = redis_client
        self.orders_csv_path = orders_csv_path
        self.merge_wait_timeout = 30  # seconds
        self.polling_interval = 0.15  # seconds
    
    def _fetch_order_history(self, kite, order_id: str, retries: int = 5, delay: float = 1) -> Optional[Dict[str, Any]]:
        """
        Fetch order history from API.
        
        Args:
            kite: Kite API client
            order_id: Order identifier
            retries: Number of retry attempts
            delay: Delay between retries
            
        Returns:
            Order history or None on failure
        """
        for attempt in range(retries):
            try:
                order_history = kite.order_history(order_id)[-1]
                return order_history
            except Exception as e:
                logger.warning(f"Error fetching order history (attempt {attempt + 1}): {e}")
                if attempt < retries - 1:
                    time.sleep(delay)
        
        logger.error(f"Failed to fetch order history for {order_id} after {retries} attempts")
        return None
    
    def _update_leg_from_order_history(
        self,
        leg_info: Dict[str, Any],
        order_history: Dict[str, Any]
    ) -> None:
        """
        Update leg information from order history.
        
        Args:
            leg_info: Leg information to update
            order_history: Order history from API
        """
        leg_info['filled_quantity'] = order_history.get('filled_quantity')
        leg_info['pending_quantity'] = order_history.get('pending_quantity')
        leg_info['cancelled_quantity'] = order_history.get('cancelled_quantity')
        leg_info['average_price'] = order_history.get('average_price')
        leg_info['exchange_order_id'] = order_history.get('exchange_order_id')
        leg_info['status_message'] = order_history.get('status_message')
        leg_info['instrument_token'] = order_history.get('instrument_token')
        
        # Handle exchange_timestamp safely
        exchange_ts = order_history.get('exchange_timestamp')
        if exchange_ts:
            if isinstance(exchange_ts, str):
                leg_info['exchange_timestamp'] = exchange_ts
            else:
                leg_info['exchange_timestamp'] = exchange_ts.isoformat() if hasattr(exchange_ts, 'isoformat') else str(exchange_ts)
    
    def _modify_order_with_retry(self, kite, order_id: str, leg_id: str, max_retries: int = 5) -> bool:
        """
        Modify order to MARKET type with retry.
        
        Args:
            kite: Kite API client
            order_id: Order ID to modify
            leg_id: Leg identifier for logging
            max_retries: Maximum retry attempts
            
        Returns:
            True if successful
        """
        retry_delay = 1
        
        for attempt in range(max_retries):
            try:
                kite.modify_order(
                    variety=kite.VARIETY_REGULAR,
                    order_id=order_id,
                    order_type=kite.ORDER_TYPE_MARKET
                )
                logger.info(f"[MODIFY] Converted {leg_id} to MARKET")
                return True
            except Exception as e:
                logger.warning(f"[ERROR] Attempt {attempt + 1} failed to modify {leg_id}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
        
        logger.error(f"[FAIL] Could not modify {leg_id} after {max_retries} attempts")
        return False
    
    def _cancel_order_with_retry(self, kite, order_id: str, leg_id: str, max_retries: int = 5) -> bool:
        """
        Cancel order with retry.
        
        Args:
            kite: Kite API client
            order_id: Order ID to cancel
            leg_id: Leg identifier for logging
            max_retries: Maximum retry attempts
            
        Returns:
            True if successful
        """
        for attempt in range(max_retries):
            try:
                kite.cancel_order(
                    variety=kite.VARIETY_REGULAR,
                    order_id=order_id
                )
                logger.info(f"[CANCEL] Cancelled pending leg: {leg_id}")
                return True
            except Exception as e:
                attempt += 1
                logger.warning(f"[ERROR] Attempt {attempt} failed to cancel {leg_id}: {e}")
                if attempt < max_retries:
                    time.sleep(1 * attempt)
        
        logger.error(f"[ERROR] Could not cancel {leg_id} after {max_retries} attempts")
        return False
    
    def _reverse_completed_legs(
        self,
        kite,
        completed_legs: Dict[str, Dict[str, Any]],
        tag: str = "REVERSE"
    ) -> Dict[str, list]:
        """
        Place reverse orders for completed legs.
        
        Args:
            kite: Kite API client
            completed_legs: Dictionary of completed legs
            tag: Tag for logging
            
        Returns:
            Dictionary mapping leg_id to reverse order IDs
        """
        reverse_orders = {}
        
        for leg_id, leg in completed_legs.items():
            reverse_transaction_type = (
                kite.TRANSACTION_TYPE_BUY if leg.get('transaction_type') == kite.TRANSACTION_TYPE_SELL
                else kite.TRANSACTION_TYPE_SELL
            )
            
            qty_remaining = leg.get('quantity', 0)
            reverse_orders[leg_id] = []
            
            while qty_remaining > 0:
                place_qty = min(1755, qty_remaining)
                max_retries = 3
                
                for attempt in range(max_retries):
                    try:
                        order_id = kite.place_order(
                            variety=kite.VARIETY_REGULAR,
                            exchange=kite.EXCHANGE_NFO,
                            tradingsymbol=leg.get('tradingsymbol'),
                            transaction_type=reverse_transaction_type,
                            quantity=place_qty,
                            product=kite.PRODUCT_MIS,
                            order_type=kite.ORDER_TYPE_MARKET
                        )
                        logger.info(f"[{tag}] ✅ Reverse trade placed: {leg_id} | Qty: {place_qty} | Order: {order_id}")
                        reverse_orders[leg_id].append(order_id)
                        break
                    except Exception as e:
                        logger.warning(f"[{tag}] ⚠ Attempt {attempt + 1} failed: {e}")
                        if attempt >= max_retries - 1:
                            logger.error(f"[{tag}] ❌ All {max_retries} attempts failed for {leg_id}")
                            reverse_orders[leg_id].append(f"ERROR: {e}")
                        else:
                            time.sleep(2)
                
                qty_remaining -= place_qty
        
        return reverse_orders
    
    def track_orders(
        self,
        kite,
        trade_id: str,
        stop_event: Event
    ) -> int:
        """
        Main order tracking loop.
        
        Args:
            kite: Kite API client
            trade_id: Trade identifier
            stop_event: Threading event to stop tracking
            
        Returns:
            1 if successful, -1 on error, output dict on exit
        """
        logger.info(f"[TRACK] Starting tracking for {trade_id}")
        
        try:
            all_legs = self.redis_client.get_all_legs(trade_id)
            if not all_legs:
                logger.error(f"[TRACK] No legs found for {trade_id}")
                return -1
        except Exception as e:
            logger.error(f"[TRACK] Redis read failed: {e}")
            return -1
        
        merge_price = None
        sl_transaction_type = None
        
        # Extract merge_price and transaction type
        for leg in all_legs.values():
            if leg.get('merge_price') is not None:
                merge_price = leg['merge_price']
            if leg.get('track_me'):
                sl_transaction_type = leg.get('transaction_type')
        
        if merge_price is None:
            logger.warning("[TRACK] No merge_price defined")
            return -1
        
        start_time = None
        
        while not stop_event.is_set():
            try:
                all_legs = self.redis_client.get_all_legs(trade_id)
                if not all_legs:
                    break
                
                complete_legs = {k: v for k, v in all_legs.items() if v.get('status') == 'COMPLETE'}
                pending_legs = {k: v for k, v in all_legs.items() if v.get('status') == 'PLACED' and v.get('track_me')}
                
                # Update complete legs with missing average_price
                for leg_id, leg in complete_legs.items():
                    if leg.get('average_price') is None and leg.get('order_id'):
                        try:
                            order_history = self._fetch_order_history(kite, leg['order_id'])
                            if order_history and order_history.get('status') == 'COMPLETE':
                                self._update_leg_from_order_history(leg, order_history)
                                self.redis_client.set_leg_status(trade_id, leg_id, leg)
                                logger.info(f"[FIX] Updated missing average_price for {leg_id}: {leg.get('average_price')}")
                        except Exception as e:
                            logger.warning(f"[ERROR] Could not fetch average_price for {leg_id}: {e}")
                
                # Calculate total price and check merge condition
                valid_merge = True
                total_price = 0
                
                for leg_id, leg in all_legs.items():
                    ltp = None
                    if leg.get('status') == 'COMPLETE' and leg.get('track_me'):
                        if leg.get('average_price') is None:
                            valid_merge = False
                            logger.warning(f"Valid merge: False (missing average_price for {leg_id})")
                            break
                        total_price += leg.get('average_price', 0)
                    elif leg.get('track_me'):
                        try:
                            quote = fetch_quote_safe(kite, leg)
                            if quote:
                                ltp = quote.get('last_price')
                                total_price += ltp
                            else:
                                valid_merge = False
                                logger.warning("Valid merge: False (no quote)")
                                break
                        except Exception as e:
                            logger.warning(f"Failed to fetch quote: {e}")
                            valid_merge = False
                            break
                
                # Check merge price condition
                if valid_merge and sl_transaction_type:
                    fair_merge = False
                    if sl_transaction_type == kite.TRANSACTION_TYPE_SELL:
                        fair_merge = total_price <= merge_price
                    elif sl_transaction_type == kite.TRANSACTION_TYPE_BUY:
                        fair_merge = total_price >= merge_price
                    
                    if fair_merge:
                        logger.info(f"[MERGE] Merge threshold met. Converting pending legs to MARKET")
                        for leg_id, leg in pending_legs.items():
                            self._modify_order_with_retry(kite, leg.get('order_id'), leg_id)
                            time.sleep(0.5)
                            
                            try:
                                order_history = self._fetch_order_history(kite, leg.get('order_id'))
                                if order_history and order_history.get('status') == 'COMPLETE':
                                    self._update_leg_from_order_history(leg, order_history)
                                    self.redis_client.set_leg_status(trade_id, leg_id, leg)
                            except Exception as e:
                                logger.warning(f"Error updating leg status: {e}")
                                time.sleep(1)
                        
                        return 1
                    
                    elif len(complete_legs) > 1:
                        if start_time is None:
                            start_time = datetime.datetime.now()
                            logger.info(f"[START TIME] Waiting for merge within {self.merge_wait_timeout}s")
                        elif (datetime.datetime.now() - start_time).total_seconds() > self.merge_wait_timeout:
                            logger.info(f"[MERGE TIMEOUT] Merge price not hit. Exiting and reversing all")
                            self._reverse_completed_legs(kite, complete_legs, tag="TRACK")
                            for leg_id, leg in pending_legs.items():
                                self._cancel_order_with_retry(kite, leg.get('order_id'), leg_id)
                            return 0
                
                # Exit condition - all pending legs complete
                if not pending_legs:
                    logger.info(f"[COMPLETE] All trackable legs completed for {trade_id}")
                    return 1
                
                time.sleep(self.polling_interval)
                
            except Exception as e:
                logger.error(f"Error in tracking loop: {e}")
                traceback.print_exc()
                time.sleep(1)
        
        logger.info(f"[TRACK] Tracking stopped for {trade_id}")
        return -1
