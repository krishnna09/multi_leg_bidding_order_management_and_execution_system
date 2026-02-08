"""
CSV utilities for saving and managing order data.
"""

import os
import csv
import datetime
from pathlib import Path
from typing import Dict, Any, List


def reset_order_details() -> Dict[str, Any]:
    """
    Create a reset order details dictionary.
    
    Returns:
        Dictionary with all order detail fields initialized to None
    """
    return {
        "trade_id": None,
        "tradingsymbol": None,
        "order_timestamp": None,
        "exchange_timestamp": None,
        "order_id": None,
        "exchange_order_id": None,
        "status": None,
        "status_message": None,
        "order_type": None,
        "transaction_type": None,
        "quantity": None,
        "filled_quantity": None,
        "pending_quantity": None,
        "cancelled_quantity": None,
        "price": None,
        "average_price": None,
        "variety": None,
        "exchange": None,
        "product": None,
        "bid": None,
        "ask": None,
        "order_stage": None,
        "slippage": None,
        "tag": None,
        "broker_id": None,
        "client_id": None
    }


def save_order_to_csv(
    fieldnames: List[str],
    filename: str,
    order_details: Dict[str, Any]
) -> bool:
    """
    Save order details to CSV file with duplicate detection.
    
    Args:
        fieldnames: List of CSV field names
        filename: Path to CSV file
        order_details: Order details dictionary
        
    Returns:
        True if saved successfully, False if duplicate or error
    """
    try:
        # Create directory if it doesn't exist
        Path(filename).parent.mkdir(parents=True, exist_ok=True)
        
        file_exists = os.path.exists(filename) and os.path.getsize(filename) > 0
        
        # Read existing rows to check for duplicates
        existing_rows = []
        if file_exists:
            try:
                with open(filename, 'r', newline='') as csvfile:
                    reader = csv.DictReader(csvfile)
                    if reader.fieldnames:
                        existing_rows = list(reader)
            except Exception as e:
                print(f"Warning: Could not read existing CSV: {e}")
        
        # Check if the new row is a duplicate
        exchange_order_id = order_details.get('exchange_order_id')
        average_price = order_details.get('average_price')
        filled_quantity = order_details.get('filled_quantity')
        
        if exchange_order_id is not None:
            for row in existing_rows:
                if (row.get('exchange_order_id') == str(exchange_order_id) and
                    row.get('average_price') == str(average_price) and
                    row.get('filled_quantity') == str(filled_quantity)):
                    print("⚠ Duplicate order found. Not saving.")
                    return False
        
        # Append the new row
        with open(filename, 'a', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(order_details)
        
        print("✅ Order details saved to CSV")
        return True
        
    except Exception as e:
        print(f"❌ Error saving order to CSV: {e}")
        return False


def get_csv_fieldnames() -> List[str]:
    """
    Get the standard fieldnames for OMS CSV export.
    
    Returns:
        List of fieldnames
    """
    return [
        "trade_id",
        "tradingsymbol",
        "order_timestamp",
        "exchange_timestamp",
        "order_id",
        "exchange_order_id",
        "status",
        "status_message",
        "order_type",
        "transaction_type",
        "quantity",
        "filled_quantity",
        "pending_quantity",
        "cancelled_quantity",
        "price",
        "average_price",
        "variety",
        "exchange",
        "product",
        "bid",
        "ask",
        "order_stage",
        "slippage",
        "tag",
        "broker_id",
        "client_id"
    ]
