"""
Liquidity checking module for the Bidding System.
"""

import time
import traceback
from typing import Dict, Any, List
from src.utils.logger import logger
from src.utils.api_helpers import get_bid_ask


class LiquidityChecker:
    """Checks instrument liquidity based on spread."""
    
    def __init__(
        self,
        max_spread_pct: float = 0.5,
        min_spread_points: float = 1.5,
        max_attempts: int = 3
    ):
        """
        Initialize LiquidityChecker.
        
        Args:
            max_spread_pct: Maximum acceptable spread as percentage
            min_spread_points: Minimum spread in points
            max_attempts: Maximum check attempts
        """
        self.max_spread_pct = max_spread_pct
        self.min_spread_points = min_spread_points
        self.max_attempts = max_attempts
    
    def check_liquidity(
        self,
        kite,
        order: Dict[str, Any],
        df_instruments
    ) -> int:
        """
        Check if instrument is liquid.
        
        Args:
            kite: Kite API client
            order: Order dictionary with exchange and tradingsymbol
            df_instruments: DataFrame with instrument data
            
        Returns:
            1 if liquid, -1 if illiquid, 0 if fetch error
        """
        # Skip liquidity check for futures and non-NFO instruments
        if order.get('exchange') != "NFO":
            logger.info(f"Skipping liquidity check for {order.get('exchange')} instrument")
            return 1
        
        symbol = f"{order['exchange']}:{order['tradingsymbol']}"
        
        try:
            # Get strike price from instruments data
            strike_price = self._get_strike_price(order['tradingsymbol'], df_instruments)
            if strike_price is None:
                logger.error(f"Could not fetch strike price for {order['tradingsymbol']}")
                return 0
            
            # Get bid/ask prices
            bid, ask = get_bid_ask(kite, symbol)
            if bid is None or ask is None:
                logger.warning(f"Could not fetch bid/ask for {symbol}")
                return -1
            
            # Calculate spread
            spread = ask - bid
            spread_pct = (spread / strike_price) * 100
            
            logger.info(f"[Liquidity] {symbol} → Bid: {bid}, Ask: {ask}, Spread: {spread:.2f} ({spread_pct:.3f}%)")
            
            # Check liquidity criteria
            if spread > self.min_spread_points and spread_pct > self.max_spread_pct:
                logger.warning(f"❌ Instrument is illiquid (spread too high)")
                return -1
            
            logger.info(f"✅ Liquidity check passed for {order['tradingsymbol']}")
            return 1
            
        except Exception as e:
            logger.error(f"Error checking liquidity: {e}")
            traceback.print_exc()
            return 0
    
    def check_multiple_instruments(
        self,
        kite,
        orders: List[Dict[str, Any]],
        df_instruments
    ) -> int:
        """
        Check liquidity for multiple instruments with retries.
        
        Args:
            kite: Kite API client
            orders: List of order dictionaries
            df_instruments: DataFrame with instrument data
            
        Returns:
            1 if all liquid, -1 if any illiquid after max attempts
        """
        logger.info("Starting liquidity check for all instruments")
        
        for attempt in range(self.max_attempts):
            liquidity_status = []
            
            for order in orders:
                status = self.check_liquidity(kite, order, df_instruments)
                liquidity_status.append(status)
            
            if all(x == 1 for x in liquidity_status):
                logger.info(f"✅ All instruments are liquid (attempt {attempt + 1})")
                return 1
            
            logger.warning(f"⚠ Some instruments illiquid on attempt {attempt + 1}")
            if attempt < self.max_attempts - 1:
                time.sleep(0.1)
        
        logger.error("❌ Some instruments remained illiquid after all attempts")
        return -1
    
    @staticmethod
    def _get_strike_price(tradingsymbol: str, df_instruments) -> Any:
        """
        Get strike price from instruments dataframe.
        
        Args:
            tradingsymbol: Trading symbol
            df_instruments: DataFrame with instrument data
            
        Returns:
            Strike price or None
        """
        try:
            if df_instruments is None or df_instruments.empty:
                return None
            
            matching = df_instruments.loc[
                (df_instruments['exchange'] == 'NFO') &
                (df_instruments['tradingsymbol'] == tradingsymbol)
            ]
            
            if matching.empty:
                return None
            
            return int(matching['strike'].values[0])
        except Exception as e:
            logger.warning(f"Error fetching strike price: {e}")
            return None
