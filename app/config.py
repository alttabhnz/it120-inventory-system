"""Application settings, read from environment variables.

Nothing secret is hard-coded here: the database password and the Flask
secret key come from the .env file (which is NOT committed to Git).
"""
import os


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    DB_HOST = os.getenv("DB_HOST", "db")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("POSTGRES_DB", "inventory")
    DB_USER = os.getenv("POSTGRES_USER", "inventory_user")
    DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
    TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Manila")
    LOW_STOCK_THRESHOLD = int(os.getenv("LOW_STOCK_THRESHOLD", "5"))

    @property
    def database_url(self) -> str:
        return os.getenv(
            "DATABASE_URL",
            f"postgresql+psycopg://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}",
        )
