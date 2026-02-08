"""
Logging utilities for the Bidding System.
"""

import os
import datetime
import traceback
from pathlib import Path


class BiddingLogger:
    """Centralized logger for bidding system operations."""
    
    def __init__(self, log_dir: str = './logs', log_prefix: str = 'Bidding'):
        """
        Initialize the logger.
        
        Args:
            log_dir: Directory where log files will be stored
            log_prefix: Prefix for log file names
        """
        self.log_dir = Path(log_dir)
        self.log_prefix = log_prefix
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_log_file(self) -> Path:
        """Get the log file path for today."""
        file_name = f'{self.log_prefix}_{datetime.datetime.now().date()}.txt'
        return self.log_dir / file_name
    
    def write(self, message: str) -> None:
        """
        Write a log message to the log file.
        
        Args:
            message: The message to log
        """
        try:
            log_file = self._get_log_file()
            with open(log_file, 'a+') as file:
                timestamp = str(datetime.datetime.now())[:19]
                file.write(f'{timestamp}  {message}\n')
        except Exception as e:
            print(f"Error writing to log file: {e}")
            traceback.print_exc()
    
    def info(self, message: str) -> None:
        """Log an info message."""
        self.write(f'[INFO] {message}')
        print(f'[INFO] {message}')
    
    def error(self, message: str) -> None:
        """Log an error message."""
        self.write(f'[ERROR] {message}')
        print(f'[ERROR] {message}')
    
    def warning(self, message: str) -> None:
        """Log a warning message."""
        self.write(f'[WARNING] {message}')
        print(f'[WARNING] {message}')
    
    def debug(self, message: str) -> None:
        """Log a debug message."""
        self.write(f'[DEBUG] {message}')


# Global logger instance
logger = BiddingLogger(log_dir='./logs', log_prefix='bidding_system')
