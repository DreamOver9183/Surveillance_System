"""集中管理環境變數。欄位名稱的大寫即為環境變數名稱。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from .rtsp import check_rtsp_url, normalize_rtsp_url

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor"
    public_api_base_url: str = "http://localhost:8000"
    # 除了 localhost 與 IP 位址以外，允許用來連線的主機名稱，以逗號分隔
    allowed_hosts: str = ""

    # 裝置沒填自己的 rtsp_url 時沿用；空字串代表沒有共用來源
    camera_rtsp_url: str = "rtsp://localhost:554/live"
    camera_stream_fps: int = 30

    face_detection_fps: int = 5
    yolo_face_model_url: str = (
        "https://github.com/YapaLab/yolo-face/releases/download/1.0.0/yolov8n-face.pt"
    )
    # 改用其他模型時須一併提供雜湊；設為空字串則略過驗證
    yolo_face_model_sha256: str = "d545bf1add5aa736a4febac4f4f9245a6d596cd0fe70d5d57989fe0cb9e626ca"
    # 偵測使用的 CPU 執行緒數
    detection_threads: int = 2
    models_dir: Path = BACKEND_DIR / "models"

    @property
    def shared_rtsp_error(self) -> str | None:
        """共用來源不合法的原因，不含網址內容。"""
        url = self.camera_rtsp_url.strip()
        return check_rtsp_url(url) if url else None

    @property
    def shared_rtsp_url(self) -> str | None:
        """可使用的共用來源；沒有設定或不合法時為 None。"""
        url = self.camera_rtsp_url.strip()
        return normalize_rtsp_url(url) if url and not self.shared_rtsp_error else None


@lru_cache
def get_settings() -> Settings:
    return Settings()
