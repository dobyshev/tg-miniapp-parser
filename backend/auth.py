# auth.py - Валидация Mini App данных
import hmac
import hashlib
import json
from urllib.parse import parse_qsl
import base64
from typing import Dict, Any, Optional

from config import settings


def validate_init_data(init_data: str) -> Optional[Dict[str, Any]]:
    """
    Валидация данных инициализации от Telegram Mini App
    Возвращает данные пользователя если валидация успешна
    """
    try:
        # Парсим init data
        parsed_data = dict(parse_qsl(init_data))

        # Извлекаем хеш
        received_hash = parsed_data.pop("hash", None)
        if not received_hash:
            return None

        # Сортируем ключи и формируем строку для проверки
        sorted_keys = sorted(parsed_data.keys())
        data_check_string = "\n".join([f"{k}={parsed_data[k]}" for k in sorted_keys])

        # Создаем секретный ключ из токена бота
        secret_key = hmac.new(
            b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256
        ).digest()

        # Вычисляем хеш
        computed_hash = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        # Сравниваем хеши
        if computed_hash != received_hash:
            return None

        # Парсим данные пользователя
        if "user" in parsed_data:
            parsed_data["user"] = json.loads(parsed_data["user"])

        return parsed_data

    except Exception as e:
        print(f"Auth error: {e}")
        return None


def get_user_from_init_data(init_data: str) -> Optional[Dict]:
    """Извлекает данные пользователя из init data"""
    data = validate_init_data(init_data)
    if data and "user" in data:
        return data["user"]
    return None
