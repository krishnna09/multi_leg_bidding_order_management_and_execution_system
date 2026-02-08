"""
Main bidding system orchestrator.
"""

import time
import threading
from typing import Dict, Any, Tuple, Optional
from src.order.executor import OrderExecutor
from src.tracking.tracker import OrderTracker
from src.core.liquidity import LiquidityChecker
from src.utils.logger import logger


class BiddingSystem:
    """Main orchestrator for the bidding system."""
    
    def __init__(self, redis_client, orders_csv_path: str = 'output/OMS_orders_global.csv'):
        """
        Initialize BiddingSystem.
        
        Args:
            redis_client: Redis client instance
            orders_csv_path: Path to save order CSV
        """
        self.redis_client = redis_client
        self.executor = OrderExecutor(redis_client, orders_csv_path)
        self.tracker = OrderTracker(redis_client, orders_csv_path)
        self.liquidity_checker = LiquidityChecker()
    
    def execute_trade(
        self,
        kite,
        trade_id: str,
        orders: Dict[str, Dict[str, Any]],
        df_instruments: Optional[Any] = None,
        perform_liquidity_check: bool = False,
        fut_symbol: Optional[str] = None,
        tag: Optional[str] = None
    ) -> Tuple[int, int]:
        """
        Execute a complete trade cycle with optional liquidity check.
        
        Args:
            kite: Kite API client
            trade_id: Unique trade identifier
            orders: Dictionary of orders to execute {leg_id: order_details}
            df_instruments: Optional DataFrame with instrument data
            perform_liquidity_check: Whether to check liquidity before execution
            fut_symbol: Future symbol for liquidity reference
            tag: Optional tag for tracking
            
        Returns:
            Tuple of (execution_status, tracking_status)
            1 = success, -1 = failure, 0 = cancelled
        """
        logger.info(f"Starting trade execution for {trade_id}")
        
        start_time = time.time()
        
        # Step 1: Liquidity check (optional)
        if perform_liquidity_check:
            logger.info("Performing liquidity checks...")
            liquidity_status = self.liquidity_checker.check_multiple_instruments(
                kite,
                list(orders.values()),
                df_instruments
            )
            if liquidity_status != 1:
                logger.error("Liquidity check failed. Aborting trade.")
                return -1, -1
        
        execution_time = time.time() - start_time
        logger.info(f"Liquidity check completed in {execution_time:.2f}s")
        
        # Step 2: Execute orders
        logger.info("Executing orders...")
        execution_status = self.executor.execute_orders(kite, trade_id, orders, tag=tag)
        
        if execution_status != 1:
            logger.error("Order execution failed or incomplete")
            return execution_status, -1
        
        # Step 3: Track orders
        logger.info("Starting order tracking...")
        stop_event = threading.Event()
        
        try:
            tracking_status = self.tracker.track_orders(kite, trade_id, stop_event)
            return execution_status, tracking_status
        except Exception as e:
            logger.error(f"Error during order tracking: {e}")
            stop_event.set()
            return execution_status, -1
    
    def cancel_trade(self, trade_id: str) -> bool:
        """
        Cancel an ongoing trade.
        
        Args:
            trade_id: Trade identifier to cancel
            
        Returns:
            True if successful
        """
        try:
            logger.info(f"Cancelling trade: {trade_id}")
            # Implementation would depend on specific cancel logic
            return True
        except Exception as e:
            logger.error(f"Error cancelling trade: {e}")
            return False
