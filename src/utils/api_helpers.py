"""
API utilities for fetching bid/ask prices and quotes.
"""

import time
import traceback
from typing import Optional, Tuple, Dict, Any


def get_bid_ask(
    kite,
    symbol: str,
    max_retries: int = 3,
    retry_delay: float = 2
) -> Tuple[Optional[float], Optional[float]]:
    """
    Retrieves the best bid and ask prices for the given symbol.
    Retries on failure due to network issues or API limits.
    
    Args:
        kite: The kite API client
        symbol: Format "exchange:symbol"
        max_retries: Number of retry attempts
        retry_delay: Delay in seconds between retries
        
    Returns:
        Tuple of (bid_price, ask_price) or (None, None) on failure
    """
    attempt = 0
    while attempt < max_retries:
        try:
            data = kite.quote(symbol)
            depth = data[symbol]['depth']
            
            if not depth.get('buy') or not depth.get('sell'):
                print(f"⚠ [{symbol}] Incomplete depth data on attempt {attempt + 1}")
                attempt += 1
                if attempt < max_retries:
                    time.sleep(retry_delay)
                continue
            
            bid = depth['buy'][0]['price']
            ask = depth['sell'][0]['price']
            print(f"✅ [{symbol}] Bid/Ask retrieved: Bid={bid}, Ask={ask}")
            return bid, ask
            
        except Exception as e:
            attempt += 1
            print(f"⚠ [{symbol}] Attempt {attempt} failed: {e}")
            if attempt >= max_retries:
                print(f"❌ [{symbol}] All {max_retries} attempts failed")
                return None, None
            time.sleep(retry_delay)
    
    return None, None


def get_bid_ask_with_retry(kite, exchange: str, tradingsymbol: str, retries: int = 3, delay: float = 1) -> Optional[Dict[str, Any]]:
    """
    Fetch bid/ask data with retry logic.
    
    Args:
        kite: The kite API client
        exchange: Exchange code (e.g., 'NFO')
        tradingsymbol: Trading symbol
        retries: Number of retry attempts
        delay: Delay between retries
        
    Returns:
        Quote data or None on failure
    """
    symbol = f"{exchange}:{tradingsymbol}"
    for attempt in range(retries):
        try:
            data = kite.quote(symbol)
            return data[symbol]
        except Exception as e:
            if attempt < retries - 1:
                print(f"Attempt {attempt + 1} failed for {symbol}: {e}")
                time.sleep(delay)
            else:
                print(f"Failed to fetch quote for {symbol} after {retries} attempts: {e}")
                raise
    return None


def fetch_quote_safe(kite, leg: Dict[str, Any], retries: int = 3, delay: float = 1) -> Optional[Dict[str, Any]]:
    """
    Safely fetch quote with retry logic.
    
    Args:
        kite: The kite API client
        leg: Leg information containing tradingsymbol
        retries: Number of retry attempts
        delay: Delay between retries
        
    Returns:
        Quote data or None on failure
    """
    symbol = f"{kite.EXCHANGE_NFO}:{leg['tradingsymbol']}"
    attempt = 0
    
    while attempt < retries:
        try:
            data = kite.quote(symbol)
            return data[symbol]
        except Exception as e:
            attempt += 1
            print(f"Attempt {attempt} failed to fetch quote for {symbol}: {e}")
            if attempt < retries:
                time.sleep(delay)
    
    print(f"Failed to fetch quote for {symbol} after {retries} attempts")
    return None


def decide_limit_price(transaction_type: str, bid: float, ask: float) -> Optional[float]:
    """
    Decide limit price based on transaction type and bid/ask.
    
    Args:
        transaction_type: 'BUY' or 'SELL'
        bid: Current bid price
        ask: Current ask price
        
    Returns:
        Calculated limit price rounded to nearest 0.05
    """
    if bid is None or ask is None or bid < 0 or ask < 0:
        return None
    
    try:
        if transaction_type == "BUY":
            # For BUY, price at 70% between bid and ask
            price = bid + (ask - bid) * 0.7
        elif transaction_type == "SELL":
            # For SELL, price at 30% between bid and ask
            price = bid + (ask - bid) * 0.3
        else:
            return None
        
        # Round to nearest 0.05
        return round(round(price / 0.05) * 0.05, 2)
    except Exception as e:
        print(f"Error calculating limit price: {e}")
        return None
