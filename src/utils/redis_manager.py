"""
Redis utilities for the Bidding System.
"""

import json
import redis
import traceback
import numpy as np
from typing import Dict, Any, Optional


class RedisClient:
    """Wrapper around Redis client with error handling and data conversion."""
    
    def __init__(self, host: str = '127.0.0.1', port: int = 6379, db: int = 12):
        """
        Initialize Redis client.
        
        Args:
            host: Redis host address
            port: Redis port number
            db: Redis database number
        """
        try:
            self.client = redis.StrictRedis(
                host=host,
                port=port,
                db=db,
                decode_responses=True
            )
            # Test connection
            self.client.ping()
            print(f"✅ Redis connected successfully on {host}:{port} (DB: {db})")
        except Exception as e:
            print(f"❌ Failed to connect to Redis: {e}")
            raise
    
    @staticmethod
    def convert_numpy(obj: Any) -> Any:
        """
        Convert NumPy types to native Python types.
        
        Args:
            obj: Object to convert
            
        Returns:
            Converted object
        """
        if isinstance(obj, dict):
            return {k: RedisClient.convert_numpy(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [RedisClient.convert_numpy(i) for i in obj]
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.bool_):
            return bool(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj
    
    def set_leg_status(self, key: str, leg_id: str, leg_info: Dict[str, Any]) -> bool:
        """
        Update leg status in Redis.
        
        Args:
            key: Trade ID or key
            leg_id: Leg identifier
            leg_info: Leg information dictionary
            
        Returns:
            True if successful, False otherwise
        """
        try:
            cleaned_data = self.convert_numpy(leg_info)
            self.client.hset(key, leg_id, json.dumps(cleaned_data))
            return True
        except Exception as e:
            print(f"[REDIS ERROR] Failed to update leg {leg_id} in {key}: {e}")
            traceback.print_exc()
            return False
    
    def get_leg_status(self, key: str, leg_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve leg status from Redis.
        
        Args:
            key: Trade ID or key
            leg_id: Leg identifier
            
        Returns:
            Leg information dictionary or None if not found
        """
        try:
            data = self.client.hget(key, leg_id)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            print(f"[REDIS ERROR] Failed to get leg {leg_id} from {key}: {e}")
            return None
    
    def get_all_legs(self, key: str) -> Dict[str, Dict[str, Any]]:
        """
        Retrieve all legs for a trade.
        
        Args:
            key: Trade ID or key
            
        Returns:
            Dictionary of all legs
        """
        try:
            all_legs = self.client.hgetall(key)
            return {leg_id: json.loads(data) for leg_id, data in all_legs.items()}
        except Exception as e:
            print(f"[REDIS ERROR] Failed to read all legs from {key}: {e}")
            return {}
    
    def delete_key(self, key: str) -> bool:
        """
        Delete a key from Redis.
        
        Args:
            key: Key to delete
            
        Returns:
            True if successful
        """
        try:
            self.client.delete(key)
            return True
        except Exception as e:
            print(f"[REDIS ERROR] Failed to delete key {key}: {e}")
            return False
