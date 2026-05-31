from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import JSON, TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: object,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: object,
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    pass


class PatientRequestRow(Base):
    __tablename__ = "patient_requests"
    __table_args__ = (
        Index(
            "ix_patient_requests_department_status",
            "department",
            "status",
            "updated_at",
        ),
        Index(
            "ix_patient_requests_group_status",
            "patient_id",
            "department",
            "status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(128), nullable=False)
    department: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class InboxItemRow(Base):
    __tablename__ = "inbox_items"
    __table_args__ = (
        UniqueConstraint("external_item_id", name="uq_inbox_items_external_item_id"),
        Index("ix_inbox_items_request_status", "request_id", "status"),
        Index("ix_inbox_items_department_status", "department", "status", "updated_at"),
        Index("ix_inbox_items_patient_department", "patient_id", "department"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    external_item_id: Mapped[str] = mapped_column(String(128), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(128), nullable=False)
    department: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    medications: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    request_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("patient_requests.id"),
        nullable=True,
    )
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
