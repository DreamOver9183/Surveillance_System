"""每台裝置自己的 RTSP 來源，以及對應的 IFC 物件"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("rtsp_url", sa.String(512)))
    op.add_column("devices", sa.Column("bim_global_id", sa.String(64)))
    op.create_unique_constraint("devices_bim_global_id_key", "devices", ["bim_global_id"])


def downgrade() -> None:
    op.drop_constraint("devices_bim_global_id_key", "devices")
    op.drop_column("devices", "bim_global_id")
    op.drop_column("devices", "rtsp_url")
