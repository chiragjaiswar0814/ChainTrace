from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    investigator_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(40), default="Open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    evidence_items: Mapped[list[EvidenceItem]] = relationship(
        back_populates="case",
        cascade="all, delete-orphan",
        order_by=lambda: EvidenceItem.created_at.desc(),
    )


class EvidenceItem(Base):
    __tablename__ = "evidence_items"
    __table_args__ = (
        UniqueConstraint("evidence_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    case_db_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    case: Mapped[Case] = relationship(back_populates="evidence_items")

    item_name: Mapped[str] = mapped_column(String(255))
    item_type: Mapped[str] = mapped_column(String(80), index=True)
    source: Mapped[str] = mapped_column(String(120))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    collection_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    collected_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    current_custodian: Mapped[str] = mapped_column(String(120), index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    original_filesize: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    original_md5: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    original_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    last_verification_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_verification_result: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    last_verified_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_verified_filesize: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_verified_md5: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    last_verified_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    custody_events: Mapped[list[CustodyEvent]] = relationship(
        back_populates="evidence_item",
        cascade="all, delete-orphan",
        order_by=lambda: CustodyEvent.occurred_at.asc(),
    )


class CustodyEvent(Base):
    __tablename__ = "custody_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_item_db_id: Mapped[int] = mapped_column(ForeignKey("evidence_items.id"), index=True)
    evidence_item: Mapped[EvidenceItem] = relationship(back_populates="custody_events")

    from_person: Mapped[str] = mapped_column(String(120))
    to_person: Mapped[str] = mapped_column(String(120))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    purpose: Mapped[str] = mapped_column(String(200))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
