# models.py - Pydantic модели для API
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


# Модели для пользователей
class UserBase(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class UserCreate(UserBase):
    pass


class UserResponse(UserBase):
    id: int
    keywords: List[str] = []
    target_groups: List[str] = []
    mailing_groups: List[str] = []
    mailing_message: str = ""
    mailing_interval: int = 30
    created_at: datetime

    class Config:
        from_attributes = True


# Модели для сессий аккаунтов
class AccountSession(BaseModel):
    id: int
    account_phone: str
    account_name: str
    is_active: bool
    messages_parsed: int
    clients_found: int
    messages_sent: int
    last_used: datetime


class AddAccountRequest(BaseModel):
    phone: str


class VerifyCodeRequest(BaseModel):
    phone: str
    code: str
    password: Optional[str] = None


# Модели для парсинга
class ParseRequest(BaseModel):
    groups: List[str]
    keywords: List[str]
    limit: int = 50
    session_id: int


class ParseResult(BaseModel):
    success: bool
    clients: List[Dict[str, Any]]
    total: int


# Модели для рассылки
class MailingRequest(BaseModel):
    groups: List[str]
    message: str
    interval: int = 30
    session_id: int


class MailingResult(BaseModel):
    success: bool
    sent: int
    failed: int
    results: List[Dict[str, Any]]


# Модели для настроек
class UpdateKeywordsRequest(BaseModel):
    keywords: List[str]


class UpdateGroupsRequest(BaseModel):
    groups: List[str]


class UpdateMailingRequest(BaseModel):
    groups: List[str]
    message: str
    interval: int


# Модели для статистики
class StatsResponse(BaseModel):
    total_clients: int
    total_sent: int
    active_accounts: int
    clients_by_category: Dict[str, int]
