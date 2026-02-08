"""
Order execution module for the Bidding System.
"""

import time
import datetime
import traceback
from typing import Dict, Any, Optional
from src.utils.logger import logger
from src.utils.api_helpers import get_bid_ask_with_retry, decide_limit_price
from src.utils.csv_manager import save_order_to_csv, reset_order_details, get_csv_fieldnames


class OrderExecutor:
    """Handles order execution and tracking."""
    
    def __init__(self, redis_client, orders_csv_path: str = 'output/OMS_orders_global.csv'):
        """
        Initialize OrderExecutor.
        
        Args:
            redis_client: Redis client instance
            orders_csv_path: Path to save order CSV
        """
        self.redis_client = redis_client
        self.orders_csv_path = orders_csv_path
        self.max_quantity_per_split = 1755
        self.max_order_retries = 4
    
    def _create_leg_info(self, leg_id: str, order: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create leg information structure.
        
        Args:
            leg_id: Leg identifier
            order: Order dictionary
            
        Returns:
            Leg information dictionary
        """
        return {
            "tradingsymbol": order.get('tradingsymbol'),
            "transaction_type": order.get('transaction_type'),
            "order_type": order.get('order_type'),
            "quantity": order.get('quantity', 0),
            "filled_quantity": 0,
            "pending_quantity": 0,
            "cancelled_quantity": 0,
            "price": order.get('price'),
            "trigger_price": order.get('trigger_price'),
            "average_price": None,
            "merge_price": order.get('merge_price'),
            "order_id": None,
            "exchange_order_id": None,
            "status": "INIT",
            "status_message": None,
            "variety": order.get('variety'),
            "exchange": order.get('exchange'),
            "product": order.get('product'),
            "instrument_token": None,
            "order_timestamp": datetime.datetime.now().replace(microsecond=0).isoformat(),
            "exchange_timestamp": None,
            "error": None,
            "track_me": order.get('order_type') != getattr(order.get('kite'), 'ORDER_TYPE_MARKET', 'MARKET'),
            "last_modified_time": None,
            "modify_count": 0,
            "tag": order.get('tag'),
            "broker_id": order.get('broker_id'),
            "client_id": order.get('client_id')
        }
    
    def _place_order_chunk(self, kite, order: Dict[str, Any], qty: int, attempt: int = 0) -> Optional[str]:
        """
        Place an order chunk with retry logic.
        
        Args:
            kite: Kite API client
            order: Order dictionary
            qty: Quantity to place
            attempt: Current attempt number
            
        Returns:
            Order ID if successful, None otherwise
        """
        if attempt >= self.max_order_retries:
            return None
        
        try:
            order_id = kite.place_order(
                variety=order.get('variety'),
                exchange=order.get('exchange'),
                tradingsymbol=order.get('tradingsymbol'),
                transaction_type=order.get('transaction_type'),
                quantity=int(qty),
                product=order.get('product'),
                order_type=order.get('order_type'),
                price=order.get('price') or 0,
                trigger_price=order.get('trigger_price')
            )
            logger.info(f"Order placed successfully: {order_id}")
            return order_id
            
        except Exception as e:
            err_msg = str(e)
            logger.error(f"[Attempt {attempt + 1}] Order placement failed: {err_msg}")
            
            # Auto-fix for invalid SL Sell order
            if "Trigger price for stoploss" in err_msg:
                logger.info("Auto-fixing invalid SL Sell order - retrying as MARKET")
                order['order_type'] = getattr(kite, 'ORDER_TYPE_MARKET', 'MARKET')
                order['price'] = 0
                order['trigger_price'] = None
                
                try:
                    order_id = kite.place_order(
                        variety=order.get('variety'),
                        exchange=order.get('exchange'),
                        tradingsymbol=order.get('tradingsymbol'),
                        transaction_type=order.get('transaction_type'),
                        quantity=int(qty),
                        product=order.get('product'),
                        order_type=order['order_type'],
                        price=order['price'],
                        trigger_price=None
                    )
                    return order_id
                except Exception as e2:
                    logger.error(f"Auto-fix also failed: {e2}")
            
            # Network errors - retry
            if any(x in err_msg for x in ["Connection aborted", "Remote end closed", "redis"]):
                wait_time = 2 ** attempt
                logger.info(f"Network issue detected. Retrying in {wait_time}s...")
                time.sleep(wait_time)
                return self._place_order_chunk(kite, order, qty, attempt + 1)
            
            # Other errors - retry with backoff
            wait_time = 2 ** attempt
            time.sleep(wait_time)
            return self._place_order_chunk(kite, order, qty, attempt + 1)
    
    def execute_orders(
        self,
        kite,
        trade_id: str,
        order_dict: Dict[str, Dict[str, Any]],
        tag: Optional[str] = None
    ) -> int:
        """
        Execute multiple orders.
        
        Args:
            kite: Kite API client
            trade_id: Trade identifier
            order_dict: Dictionary of orders to execute
            tag: Optional tag for tracking
            
        Returns:
            1 if all orders successful, 0 otherwise
        """
        logger.info(f"Starting order execution for trade: {trade_id}")
        all_success = True
        
        for leg_id, order in order_dict.items():
            try:
                leg_info = self._create_leg_info(leg_id, order)
                
                # Determine limit price if needed
                if order.get('order_type') == getattr(kite, 'ORDER_TYPE_LIMIT', 'LIMIT'):
                    try:
                        bid_ask_data = get_bid_ask_with_retry(
                            kite,
                            order.get('exchange'),
                            leg_info['tradingsymbol']
                        )
                        if bid_ask_data:
                            ltp = bid_ask_data.get('last_price', 0)
                            bid = bid_ask_data.get('depth', {}).get('buy', [{}])[0].get('price', 0)
                            ask = bid_ask_data.get('depth', {}).get('sell', [{}])[0].get('price', 0)
                            
                            logger.info(f"Bid: {bid}, Ask: {ask}, LTP: {ltp}")
                            
                            price = decide_limit_price(order.get('transaction_type'), bid, ask)
                            if price:
                                order['price'] = price
                                order['trigger_price'] = price
                                leg_info['price'] = price
                                leg_info['trigger_price'] = price
                                logger.info(f"Calculated limit price: {price}")
                    except Exception as e:
                        logger.warning(f"Could not fetch bid-ask data: {e}")
                
                # Place orders with potential splitting
                order_ids = []
                total_qty = order.get('quantity', 0)
                
                while total_qty > 0:
                    qty_to_place = min(total_qty, self.max_quantity_per_split)
                    total_qty -= qty_to_place
                    
                    order_id = self._place_order_chunk(kite, order, qty_to_place)
                    
                    if order_id:
                        order_ids.append(order_id)
                        leg_info['order_id'] = order_id
                        leg_info['status'] = "COMPLETE" if order.get('order_type') == getattr(kite, 'ORDER_TYPE_MARKET', 'MARKET') else "PLACED"
                        logger.info(f"✅ Order executed: {order_id} (qty={qty_to_place})")
                        
                        # Save to CSV
                        try:
                            self._save_order_to_csv(trade_id, order_id, kite)
                        except Exception as e:
                            logger.warning(f"Error saving order to CSV: {e}")
                    else:
                        leg_info['status'] = "FAILED"
                        leg_info['error'] = f"Order failed after {self.max_order_retries} retries"
                        logger.error("❌ Order execution failed after all retries")
                        all_success = False
                        break
                
                # Update Redis
                self.redis_client.set_leg_status(trade_id, leg_id, leg_info)
                logger.info(f"[EXECUTE] {leg_id}: {leg_info['tradingsymbol']} | Status: {leg_info['status']}")
                
            except Exception as e:
                logger.error(f"Exception while executing order for {leg_id}: {e}")
                traceback.print_exc()
                all_success = False
        
        logger.info(f"Order execution completed for trade: {trade_id}")
        return 1 if all_success else 0
    
    def _save_order_to_csv(self, trade_id: str, order_id: str, kite) -> None:
        """Save order details to CSV."""
        from src.utils.api_helpers import get_bid_ask_with_retry
        
        try:
            # Fetch order history from API
            order_history = kite.order_history(order_id)[-1] if hasattr(kite, 'order_history') else {}
            
            details = reset_order_details()
            details['trade_id'] = trade_id.rstrip('_entry').rstrip('_exit')
            details['tradingsymbol'] = order_history.get('tradingsymbol')
            details['order_id'] = order_id
            details['exchange_order_id'] = order_history.get('exchange_order_id')
            details['status'] = order_history.get('status')
            details['quantity'] = order_history.get('quantity')
            details['filled_quantity'] = order_history.get('filled_quantity')
            details['average_price'] = order_history.get('average_price')
            details['transaction_type'] = order_history.get('transaction_type')
            details['order_type'] = order_history.get('order_type')
            details['exchange'] = order_history.get('exchange')
            details['variety'] = order_history.get('variety')
            details['product'] = order_history.get('product')
            details['tag'] = 'AUTOMATED_TRADE'
            
            save_order_to_csv(
                get_csv_fieldnames(),
                self.orders_csv_path,
                details
            )
        except Exception as e:
            logger.warning(f"Could not save detailed order info: {e}")
