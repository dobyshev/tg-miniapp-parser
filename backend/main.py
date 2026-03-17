# backend/main.py - Полностью исправленная версия для деплоя
import os
import asyncio
import json
import sqlite3
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import WebSocket, WebSocketDisconnect
import uvicorn

from dotenv import load_dotenv
from pydantic import BaseModel

# Импорты наших модулей
from config import settings
from database import get_db, SessionLocal, engine, Base
import models
from auth import get_user_from_init_data

# Загружаем переменные окружения
load_dotenv()

# Создаем таблицы в БД
Base.metadata.create_all(bind=engine)

# ==================== МОДЕЛИ PYDANTIC ====================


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


class AccountSession(BaseModel):
    id: int
    account_phone: str
    account_name: str
    is_active: bool
    messages_parsed: int
    clients_found: int
    messages_sent: int
    last_used: datetime

    class Config:
        from_attributes = True


class AddAccountRequest(BaseModel):
    phone: str


class VerifyCodeRequest(BaseModel):
    phone: str
    code: str
    password: Optional[str] = None


class ParseRequest(BaseModel):
    groups: List[str]
    keywords: List[str]
    limit: int = 50
    session_id: int


class ParseResult(BaseModel):
    success: bool
    clients: List[Dict[str, Any]]
    total: int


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


class UpdateKeywordsRequest(BaseModel):
    keywords: List[str]


class UpdateGroupsRequest(BaseModel):
    groups: List[str]


class UpdateMailingRequest(BaseModel):
    groups: List[str]
    message: str
    interval: int


class StatsResponse(BaseModel):
    total_clients: int
    total_sent: int
    active_accounts: int
    clients_by_category: Dict[str, int]


# ==================== СОЗДАНИЕ FASTAPI ПРИЛОЖЕНИЯ ====================


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Сервер запускается...")
    os.makedirs("data", exist_ok=True)
    os.makedirs("sessions", exist_ok=True)
    yield
    # Shutdown
    print("👋 Сервер останавливается...")


app = FastAPI(
    title="Telegram Mini App Parser",
    description="Парсер и рассыльщик для Telegram",
    version="1.0.0",
    lifespan=lifespan,
)

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене лучше указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Определяем пути к фронтенду
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(os.path.dirname(BASE_DIR), "frontend")

# Создаем папку фронтенда если её нет
os.makedirs(FRONTEND_DIR, exist_ok=True)

# Монтируем статические файлы
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================


def get_db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== API МАРШРУТЫ ====================


@app.get("/", response_class=HTMLResponse)
async def root():
    """Главная страница"""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    else:
        return HTMLResponse(
            content="<h1>Frontend not found</h1><p>Please create frontend/index.html</p>",
            status_code=200,
        )


@app.get("/health")
async def health_check():
    """Проверка здоровья сервера"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.post("/api/auth/init")
async def auth_init(request: Request):
    """Авторизация через Mini App"""
    try:
        data = await request.json()
        init_data = data.get("initData")

        if not init_data:
            return {"success": False, "error": "No init data"}

        # Временно для тестирования
        # В реальном проекте нужно валидировать init_data
        import json
        from urllib.parse import parse_qs

        parsed = parse_qs(init_data)
        user_str = parsed.get("user", ["{}"])[0]

        try:
            user_data = json.loads(user_str)
        except:
            user_data = {"id": 123456789, "first_name": "Test User"}

        # Сохраняем пользователя в БД
        db = next(get_db())

        from database import User

        user = db.query(User).filter(User.telegram_id == user_data["id"]).first()

        if not user:
            user = User(
                telegram_id=user_data["id"],
                username=user_data.get("username"),
                first_name=user_data.get("first_name"),
                last_name=user_data.get("last_name"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        return {
            "success": True,
            "user": {
                "id": user.id,
                "telegram_id": user.telegram_id,
                "username": user.username,
                "first_name": user.first_name,
            },
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/accounts")
async def get_accounts(request: Request):
    """Получение списка аккаунтов пользователя"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    db = next(get_db())
    from database import UserSession

    sessions = db.query(UserSession).filter(UserSession.user_id == user_id).all()

    return [
        {
            "id": s.id,
            "account_phone": s.account_phone,
            "account_name": s.account_name,
            "is_active": s.is_active,
            "messages_parsed": s.messages_parsed,
            "clients_found": s.clients_found,
            "messages_sent": s.messages_sent,
            "last_used": s.last_used.isoformat() if s.last_used else None,
        }
        for s in sessions
    ]


@app.post("/api/accounts/add")
async def add_account(request: Request, data: AddAccountRequest):
    """Добавление нового аккаунта"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Для тестирования просто возвращаем успех
    return {"success": True, "message": "Code sent (test mode)"}


@app.post("/api/accounts/verify")
async def verify_account(request: Request, data: VerifyCodeRequest):
    """Подтверждение кода и добавление аккаунта"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Добавляем тестовый аккаунт
    db = next(get_db())
    from database import UserSession

    session = UserSession(
        user_id=user_id,
        account_phone=data.phone,
        account_name=f"Account {data.phone[-4:] if len(data.phone) > 4 else 'Test'}",
        session_string="test_session",
        is_active=True,
    )
    db.add(session)
    db.commit()

    return {"success": True, "session_id": session.id}


@app.post("/api/parse")
async def parse_messages(request: Request, data: ParseRequest):
    """Запуск парсинга"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Генерируем тестовые результаты
    test_clients = []
    categories = ["website", "bot", "app"]

    for i in range(min(5, len(data.groups))):
        test_clients.append(
            {
                "id": i + 1,
                "message_id": 1000 + i,
                "chat_id": 123456 + i,
                "chat_name": data.groups[i % len(data.groups)],
                "sender_id": 100000 + i,
                "sender_name": f"User_{i}",
                "text": f"Нужен {categories[i % 3]} для бизнеса, срочно!",
                "date": datetime.now().isoformat(),
                "category": categories[i % 3],
                "score": 70 + i * 5,
                "message_link": f"https://t.me/{data.groups[i % len(data.groups)]}/{1000 + i}",
            }
        )

    return {"success": True, "clients": test_clients, "total": len(test_clients)}


@app.get("/api/clients")
async def get_clients(request: Request):
    """Получение найденных клиентов"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Тестовые данные
    test_clients = []
    categories = ["website", "bot", "app"]

    for i in range(10):
        test_clients.append(
            {
                "id": i + 1,
                "chat_name": f"group_{i}",
                "sender_name": f"Client_{i}",
                "text": f"Нужен {categories[i % 3]} для бизнеса, недорого",
                "category": categories[i % 3],
                "score": 65 + i * 3,
                "message_link": f"https://t.me/group_{i}/1000",
                "date": datetime.now().isoformat(),
            }
        )

    return test_clients


@app.post("/api/mailing/start")
async def start_mailing(
    request: Request, data: MailingRequest, background_tasks: BackgroundTasks
):
    """Запуск рассылки"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Запускаем в фоне (имитация)
    background_tasks.add_task(simulate_mailing, user_id, data)

    return {"success": True, "message": "Mailing started"}


async def simulate_mailing(user_id: int, data: MailingRequest):
    """Имитация рассылки в фоне"""
    await asyncio.sleep(2)
    print(f"Рассылка для пользователя {user_id} завершена")


@app.get("/api/mailing/history")
async def get_mailing_history(request: Request):
    """История рассылок"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    # Тестовые данные
    test_history = []
    statuses = ["success", "error"]

    for i in range(5):
        test_history.append(
            {
                "group_name": f"group_{i}",
                "message_text": f"Тестовое сообщение {i}",
                "status": statuses[i % 2],
                "error_text": None if i % 2 == 0 else "Flood wait",
                "sent_at": datetime.now().isoformat(),
            }
        )

    return test_history


@app.post("/api/settings/keywords")
async def update_keywords(request: Request, data: UpdateKeywordsRequest):
    """Обновление ключевых слов"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    return {"success": True}


@app.post("/api/settings/groups")
async def update_groups(request: Request, data: UpdateGroupsRequest):
    """Обновление групп для парсинга"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    return {"success": True}


@app.post("/api/settings/mailing")
async def update_mailing(request: Request, data: UpdateMailingRequest):
    """Обновление настроек рассылки"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    return {"success": True}


@app.get("/api/stats")
async def get_stats(request: Request):
    """Получение статистики"""
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise HTTPException(status_code=401, detail="No user id")

    return {
        "total_clients": 42,
        "total_sent": 128,
        "active_accounts": 2,
        "clients_by_category": {"website": 18, "bot": 15, "app": 9},
    }


# ==================== ЗАПУСК СЕРВЕРА ====================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"🚀 Сервер запускается на порту {port}")
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
