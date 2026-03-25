from __future__ import annotations

import shutil
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.init_app import init_db
from app.models import Case, CustodyEvent, EvidenceItem
from app.services.hashing import compute_md5_sha256
from app.web.flash import FlashMiddleware, flash_response


templates = Jinja2Templates(directory=str((settings.project_root / "templates").resolve()))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.demo_mode:
        from app.db import SessionLocal
        from app.init_app import seed_demo_data

        with SessionLocal() as db:
            seed_demo_data(db, settings.project_root / "sample_data" / "demo_seed.json")

    yield


app = FastAPI(title="ChainTrace", docs_url=None, redoc_url=None, lifespan=lifespan)
app.add_middleware(FlashMiddleware)

app.mount(
    "/static",
    StaticFiles(directory=str((settings.project_root / "static").resolve())),
    name="static",
)


def _render(request: Request, name: str, context: dict, status_code: int = 200) -> HTMLResponse:
    base = {
        "request": request,
        "flash_messages": getattr(request.state, "flash_messages", []),
        "now": datetime.utcnow(),
    }
    base.update(context)
    return templates.TemplateResponse(request, name, base, status_code=status_code)


def _parse_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(val)
    except ValueError:
        return None


def _parse_dt_local(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val)
    except ValueError:
        return None


def _get_case(db: Session, case_id: str) -> Optional[Case]:
    return db.scalar(select(Case).where(Case.case_id == case_id))


def _get_evidence(db: Session, evidence_id: str) -> Optional[EvidenceItem]:
    return db.scalar(select(EvidenceItem).where(EvidenceItem.evidence_id == evidence_id))


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    total_cases = db.scalar(select(func.count()).select_from(Case)) or 0
    total_evidence = db.scalar(select(func.count()).select_from(EvidenceItem)) or 0

    recent_evidence = db.scalars(select(EvidenceItem).order_by(EvidenceItem.created_at.desc()).limit(8)).all()

    verif_ok = db.scalar(select(func.count()).select_from(EvidenceItem).where(EvidenceItem.last_verification_result == "match")) or 0
    verif_bad = db.scalar(select(func.count()).select_from(EvidenceItem).where(EvidenceItem.last_verification_result == "mismatch")) or 0
    verif_none = db.scalar(select(func.count()).select_from(EvidenceItem).where(EvidenceItem.last_verification_result.is_(None))) or 0

    recent_events = (
        db.query(CustodyEvent)
        .order_by(CustodyEvent.occurred_at.desc())
        .limit(8)
        .all()
    )

    return _render(
        request,
        "dashboard.html",
        {
            "total_cases": total_cases,
            "total_evidence": total_evidence,
            "recent_evidence": recent_evidence,
            "verif_ok": verif_ok,
            "verif_bad": verif_bad,
            "verif_none": verif_none,
            "recent_events": recent_events,
        },
    )


@app.get("/cases", response_class=HTMLResponse)
def list_cases(
    request: Request,
    status: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(Case)

    if status:
        stmt = stmt.where(Case.status == status)

    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Case.case_id.ilike(like), Case.title.ilike(like), Case.investigator_name.ilike(like)))

    cases = db.scalars(stmt.order_by(Case.created_at.desc())).all()
    statuses = ["Open", "In Review", "Closed"]

    return _render(
        request,
        "cases/list.html",
        {"cases": cases, "status": status, "q": q or "", "statuses": statuses},
    )


@app.get("/cases/new", response_class=HTMLResponse)
def new_case_form(request: Request):
    return _render(request, "cases/new.html", {})


@app.post("/cases/new")
def create_case(
    request: Request,
    case_id: str = Form(...),
    title: str = Form(...),
    investigator_name: str = Form(...),
    status: str = Form("Open"),
    notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    case_id = case_id.strip()
    title = title.strip()
    investigator_name = investigator_name.strip()

    if not case_id or not title or not investigator_name:
        resp = RedirectResponse(url="/cases/new", status_code=303)
        return flash_response(resp, "Case ID, title, and investigator name are required.", category="danger")

    if _get_case(db, case_id):
        resp = RedirectResponse(url="/cases/new", status_code=303)
        return flash_response(resp, f"Case ID '{case_id}' already exists.", category="warning")

    case = Case(case_id=case_id, title=title, investigator_name=investigator_name, status=status, notes=notes)
    db.add(case)
    db.commit()

    resp = RedirectResponse(url=f"/cases/{case.case_id}", status_code=303)
    return flash_response(resp, "Case created.", category="success")


@app.get("/cases/{case_id}", response_class=HTMLResponse)
def case_detail(request: Request, case_id: str, db: Session = Depends(get_db)):
    case = _get_case(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return _render(request, "cases/detail.html", {"case": case})


@app.get("/cases/{case_id}/report", response_class=HTMLResponse)
def case_report(request: Request, case_id: str, db: Session = Depends(get_db)):
    case = _get_case(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return _render(request, "reports/case_report.html", {"case": case})


@app.get("/cases/{case_id}/evidence/new", response_class=HTMLResponse)
def new_evidence_form(request: Request, case_id: str, db: Session = Depends(get_db)):
    case = _get_case(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    item_types = ["Disk Image", "Mobile Extract", "Memory Dump", "Document", "Log", "Other"]
    return _render(request, "evidence/new.html", {"case": case, "item_types": item_types})


@app.post("/cases/{case_id}/evidence/new")
def create_evidence(
    request: Request,
    case_id: str,
    evidence_id: str = Form(...),
    item_name: str = Form(...),
    item_type: str = Form(...),
    source: str = Form(...),
    description: Optional[str] = Form(None),
    collection_date: Optional[str] = Form(None),
    collected_by: Optional[str] = Form(None),
    current_custodian: str = Form(...),
    notes: Optional[str] = Form(None),
    original_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    case = _get_case(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    evidence_id = evidence_id.strip()
    item_name = item_name.strip()
    current_custodian = current_custodian.strip()

    if not evidence_id or not item_name or not current_custodian:
        resp = RedirectResponse(url=f"/cases/{case_id}/evidence/new", status_code=303)
        return flash_response(resp, "Evidence ID, item name, and current custodian are required.", category="danger")

    if _get_evidence(db, evidence_id):
        resp = RedirectResponse(url=f"/cases/{case_id}/evidence/new", status_code=303)
        return flash_response(resp, f"Evidence ID '{evidence_id}' already exists.", category="warning")

    item = EvidenceItem(
        evidence_id=evidence_id,
        case_db_id=case.id,
        item_name=item_name,
        item_type=item_type,
        source=source,
        description=description,
        collection_date=_parse_date(collection_date),
        collected_by=collected_by,
        current_custodian=current_custodian,
        notes=notes,
    )

    if original_file and original_file.filename:
        try:
            md5_hex, sha256_hex = compute_md5_sha256(original_file.file)
            item.original_md5 = md5_hex
            item.original_sha256 = sha256_hex
            item.original_filename = Path(original_file.filename).name

            original_path = settings.uploads_dir / "original" / f"{evidence_id}__{item.original_filename}"
            original_file.file.seek(0)
            with original_path.open("wb") as f:
                shutil.copyfileobj(original_file.file, f)
            item.original_filesize = original_path.stat().st_size

        except Exception:
            resp = RedirectResponse(url=f"/cases/{case_id}/evidence/new", status_code=303)
            return flash_response(resp, "Unable to process uploaded file for hashing.", category="danger")

    db.add(item)
    db.flush()

    db.add(
        CustodyEvent(
            evidence_item_db_id=item.id,
            from_person="Collection",
            to_person=current_custodian,
            purpose="Initial collection",
            occurred_at=datetime.utcnow(),
        )
    )
    db.commit()

    resp = RedirectResponse(url=f"/evidence/{item.evidence_id}", status_code=303)
    return flash_response(resp, "Evidence item added.", category="success")


@app.get("/evidence", response_class=HTMLResponse)
def list_evidence(
    request: Request,
    q: Optional[str] = None,
    item_type: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(EvidenceItem)

    if item_type:
        stmt = stmt.where(EvidenceItem.item_type == item_type)

    if status == "verified":
        stmt = stmt.where(EvidenceItem.last_verification_result == "match")
    elif status == "mismatch":
        stmt = stmt.where(EvidenceItem.last_verification_result == "mismatch")
    elif status == "unverified":
        stmt = stmt.where(EvidenceItem.last_verification_result.is_(None))

    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                EvidenceItem.evidence_id.ilike(like),
                EvidenceItem.item_name.ilike(like),
                EvidenceItem.current_custodian.ilike(like),
            )
        )

    evidence = db.scalars(stmt.order_by(EvidenceItem.created_at.desc()).limit(200)).all()

    item_types = [r[0] for r in db.execute(select(EvidenceItem.item_type).distinct().order_by(EvidenceItem.item_type)).all()]
    return _render(
        request,
        "evidence/list.html",
        {
            "evidence": evidence,
            "q": q or "",
            "item_type": item_type,
            "status": status,
            "item_types": item_types,
        },
    )


@app.get("/evidence/{evidence_id}", response_class=HTMLResponse)
def evidence_detail(request: Request, evidence_id: str, db: Session = Depends(get_db)):
    item = _get_evidence(db, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")

    return _render(request, "evidence/detail.html", {"item": item})


@app.get("/evidence/{evidence_id}/report", response_class=HTMLResponse)
def evidence_report(request: Request, evidence_id: str, db: Session = Depends(get_db)):
    item = _get_evidence(db, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")

    return _render(request, "reports/evidence_report.html", {"item": item})


@app.post("/evidence/{evidence_id}/verify")
def verify_evidence(
    request: Request,
    evidence_id: str,
    verify_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    item = _get_evidence(db, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")

    if not item.original_md5 or not item.original_sha256:
        resp = RedirectResponse(url=f"/evidence/{evidence_id}", status_code=303)
        return flash_response(resp, "No original hashes are stored for this item.", category="warning")

    if not verify_file.filename:
        resp = RedirectResponse(url=f"/evidence/{evidence_id}", status_code=303)
        return flash_response(resp, "No file provided for verification.", category="danger")

    try:
        md5_hex, sha256_hex = compute_md5_sha256(verify_file.file)
        item.last_verified_md5 = md5_hex
        item.last_verified_sha256 = sha256_hex
        item.last_verified_filename = Path(verify_file.filename).name

        verification_path = (
            settings.uploads_dir
            / "verifications"
            / f"{evidence_id}__{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}__{item.last_verified_filename}"
        )
        verify_file.file.seek(0)
        with verification_path.open("wb") as f:
            shutil.copyfileobj(verify_file.file, f)
        item.last_verified_filesize = verification_path.stat().st_size

    except Exception:
        resp = RedirectResponse(url=f"/evidence/{evidence_id}", status_code=303)
        return flash_response(resp, "Unable to process verification file.", category="danger")

    item.last_verification_at = datetime.utcnow()
    if item.original_md5 == item.last_verified_md5 and item.original_sha256 == item.last_verified_sha256:
        item.last_verification_result = "match"
        msg = "Verification successful: hashes match the original."
        category = "success"
    else:
        item.last_verification_result = "mismatch"
        msg = "Verification failed: hashes do not match the original."
        category = "danger"

    db.commit()

    resp = RedirectResponse(url=f"/evidence/{evidence_id}", status_code=303)
    return flash_response(resp, msg, category=category)


@app.get("/evidence/{evidence_id}/custody/new", response_class=HTMLResponse)
def new_custody_form(request: Request, evidence_id: str, db: Session = Depends(get_db)):
    item = _get_evidence(db, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")

    return _render(request, "custody/new.html", {"item": item})


@app.post("/evidence/{evidence_id}/custody/new")
def create_custody_event(
    request: Request,
    evidence_id: str,
    from_person: str = Form(...),
    to_person: str = Form(...),
    occurred_at: Optional[str] = Form(None),
    purpose: str = Form(...),
    notes: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    item = _get_evidence(db, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence not found")

    from_person = from_person.strip()
    to_person = to_person.strip()
    purpose = purpose.strip()

    if not from_person or not to_person or not purpose:
        resp = RedirectResponse(url=f"/evidence/{evidence_id}/custody/new", status_code=303)
        return flash_response(resp, "From, To, and Purpose are required.", category="danger")

    ev_dt = _parse_dt_local(occurred_at) or datetime.utcnow()

    db.add(
        CustodyEvent(
            evidence_item_db_id=item.id,
            from_person=from_person,
            to_person=to_person,
            purpose=purpose,
            occurred_at=ev_dt,
            notes=notes,
        )
    )

    item.current_custodian = to_person
    db.commit()

    resp = RedirectResponse(url=f"/evidence/{evidence_id}", status_code=303)
    return flash_response(resp, "Custody event recorded.", category="success")


@app.get("/search", response_class=HTMLResponse)
def search(request: Request, q: Optional[str] = None, db: Session = Depends(get_db)):
    q = (q or "").strip()
    cases: list[Case] = []
    evidence: list[EvidenceItem] = []

    if q:
        like = f"%{q}%"
        cases = db.scalars(
            select(Case)
            .where(or_(Case.case_id.ilike(like), Case.title.ilike(like), Case.investigator_name.ilike(like)))
            .order_by(Case.created_at.desc())
            .limit(20)
        ).all()

        evidence = db.scalars(
            select(EvidenceItem)
            .where(
                or_(
                    EvidenceItem.evidence_id.ilike(like),
                    EvidenceItem.item_name.ilike(like),
                    EvidenceItem.current_custodian.ilike(like),
                )
            )
            .order_by(EvidenceItem.created_at.desc())
            .limit(50)
        ).all()

    return _render(request, "search.html", {"q": q, "cases": cases, "evidence": evidence})


@app.exception_handler(404)
def not_found(request: Request, exc: HTTPException):
    return _render(request, "errors/404.html", {"detail": getattr(exc, "detail", "Not found")}, status_code=404)


@app.exception_handler(500)
def server_error(request: Request, exc: Exception):
    return _render(request, "errors/500.html", {"detail": "An unexpected error occurred."}, status_code=500)
