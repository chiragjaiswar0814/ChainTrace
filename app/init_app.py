from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import engine
from app.models import Base, Case, CustodyEvent, EvidenceItem


def ensure_dirs() -> None:
    settings.instance_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    (settings.uploads_dir / "original").mkdir(parents=True, exist_ok=True)
    (settings.uploads_dir / "verifications").mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    ensure_dirs()
    Base.metadata.create_all(bind=engine)


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except ValueError:
        return None


def seed_demo_data(db: Session, demo_json_path: Path) -> None:
    existing = db.scalar(select(Case.id).limit(1))
    if existing is not None:
        return

    if not demo_json_path.exists():
        return

    payload = json.loads(demo_json_path.read_text(encoding="utf-8"))

    for c in payload.get("cases", []):
        case = Case(
            case_id=c["case_id"],
            title=c["title"],
            investigator_name=c["investigator_name"],
            status=c.get("status", "Open"),
            notes=c.get("notes"),
            created_at=_parse_dt(c.get("created_at")) or datetime.utcnow(),
        )
        db.add(case)
        db.flush()

        for e in c.get("evidence_items", []):
            item = EvidenceItem(
                evidence_id=e["evidence_id"],
                case_db_id=case.id,
                item_name=e["item_name"],
                item_type=e.get("item_type", "Other"),
                source=e.get("source", "Unknown"),
                description=e.get("description"),
                collection_date=None,
                collected_by=e.get("collected_by"),
                current_custodian=e.get("current_custodian", case.investigator_name),
                notes=e.get("notes"),
                original_filename=e.get("original_filename"),
                original_filesize=e.get("original_filesize"),
                original_md5=e.get("original_md5"),
                original_sha256=e.get("original_sha256"),
                last_verification_at=_parse_dt(e.get("last_verification_at")),
                last_verification_result=e.get("last_verification_result"),
            )
            db.add(item)
            db.flush()

            for ev in e.get("custody_events", []):
                custody = CustodyEvent(
                    evidence_item_db_id=item.id,
                    from_person=ev.get("from_person", "Unknown"),
                    to_person=ev.get("to_person", "Unknown"),
                    occurred_at=_parse_dt(ev.get("occurred_at")) or datetime.utcnow(),
                    purpose=ev.get("purpose", "Transfer"),
                    notes=ev.get("notes"),
                )
                db.add(custody)

    db.commit()
