"""把資料庫升級到最新版本。

用法：
    python -m app.migrate                  升級到最新版（容器啟動時執行）
    python -m app.migrate downgrade 0001   降級到指定版本
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect
from sqlalchemy.orm import Session

from .models import Device

BASELINE = "0001"

SAMPLE_DEVICES = [
    {
        "name": "North Lobby Camera",
        "status": "online",
        "location": "1F 北側大廳",
        "ip_address": "127.0.0.11",
        "mac_address": "00:1A:C2:10:00:11",
        "serial_number": "CAM-100011",
        "model": "VisionPro C200",
        "manufacturer": "SecureEye",
        "manufacture_date": date(2024, 1, 15),
        "warranty_expiry": date(2027, 1, 15),
    },
    {
        "name": "Parking Entrance Camera",
        "status": "maintenance",
        "location": "B1 停車場入口",
        "ip_address": "127.0.0.25",
        "mac_address": "00:1A:C2:10:00:25",
        "serial_number": "CAM-100025",
        "model": "VisionPro P450",
        "manufacturer": "SecureEye",
        "manufacture_date": date(2023, 8, 3),
        "warranty_expiry": date(2026, 8, 3),
    },
]


def _config(connection) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parent / "migrations"))
    config.attributes["connection"] = connection
    return config


def upgrade(engine: Engine, revision: str = "head") -> None:
    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())
        config = _config(connection)
        is_new_database = "devices" not in tables
        if not is_new_database and "alembic_version" not in tables:
            # 導入 Alembic 之前建立的資料庫：標記為基準版本，不重建資料表
            command.stamp(config, BASELINE)
        command.upgrade(config, revision)
        if is_new_database and revision == "head":
            with Session(bind=connection) as db:
                db.add_all(Device(**values) for values in SAMPLE_DEVICES)
                db.flush()


def downgrade(engine: Engine, revision: str) -> None:
    with engine.begin() as connection:
        command.downgrade(_config(connection), revision)


def main(argv: list[str]) -> int:
    from .database import engine

    try:
        if argv[:1] == ["downgrade"] and len(argv) == 2:
            downgrade(engine, argv[1])
        elif not argv:
            upgrade(engine)
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except Exception as exc:
        print(f"資料庫遷移失敗，服務不會啟動：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print("資料庫已是最新版本" if not argv else f"已降級到 {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
