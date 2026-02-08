"""
Configuration settings for the Bidding System.
"""

import os
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent

# Redis Configuration
REDIS_CONFIG = {
    'host': os.getenv('REDIS_HOST', '127.0.0.1'),
    'port': int(os.getenv('REDIS_PORT', 6379)),
    'db': int(os.getenv('REDIS_DB', 12)),
    'decode_responses': True
}

# API Configuration
API_CONFIG = {
    'max_retries': int(os.getenv('API_MAX_RETRIES', 3)),
    'retry_delay': float(os.getenv('API_RETRY_DELAY', 2)),
}

# Order Configuration
ORDER_CONFIG = {
    'max_quantity_per_split': 1755,
    'max_order_retries': 4,
    'polling_interval': 0.15,  # seconds
}

# Tracking Configuration
TRACK_CONFIG = {
    'merge_wait_timeout': 30,  # seconds
    'bid_ask_polling_interval': 0.2,  # seconds
}

# Liquidity Check Configuration
LIQUIDITY_CONFIG = {
    'max_spread_percentage': 0.5,  # 0.5%
    'min_spread_points': 1.5,
    'max_attempts': 3,
}

# Logging Configuration
LOG_CONFIG = {
    'log_dir': PROJECT_ROOT / 'logs',
    'log_file_prefix': 'bidding_system',
    'log_format': '{timestamp}  {message}',
}

# Output Configuration
OUTPUT_CONFIG = {
    'orders_csv': PROJECT_ROOT / 'output' / 'OMS_orders_global.csv',
}

# Create output directory if it doesn't exist
OUTPUT_CONFIG['orders_csv'].parent.mkdir(parents=True, exist_ok=True)
LOG_CONFIG['log_dir'].mkdir(parents=True, exist_ok=True)
