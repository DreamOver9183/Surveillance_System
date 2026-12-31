from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

# hide_parameters：資料庫例外不輸出參數，避免 RTSP 密碼進入日誌
engine = create_engine(get_settings().database_url, hide_parameters=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
