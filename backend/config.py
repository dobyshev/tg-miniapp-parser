# backend/config.py
import os
from dotenv import load_dotenv
from pydantic import BaseSettings
from typing import Optional

load_dotenv()


class Settings(BaseSettings):
    # Основные настройки
    SECRET_KEY: str = os.getenv("SECRET_KEY", "default-secret-key-change-this")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./app.db")

    # Бот для Mini App
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

    # Сервер
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    BASE_URL: str = os.getenv("BASE_URL", "http://localhost:8000")

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
