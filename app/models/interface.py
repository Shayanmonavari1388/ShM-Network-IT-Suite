"""Network interface snapshot model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class NetworkInterface(Base):
    __tablename__ = "network_interfaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mac: Mapped[Optional[str]] = mapped_column(String(17), nullable=True)
    ipv4: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    ipv6: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    gateway: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    dns: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON list
    mtu: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    speed: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="unknown")
    stats_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
