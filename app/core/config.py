from functools import lru_cache
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings with validation.
    
    Uses pydantic-settings for type-safe environment variable management.
    Settings are loaded from .env file and environment variables.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # ------------------------------------------
    # Database Configuration
    # ------------------------------------------
    DATABASE_URL: str = Field(
        ...,
        description="PostgreSQL database connection URL",
        examples=["postgresql://user:password@localhost:5432/dbname"]
    )
    
    # ------------------------------------------
    # Security Configuration
    # ------------------------------------------
    SECRET_KEY: str = Field(
        ...,
        description="Secret key for JWT token signing (min 32 characters)",
        min_length=32,
        examples=["your-super-secret-key-at-least-32-characters-long"]
    )
    
    ALGORITHM: str = Field(
        default="HS256",
        description="JWT signing algorithm",
        pattern="^(HS256|HS384|HS512|RS256|RS384|RS512)$"
    )
    
    # ------------------------------------------
    # Token Expiration (in minutes)
    # ------------------------------------------
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=15,
        description="Access token expiration time in minutes",
        ge=1,
        le=60
    )
    
    REFRESH_TOKEN_EXPIRE_MINUTES: int = Field(
        default=60 * 24 * 7,  # 7 days
        description="Refresh token expiration time in minutes",
        ge=60,
        le=60 * 24 * 365
    )
    
    # ------------------------------------------
    # Application Configuration
    # ------------------------------------------
    DEBUG: bool = Field(
        default=False,
        description="Enable debug mode"
    )
    
    TESTING: bool = Field(
        default=False,
        description="Enable testing mode"
    )
    
    # ------------------------------------------
    # Logging Configuration
    # ------------------------------------------
    LOG_LEVEL: str = Field(
        default="INFO",
        description="Logging level",
        pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$"
    )
    
    LOG_TO_FILE: bool = Field(
        default=False,
        description="Enable logging to file"
    )
    
    LOG_FILE_PATH: str = Field(
        default="app.log",
        description="Path to log file"
    )
    
    # ------------------------------------------
    # Redis Configuration
    # ------------------------------------------
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
        pattern="^redis://"
    )
    
    # ------------------------------------------
    # CORS Configuration
    # ------------------------------------------
    CORS_ORIGINS: str = Field(
        default="*",
        description="Comma-separated list of allowed CORS origins"
    )
    
    # ------------------------------------------
    # Rate Limiting Configuration
    # ------------------------------------------
    RATE_LIMIT_DEFAULT: str = Field(
        default="100/minute",
        description="Default rate limit for endpoints"
    )
    
    # ------------------------------------------
    # Validators
    # ------------------------------------------
    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Validate database URL format."""
        if not v.startswith(("postgresql://", "sqlite://")):
            raise ValueError("DATABASE_URL must start with 'postgresql://' or 'sqlite://'")
        return v
    
    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        """Validate secret key strength."""
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return v
    
    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in valid_levels:
            raise ValueError(f"LOG_LEVEL must be one of: {', '.join(valid_levels)}")
        return v.upper()
    
    # ------------------------------------------
    # Helper Properties
    # ------------------------------------------
    @property
    def cors_origins_list(self) -> list[str]:
        """Get CORS origins as a list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return not self.DEBUG and not self.TESTING


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    
    Using lru_cache ensures settings are loaded only once
    and reused throughout the application lifecycle.
    """
    return Settings()


# Global settings instance
settings = get_settings()
