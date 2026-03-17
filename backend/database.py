# database.py
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    DateTime,
    Boolean,
    Text,
    JSON,
    ForeignKey,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import json

from config import settings

engine = create_engine(settings.DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True)
    username = Column(String, nullable=True)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    phone = Column(String, nullable=True)

    # Сессии для разных аккаунтов
    sessions = relationship(
        "UserSession", back_populates="user", cascade="all, delete-orphan"
    )

    # Настройки парсера
    keywords = Column(Text, default="[]")  # JSON список
    target_groups = Column(Text, default="[]")  # JSON список

    # Настройки рассылки
    mailing_groups = Column(Text, default="[]")
    mailing_message = Column(Text, default="")
    mailing_interval = Column(Integer, default=30)

    created_at = Column(DateTime, default=datetime.utcnow)

    def get_keywords(self):
        return json.loads(self.keywords) if self.keywords else []

    def set_keywords(self, keywords_list):
        self.keywords = json.dumps(keywords_list)

    def get_target_groups(self):
        return json.loads(self.target_groups) if self.target_groups else []

    def set_target_groups(self, groups_list):
        self.target_groups = json.dumps(groups_list)

    def get_mailing_groups(self):
        return json.loads(self.mailing_groups) if self.mailing_groups else []

    def set_mailing_groups(self, groups_list):
        self.mailing_groups = json.dumps(groups_list)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    user = relationship("User", back_populates="sessions")

    # Данные аккаунта
    account_phone = Column(String)
    account_name = Column(String)
    session_string = Column(Text)  # Зашифрованная сессия
    is_active = Column(Boolean, default=True)

    # Статистика
    messages_parsed = Column(Integer, default=0)
    clients_found = Column(Integer, default=0)
    messages_sent = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    last_used = Column(DateTime, default=datetime.utcnow)


class FoundClient(Base):
    __tablename__ = "found_clients"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    session_id = Column(Integer, ForeignKey("user_sessions.id"))

    # Данные клиента
    message_id = Column(Integer)
    chat_id = Column(Integer)
    chat_name = Column(String)
    sender_id = Column(Integer)
    sender_name = Column(String)
    text = Column(Text)
    date = Column(DateTime)
    category = Column(String)
    score = Column(Integer)
    message_link = Column(String)

    # Статус
    is_processed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class MailingHistory(Base):
    __tablename__ = "mailing_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    session_id = Column(Integer, ForeignKey("user_sessions.id"))

    group_name = Column(String)
    message_text = Column(Text)
    status = Column(String)  # success, error
    error_text = Column(String, nullable=True)

    sent_at = Column(DateTime, default=datetime.utcnow)


# Создаем таблицы
Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
