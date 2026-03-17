# parser.py - Парсер Telegram
import asyncio
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from datetime import datetime, timedelta
import re
from typing import List, Dict, Any, Optional


class TelegramParser:
    """Класс для парсинга Telegram с поддержкой множественных сессий"""

    def __init__(
        self, session_string: str = None, api_id: int = None, api_hash: str = None
    ):
        from config import settings

        self.api_id = api_id or 2911640  # Можно вынести в настройки
        self.api_hash = api_hash or "a53d1946f93d9fb5e7dacaa1a47053da"
        self.session_string = session_string
        self.client = None

    async def connect(self):
        """Подключение к Telegram"""
        if self.session_string:
            self.client = TelegramClient(
                StringSession(self.session_string), self.api_id, self.api_hash
            )
        else:
            self.client = TelegramClient("session/temp", self.api_id, self.api_hash)

        await self.client.connect()
        return self.client.is_connected()

    async def authorize(self, phone: str, code_callback=None, password_callback=None):
        """Авторизация аккаунта"""
        if not self.client:
            await self.connect()

        if not await self.client.is_user_authorized():
            await self.client.send_code_request(phone)

            if code_callback:
                code = await code_callback()
                try:
                    await self.client.sign_in(phone, code)
                except SessionPasswordNeededError:
                    if password_callback:
                        password = await password_callback()
                        await self.client.sign_in(password=password)

        # Сохраняем сессию
        self.session_string = self.client.session.save()
        return self.session_string

    async def parse_messages(
        self, groups: List[str], keywords: List[str], limit: int = 50
    ):
        """Парсинг сообщений по ключевым словам"""
        if not self.client or not await self.client.is_user_authorized():
            raise Exception("Not authorized")

        results = []

        for group in groups:
            try:
                entity = await self.client.get_entity(group)
                async for msg in self.client.iter_messages(entity, limit=limit):
                    if msg.text:
                        # Анализируем сообщение
                        analysis = self.analyze_message(msg.text, keywords)
                        if analysis["is_relevant"]:
                            # Получаем ссылку
                            if entity.username:
                                link = f"https://t.me/{entity.username}/{msg.id}"
                            else:
                                chat_id = str(msg.chat_id).replace("-100", "")
                                link = f"https://t.me/c/{chat_id}/{msg.id}"

                            results.append(
                                {
                                    "message_id": msg.id,
                                    "chat_id": msg.chat_id,
                                    "chat_name": entity.title or group,
                                    "sender_id": msg.sender_id,
                                    "sender_name": self.get_sender_name(msg.sender),
                                    "text": msg.text,
                                    "date": msg.date.isoformat(),
                                    "category": analysis["category"],
                                    "score": analysis["score"],
                                    "message_link": link,
                                }
                            )

                await asyncio.sleep(2)  # Пауза между группами

            except Exception as e:
                print(f"Error parsing {group}: {e}")

        return results

    def analyze_message(self, text: str, keywords: List[str]):
        """Анализ сообщения на релевантность"""
        text_lower = text.lower()
        score = 0
        matched_keywords = []

        # Проверяем ключевые слова
        for keyword in keywords:
            if keyword.lower() in text_lower:
                score += 10
                matched_keywords.append(keyword)

        # Проверяем категории
        categories = {
            "website": ["сайт", "лендинг", "landing", "интернет магазин"],
            "bot": ["бот", "telegram", "телеграм", "tgbot"],
            "app": ["приложение", "app", "android", "ios"],
        }

        category = "other"
        for cat, words in categories.items():
            if any(word in text_lower for word in words):
                category = cat
                score += 15
                break

        # Бонус за детали
        if len(text) > 100:
            score += 10

        return {
            "is_relevant": score >= 20,
            "score": min(score, 100),
            "category": category,
            "matched_keywords": matched_keywords,
        }

    def get_sender_name(self, sender):
        """Получение имени отправителя"""
        try:
            if sender:
                if hasattr(sender, "first_name") and sender.first_name:
                    return f"{sender.first_name} {sender.last_name or ''}".strip()
                elif hasattr(sender, "title"):
                    return sender.title
            return "Unknown"
        except:
            return "Unknown"

    async def send_message(self, group: str, message: str):
        """Отправка сообщения в группу"""
        if not self.client or not await self.client.is_user_authorized():
            raise Exception("Not authorized")

        try:
            entity = await self.client.get_entity(group)
            await self.client.send_message(entity, message)
            return {"success": True, "group": group}
        except Exception as e:
            return {"success": False, "group": group, "error": str(e)}

    async def disconnect(self):
        """Отключение"""
        if self.client:
            await self.client.disconnect()


class StringSession:
    """Работа со строковыми сессиями"""

    def __init__(self, string: str = None):
        self.string = string

    def save(self):
        return self.string

    @staticmethod
    def decode(session_string: str):
        return session_string
