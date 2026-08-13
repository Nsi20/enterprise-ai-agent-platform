"""Application Settings and Configuration using Pydantic Settings."""

from typing import Optional, List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration class for Nexora Enterprise AI Agent Platform."""

    APP_NAME: str = "Nexora Enterprise AI Agent Platform"
    APP_VERSION: str = "1.1.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    API_PORT: int = 8000
    API_HOST: str = "0.0.0.0"

    # Allowed CORS origins — comma-separated in env, parsed as list
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # LLM & EURI / OpenAI API Gateway
    OPENAI_API_KEY: Optional[str] = "mock-key"
    OPENAI_API_BASE: Optional[str] = "https://api.euri.ai/v1"
    DEFAULT_MODEL: str = "gpt-4o-mini"
    ROUTER_LLM_MODEL: str = "gpt-4o-mini"
    LLM_CONFIDENCE_THRESHOLD: float = 0.85

    # Safety Guardrails
    MAX_UNAPPROVED_TRANSFER_AMOUNT: float = 500.00
    ENABLE_SAFETY_PRECHECK: bool = True

    # Vector DB & Storage
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "nexora_knowledge_base"

    # Relational Database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/nexora_db"

    # ──────────────────────────────────────────────────────────────────────────
    # AWS Cognito — Multi-Tenant Authentication
    # In development: COGNITO_MOCK_MODE=true uses signed mock JWTs locally.
    # In production:  COGNITO_MOCK_MODE=false verifies against the Cognito JWKS.
    # ──────────────────────────────────────────────────────────────────────────
    COGNITO_MOCK_MODE: bool = True
    COGNITO_USER_POOL_ID: str = "us-east-1_MockPool"
    COGNITO_REGION: str = "us-east-1"
    COGNITO_APP_CLIENT_ID: str = "nexora-mock-client"

    # JWT signing secret — used ONLY in mock mode.
    # In production Cognito this is replaced by JWKS RSA verification.
    JWT_SECRET: str = "nexora-dev-secret-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_SECONDS: int = 3600

    # Default tenant for local development
    DEFAULT_TENANT_ID: str = "org_nexora_a"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
