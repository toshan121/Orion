"""
Shared configuration management for all Orion services.
Loads from .env and validates all settings.
"""

import os
from pathlib import Path
from typing import Optional
from pydantic import Field, validator
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load .env file - force override to ensure values are loaded
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path, override=True)


class IBKRConfig(BaseSettings):
    """Interactive Brokers configuration"""
    host: str = Field(default="localhost", env="IBKR_HOST")
    port: int = Field(default=7497, env="IBKR_PORT")  # Default to test broker port
    client_id: int = Field(default=1, env="IBKR_CLIENT_ID")
    account_type: str = Field(default="paper", env="IBKR_ACCOUNT_TYPE")
    
    # Separate data/broker connections
    data_host: Optional[str] = Field(default=None, env="IB_DATA_HOST")
    data_port: Optional[int] = Field(default=None, env="IB_DATA_PORT")
    broker_host: Optional[str] = Field(default=None, env="IB_BROKER_HOST")
    broker_port: Optional[int] = Field(default=None, env="IB_BROKER_PORT")
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class KafkaConfig(BaseSettings):
    """Kafka configuration"""
    bootstrap_servers: str = Field(default="localhost:9092", env="KAFKA_BOOTSTRAP_SERVERS")
    auto_offset_reset: str = Field(default="earliest", env="KAFKA_AUTO_OFFSET_RESET")
    group_id_prefix: str = Field(default="orion", env="KAFKA_GROUP_ID_PREFIX")
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class MongoConfig(BaseSettings):
    """MongoDB configuration"""
    host: str = Field(default="localhost", env="MONGO_HOST")
    port: int = Field(default=27017, env="MONGO_PORT")
    database: str = Field(default="orion", env="MONGO_DATABASE")
    
    @property
    def connection_string(self) -> str:
        """Get connection string from environment"""
        import os
        # Direct environment variable access since pydantic isn't loading it
        conn_str = os.getenv("MONGO_CONNECTION_STRING")
        if conn_str:
            return conn_str
        # Fallback
        return f"mongodb://{self.host}:{self.port}/"
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class RedisConfig(BaseSettings):
    """Redis configuration"""
    host: str = Field(default="localhost", env="REDIS_HOST")
    port: int = Field(default=6379, env="REDIS_PORT")
    db: int = Field(default=0, env="REDIS_DB")
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class RiskConfig(BaseSettings):
    """Risk management configuration"""
    max_order_size: int = Field(default=100, env="MAX_ORDER_SIZE")
    max_position_size: int = Field(default=1000, env="MAX_POSITION_SIZE")
    max_daily_trades: int = Field(default=100, env="MAX_DAILY_TRADES")
    daily_loss_limit: float = Field(default=5000.0, env="DAILY_LOSS_LIMIT")
    kill_switch_check_interval: int = Field(default=1, env="KILL_SWITCH_CHECK_INTERVAL")
    
    @validator('daily_loss_limit')
    def validate_loss_limit(cls, v):
        if v <= 0:
            raise ValueError("Daily loss limit must be positive")
        return v
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class SystemConfig(BaseSettings):
    """System-wide configuration"""
    environment: str = Field(default="development", env="ENVIRONMENT")
    timezone: str = Field(default="America/New_York", env="TIMEZONE")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    monitoring_enabled: bool = Field(default=True, env="MONITORING_ENABLED")
    heartbeat_interval: int = Field(default=30, env="HEARTBEAT_INTERVAL")
    
    # OMS API
    oms_api_host: str = Field(default="0.0.0.0", env="OMS_API_HOST")
    oms_api_port: int = Field(default=8000, env="OMS_API_PORT")
    
    # Testing
    test_mode: bool = Field(default=False, env="TEST_MODE")
    test_symbol: str = Field(default="AAPL", env="TEST_SYMBOL")
    test_order_size: int = Field(default=1, env="TEST_ORDER_SIZE")
    
    @validator('environment')
    def validate_environment(cls, v):
        allowed = ["development", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of {allowed}")
        return v
    
    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore"
    }


class Config:
    """Main configuration object aggregating all configs"""
    
    def __init__(self):
        self.ibkr = IBKRConfig()
        self.kafka = KafkaConfig()
        self.mongo = MongoConfig()
        self.redis = RedisConfig()
        self.risk = RiskConfig()
        self.system = SystemConfig()
    
    def validate(self) -> bool:
        """Validate all configuration sections"""
        try:
            # Force validation by accessing attributes
            _ = self.ibkr.dict()
            _ = self.kafka.dict()
            _ = self.mongo.dict()
            _ = self.redis.dict()
            _ = self.risk.dict()
            _ = self.system.dict()
            return True
        except Exception as e:
            print(f"Configuration validation failed: {e}")
            raise
    
    def __repr__(self):
        return f"<Config env={self.system.environment} ibkr={self.ibkr.host}:{self.ibkr.port}>"


# Global config instance
config = Config()