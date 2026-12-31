from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="online")
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False, unique=True)
    mac_address: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    serial_number: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(120), nullable=False)
    manufacture_date: Mapped[date] = mapped_column(Date, nullable=False)
    warranty_expiry: Mapped[date] = mapped_column(Date, nullable=False)
    # 空值代表沿用 CAMERA_RTSP_URL
    rtsp_url: Mapped[str | None] = mapped_column(String(512))
    # 對應 IFC 物件的 GlobalId，一台 3D 攝影機只能連結一台裝置
    bim_global_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
