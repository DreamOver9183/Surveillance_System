"""導入 Alembic 之前的 devices 資料表"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("location", sa.String(255), nullable=False),
        sa.Column("ip_address", sa.String(45), nullable=False, unique=True),
        sa.Column("mac_address", sa.String(32), nullable=False, unique=True),
        sa.Column("serial_number", sa.String(80), nullable=False, unique=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("manufacturer", sa.String(120), nullable=False),
        sa.Column("manufacture_date", sa.Date(), nullable=False),
        sa.Column("warranty_expiry", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_devices_id", "devices", ["id"])


def downgrade() -> None:
    op.drop_table("devices")
