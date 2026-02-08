"""
Sample configuration file for local development.
Copy this to config/local_settings.py and customize as needed.
"""

# Redis Configuration
REDIS_HOST = '127.0.0.1'
REDIS_PORT = 6379
REDIS_DB = 12

# API Configuration
API_MAX_RETRIES = 3
API_RETRY_DELAY = 2

# Order Configuration
MAX_QUANTITY_PER_SPLIT = 1755
MAX_ORDER_RETRIES = 4
POLLING_INTERVAL = 0.15

# Tracking Configuration
MERGE_WAIT_TIMEOUT = 30
BID_ASK_POLLING_INTERVAL = 0.2

# Liquidity Configuration
MAX_SPREAD_PERCENTAGE = 0.5  # 0.5%
MIN_SPREAD_POINTS = 1.5
MAX_LIQUIDITY_CHECK_ATTEMPTS = 3

# Logging Configuration
LOG_DIR = './logs'
LOG_FILE_PREFIX = 'bidding_system'

# Output Configuration
OUTPUT_DIR = './output'
ORDERS_CSV = './output/OMS_orders_global.csv'

# Kite API Configuration (example)
KITE_DISABLE_FLUSH = False
KITE_TIMEOUT = 7

# Application Settings
DEBUG = False
ENVIRONMENT = 'development'  # development, staging, production
