# Bidding System - Automated Order Management

A robust, production-ready Python framework for automated trading order execution and management with real-time tracking capabilities.

## Features

- **Order Execution**: Execute single or multi-leg orders with automatic splitting for large quantities
- **Order Tracking**: Real-time monitoring of order status with bid/ask price tracking
- **Liquidity Checking**: Pre-execution liquidity analysis to identify illiquid instruments
- **Merge Price Logic**: Execute multi-leg strategies with automatic price aggregation
- **Error Handling**: Comprehensive retry logic with exponential backoff for network failures
- **Redis Integration**: Persistent order status tracking using Redis
- **CSV Export**: Automatic order details export to CSV for compliance and analysis
- **Logging**: Detailed logging system for debugging and audit trails
- **Modular Architecture**: Clean separation of concerns with reusable components

## Project Structure

```
bidding_system/
├── src/
│   ├── core/
│   │   ├── __init__.py
│   │   ├── bidding_system.py       # Main orchestrator
│   │   └── liquidity.py             # Liquidity checking logic
│   ├── order/
│   │   ├── __init__.py
│   │   └── executor.py              # Order execution logic
│   ├── tracking/
│   │   ├── __init__.py
│   │   └── tracker.py               # Order tracking logic
│   └── utils/
│       ├── __init__.py
│       ├── logger.py                # Logging utilities
│       ├── redis_manager.py         # Redis client wrapper
│       ├── api_helpers.py           # API interaction helpers
│       └── csv_manager.py           # CSV export utilities
├── config/
│   └── settings.py                  # Configuration settings
├── logs/                            # Log files directory
├── output/                          # Output files directory
├── tests/                           # Unit tests
├── main.py                          # Entry point
├── requirements.txt                 # Python dependencies
├── .gitignore                       # Git ignore rules
└── README.md                        # This file
```

## Installation

### Prerequisites

- Python 3.8+
- Redis server running
- Kite API credentials (for trading)

### Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/bidding_system.git
   cd bidding_system
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Redis**
   ```bash
   # Update config/settings.py with your Redis credentials
   REDIS_CONFIG = {
       'host': '127.0.0.1',
       'port': 6379,
       'db': 12,
       'decode_responses': True
   }
   ```

5. **Set environment variables** (optional)
   ```bash
   export REDIS_HOST=127.0.0.1
   export REDIS_PORT=6379
   export REDIS_DB=12
   export API_MAX_RETRIES=3
   export API_RETRY_DELAY=2
   ```

## Usage

### Basic Example

```python
from src.utils.redis_manager import RedisClient
from src.core.bidding_system import BiddingSystem

# Initialize Redis connection
redis_client = RedisClient(host='127.0.0.1', port=6379, db=12)

# Initialize bidding system
bidding_system = BiddingSystem(redis_client)

# Define orders
orders = {
    "LEG_1": {
        "variety": "regular",
        "exchange": "NFO",
        "tradingsymbol": "NIFTY50APR20C15000",
        "transaction_type": "BUY",
        "quantity": 75,
        "product": "MIS",
        "order_type": "LIMIT",
        "price": 100.0,
        "trigger_price": None,
        "merge_price": 105.0,
        "tag": "ENTRY",
        "broker_id": "ZERODHA",
        "client_id": "CLIENT001",
    },
    "LEG_2": {
        "variety": "regular",
        "exchange": "NFO",
        "tradingsymbol": "NIFTY50APR20P15000",
        "transaction_type": "SELL",
        "quantity": 75,
        "product": "MIS",
        "order_type": "LIMIT",
        "price": 100.0,
        "trigger_price": None,
        "merge_price": 105.0,
        "tag": "ENTRY",
        "broker_id": "ZERODHA",
        "client_id": "CLIENT001",
    }
}

# Execute trade
execution_status, tracking_status = bidding_system.execute_trade(
    kite=kite_client,
    trade_id="TRADE_001",
    orders=orders,
    perform_liquidity_check=True,
    instruments_file="data/instruments.csv",
    tag="SAMPLE_TRADE"
)

print(f"Execution: {execution_status}, Tracking: {tracking_status}")
```

## Configuration

### Main Settings (config/settings.py)

- **Redis Configuration**: Connection parameters for Redis instance
- **API Configuration**: Retry settings for API calls
- **Order Configuration**: Order splitting and retry parameters
- **Tracking Configuration**: Merge timeout and polling intervals
- **Liquidity Configuration**: Spread thresholds for liquidity checks
- **Logging Configuration**: Log file location and format

### Environment Variables

```bash
REDIS_HOST              # Redis host (default: 127.0.0.1)
REDIS_PORT              # Redis port (default: 6379)
REDIS_DB                # Redis database (default: 12)
API_MAX_RETRIES         # Max API retry attempts (default: 3)
API_RETRY_DELAY         # Delay between retries in seconds (default: 2)
```

## Order Structure

Each order should have the following structure:

```python
{
    "variety": "regular",                    # Order variety
    "exchange": "NFO",                       # Exchange code
    "tradingsymbol": "NIFTY50APR20C15000",   # Trading symbol
    "transaction_type": "BUY",               # BUY or SELL
    "quantity": 75,                          # Order quantity
    "product": "MIS",                        # Product type
    "order_type": "LIMIT",                   # LIMIT, MARKET, or SL
    "price": 100.0,                          # Limit price
    "trigger_price": None,                   # Trigger price (for SL)
    "merge_price": 105.0,                    # Merge price for multi-leg
    "tag": "ENTRY",                          # Custom tag
    "broker_id": "ZERODHA",                  # Broker identifier
    "client_id": "CLIENT001",                # Client identifier
}
```

## Features in Detail

### Order Execution

- Automatic order splitting for quantities > 1755
- Retry logic with exponential backoff
- Network error recovery
- Auto-fix for invalid order parameters

### Order Tracking

- Real-time order status monitoring
- Bid/ask price tracking
- Merge price logic for multi-leg orders
- Automatic order modification on price targets
- 30-second timeout for waiting on merge conditions

### Liquidity Checking

- Spread analysis before execution
- Configurable spread thresholds
- Retry logic for inconsistent liquidity
- Option to skip checks for futures

### Error Handling

- Comprehensive exception handling
- Automatic retry on network failures
- Detailed error logging
- Graceful degradation

## API Reference

### BiddingSystem

```python
class BiddingSystem:
    def execute_trade(kite, trade_id, orders, df_instruments=None, 
                     perform_liquidity_check=False, fut_symbol=None, tag=None)
    def cancel_trade(trade_id)
```

### OrderExecutor

```python
class OrderExecutor:
    def execute_orders(kite, trade_id, order_dict, tag=None)
```

### OrderTracker

```python
class OrderTracker:
    def track_orders(kite, trade_id, stop_event)
```

### LiquidityChecker

```python
class LiquidityChecker:
    def check_liquidity(kite, order, df_instruments)
    def check_multiple_instruments(kite, orders, df_instruments)
```

## Logging

Logs are stored in the `logs/` directory with daily rotation. Log format includes:
- Timestamp
- Log level (INFO, WARNING, ERROR, DEBUG)
- Message

Access logs at: `logs/bidding_system_YYYY-MM-DD.txt`

## Output Files

Executed orders are saved to CSV at: `output/OMS_orders_global.csv`

Fields include:
- trade_id, tradingsymbol, order_timestamp, exchange_timestamp
- order_id, exchange_order_id, status, status_message
- order_type, transaction_type, quantity, filled_quantity
- price, average_price, variety, exchange, product
- And more...

## Error Handling & Edge Cases

The system handles:
- Network connection failures with automatic retry
- Invalid order parameters with auto-correction
- Redis connection issues with fallback
- Missing market data with retry logic
- Order timeout with automatic reversal
- Incomplete order data with fetch and update
- Duplicate order prevention
- Decimal precision issues with proper rounding

## Thread Safety

Order tracking runs in a separate thread. Use the `stop_event` to safely stop tracking:

```python
stop_event = threading.Event()
stop_event.set()  # Signal tracking to stop
```

## Performance Considerations

- Order polling interval: 150ms (configurable)
- Bid/ask polling interval: 200ms (configurable)
- Merge price timeout: 30 seconds (configurable)
- Redis connection pooling enabled
- Batch updates to Redis

## Troubleshooting

### Redis Connection Error
```
Error: Redis connection failed
Fix: Ensure Redis is running and accessible at configured host:port
```

### Order Execution Timeout
```
Error: Order placement exceeded retry limit
Fix: Check network connectivity and API limits
```

### Liquidity Check Failure
```
Error: Instruments marked as illiquid
Fix: Verify spread thresholds in config, check market conditions
```

## Security Considerations

- Never commit API credentials to version control
- Use environment variables for sensitive data
- Validate order parameters before execution
- Use Redis authentication in production
- Enable SSL/TLS for network communication
- Implement IP whitelisting for API access

## Testing

Run unit tests:
```bash
python -m pytest tests/ -v
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

MIT License - See LICENSE file for details

## Support

For issues, questions, or suggestions:
1. Open an issue on GitHub
2. Check existing documentation
3. Review error logs in `logs/` directory

## Changelog

### Version 1.0.0
- Initial release
- Order execution with splitting
- Real-time order tracking
- Liquidity checking
- Merge price logic
- CSV export
- Comprehensive logging

## Disclaimer

This system is provided for educational and development purposes. Users are responsible for:
- Testing thoroughly before production use
- Complying with applicable trading regulations
- Managing risk appropriately
- Monitoring execution and performance
- Maintaining proper backups and disaster recovery

## Version

Current Version: 1.0.0

For updates and latest features, visit: https://github.com/yourusername/bidding_system
