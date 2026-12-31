"""在獨立的 schema 驗證：導入 Alembic 前的資料庫可升級、可降級，既有資料不變。"""

import pytest
from sqlalchemy import create_engine, inspect, text

from app.database import engine as main_engine
from app.migrate import downgrade, upgrade

# 直接取自導入 Alembic 之前由 SQLAlchemy create_all 產生的資料表
LEGACY_SCHEMA = """
CREATE TABLE devices (
    id SERIAL NOT NULL PRIMARY KEY,
    name VARCHAR(120) NOT NULL, status VARCHAR(30) NOT NULL, location VARCHAR(255) NOT NULL,
    ip_address VARCHAR(45) NOT NULL UNIQUE, mac_address VARCHAR(32) NOT NULL UNIQUE,
    serial_number VARCHAR(80) NOT NULL UNIQUE, model VARCHAR(120) NOT NULL,
    manufacturer VARCHAR(120) NOT NULL, manufacture_date DATE NOT NULL, warranty_expiry DATE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);
CREATE INDEX ix_devices_id ON devices (id);
INSERT INTO devices (name, status, location, ip_address, mac_address, serial_number, model,
                     manufacturer, manufacture_date, warranty_expiry, created_at, updated_at) VALUES
 ('合規', 'online', '1F', '10.0.0.1', '00:1A:C2:10:00:01', 'A', 'M', 'X', '2024-01-01', '2027-01-01', now(), now()),
 ('不合規', 'offline', '2F', '999.9.9.9', 'not-a-mac-addr', 'B', 'M', 'X', '2024-01-01', '2001-01-01', now(), now());
"""


@pytest.fixture
def scratch():
    schema = "migration_test"
    with main_engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE; CREATE SCHEMA {schema}"))
    engine = create_engine(main_engine.url, connect_args={"options": f"-csearch_path={schema}"})
    yield engine
    engine.dispose()
    with main_engine.begin() as connection:
        connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))


def rows(engine):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(text("SELECT * FROM devices ORDER BY id")).mappings()]


def columns(engine):
    return {column["name"] for column in inspect(engine).get_columns("devices")}


def test_legacy_database_survives_upgrade_and_downgrade(scratch):
    with scratch.begin() as connection:
        connection.execute(text(LEGACY_SCHEMA))
    before = rows(scratch)
    assert len(before) == 2

    upgrade(scratch)
    after = rows(scratch)
    assert [{key: row[key] for key in before[0]} for row in after] == before
    assert all(row["rtsp_url"] is None and row["bim_global_id"] is None for row in after)

    upgrade(scratch)  # 重複執行不得出錯，也不得再塞入範例資料
    assert rows(scratch) == after

    downgrade(scratch, "0001")
    assert columns(scratch) == set(before[0])
    assert rows(scratch) == before


def test_new_database_gets_sample_devices_once(scratch):
    upgrade(scratch)
    assert [row["name"] for row in rows(scratch)] == ["North Lobby Camera", "Parking Entrance Camera"]
    with scratch.begin() as connection:
        connection.execute(text("DELETE FROM devices"))
    upgrade(scratch)
    assert rows(scratch) == []


def test_models_match_migrations(scratch):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.models import Base

    upgrade(scratch)
    with scratch.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_failed_migration_exits_nonzero(monkeypatch, capsys):
    from app import migrate

    def fail(_engine):
        raise RuntimeError("boom")

    monkeypatch.setattr(migrate, "upgrade", fail)
    assert migrate.main([]) == 1
    assert "boom" in capsys.readouterr().err
