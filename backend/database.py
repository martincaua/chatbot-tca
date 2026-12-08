from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

import os

# O .env fica na raiz do projeto (um nível acima de backend/), como no llm_service.py
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

# Por padrão usa um SQLite dentro de backend/. Para trocar (ex.: PostgreSQL),
# defina DATABASE_URL no .env.
DB_PADRAO = f"sqlite:///{Path(__file__).resolve().parent / 'app.db'}"
DATABASE_URL = os.getenv("DATABASE_URL", DB_PADRAO)

# check_same_thread só é necessário para SQLite
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db():
    """Dependência do FastAPI: abre uma sessão do banco por requisição e fecha no final."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
