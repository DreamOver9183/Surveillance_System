"""集中管理環境變數。欄位名稱的大寫即為環境變數名稱。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor"
    public_api_base_url: str = "http://localhost:8000"

    # 裝置沒填自己的 rtsp_url 時沿用；空字串代表沒有共用來源
    camera_rtsp_url: str = "rtsp://localhost:554/live"
    camera_stream_fps: int = 30

    face_detection_fps: int = 5
    yolo_face_model_url: str = (
        "https://github.com/YapaLab/yolo-face/releases/download/1.0.0/yolov8n-face.pt"
    )
    models_dir: Path = BACKEND_DIR / "models"


@lru_cache
def get_settings() -> Settings:
    return Settings()
