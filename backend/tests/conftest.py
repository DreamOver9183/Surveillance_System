from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text

from app.config import Settings
from app.database import SessionLocal, engine
from app.main import create_app
from app.migrate import upgrade
from app.models import Device

SHARED_RTSP_URL = "rtsp://viewer:shared-secret@shared.example:554/live"


class FakeStreams:
    """不連線也不載入模型的串流服務，記錄收到的呼叫。"""

    def __init__(self):
        self.detecting: set[int] = set()
        self.synced: list[tuple[int, str]] = []
        self.removed: list[int] = []

    def start(self): ...

    def stop(self): ...

    def sync(self, device):
        self.synced.append((device.id, device.status))
        if device.status != "online":
            self.detecting.discard(device.id)

    def remove(self, device_id):
        self.removed.append(device_id)
        self.detecting.discard(device_id)

    def is_connected(self):
        return True

    def is_detection_enabled(self, device_id):
        return device_id in self.detecting

    def set_detection_enabled(self, device_id, enabled):
        (self.detecting.add if enabled else self.detecting.discard)(device_id)

    def latest_face_count(self):
        return 2


@pytest.fixture(scope="session", autouse=True)
def _database():
    assert engine.url.database.endswith("_test"), "測試只能在 *_test 資料庫執行"
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    upgrade(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        session.execute(delete(Device))
        session.commit()
        yield session


@pytest.fixture
def streams():
    return FakeStreams()


@pytest.fixture
def client(db, streams):
    settings = Settings(camera_rtsp_url=SHARED_RTSP_URL)
    # MCP 會檢查 Host，測試用戶端必須使用允許清單內的主機
    with TestClient(create_app(settings, streams), base_url="http://localhost:8000") as test_client:
        yield test_client


def device_data(index: int = 1, **overrides):
    return {
        "name": f"Camera {index}",
        "status": "online",
        "location": "1F",
        "ip_address": f"10.0.0.{index}",
        "mac_address": f"00:1A:C2:10:00:{index:02X}",
        "serial_number": f"SN-{index}",
        "model": "C200",
        "manufacturer": "SecureEye",
        "manufacture_date": "2024-01-15",
        "warranty_expiry": "2027-01-15",
        **overrides,
    }


@pytest.fixture
def add_device(db):
    """繞過驗證直接寫入資料庫，用來準備既有資料。"""

    def add(index: int = 1, **overrides) -> int:
        values = device_data(index, **overrides)
        for field in ("manufacture_date", "warranty_expiry"):
            values[field] = date.fromisoformat(values[field])
        device = Device(**values)
        db.add(device)
        db.commit()
        return device.id

    return add
