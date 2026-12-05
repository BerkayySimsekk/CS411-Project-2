from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent.ats_schemas import (
    CandidateCreate,
    CandidateOut,
    CandidatePage,
    CandidateUpdate,
    HireRequest,
    HireResult,
    RequisitionCreate,
    RequisitionOut,
    RequisitionPage,
    RequisitionStatusUpdate,
    ScorecardCreate,
    SkillTickUpdate,
)
from app.modules.talent.ats_service import (
    add_scorecard,
    create_candidate,
    create_candidate_with_cv,
    create_requisition,
    get_requisition,
    hire_candidate,
    list_candidates,
    list_requisitions,
    open_candidate_cv,
    replace_candidate_cv,
    set_skill_ticks,
    update_candidate,
    update_requisition_status,
)
from app.modules.talent.schema_guard import ensure_talent_ats_schema
from app.modules.talent.schemas import ModuleStarterSummaryOut
from app.modules.talent.service import get_talent_starter_summary

ensure_talent_ats_schema()

router = APIRouter(prefix="/talent", tags=["Module 2: Talent & Development (Person 2)"])


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_talent_starter_summary(db)


@router.get("/requisitions", response_model=RequisitionPage)
def read_requisitions(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionPage:
    return list_requisitions(
        db,
        current_user,
        limit=limit,
        offset=offset,
        status_filter=status_filter,
    )


@router.post("/requisitions", response_model=RequisitionOut, status_code=201)
def post_requisition(
    payload: RequisitionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return create_requisition(db, current_user, payload)


@router.get("/requisitions/{requisition_id}", response_model=RequisitionOut)
def read_requisition(
    requisition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return get_requisition(db, current_user, requisition_id)


@router.patch("/requisitions/{requisition_id}", response_model=RequisitionOut)
def patch_requisition_status(
    requisition_id: int,
    payload: RequisitionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RequisitionOut:
    return update_requisition_status(db, current_user, requisition_id, payload)


@router.get("/requisitions/{requisition_id}/candidates", response_model=CandidatePage)
def read_candidates(
    requisition_id: int,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidatePage:
    return list_candidates(db, current_user, requisition_id, limit=limit, offset=offset)


@router.post("/candidates", response_model=CandidateOut, status_code=201)
def post_candidate(
    payload: CandidateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return create_candidate(db, current_user, payload)


@router.post("/candidates/upload", response_model=CandidateOut, status_code=201)
def post_candidate_upload(
    requisition_id: int = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str | None = Form(default=None),
    applied_date: date | None = Form(default=None),
    cv: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return create_candidate_with_cv(
        db,
        current_user,
        requisition_id=requisition_id,
        full_name=full_name,
        email=email,
        phone=phone,
        applied_date=applied_date,
        upload=cv,
    )


@router.post("/candidates/{candidate_id}/cv", response_model=CandidateOut)
def post_candidate_cv(
    candidate_id: int,
    cv: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return replace_candidate_cv(db, current_user, candidate_id, cv)


@router.get("/candidates/{candidate_id}/cv")
def download_candidate_cv(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    path, filename, mime = open_candidate_cv(db, current_user, candidate_id)
    return FileResponse(path, media_type=mime, filename=filename)


@router.put("/candidates/{candidate_id}/skill-ticks", response_model=CandidateOut)
def put_skill_ticks(
    candidate_id: int,
    payload: SkillTickUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return set_skill_ticks(db, current_user, candidate_id, payload)


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
def patch_candidate(
    candidate_id: int,
    payload: CandidateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return update_candidate(db, current_user, candidate_id, payload)


@router.post("/candidates/{candidate_id}/scorecards", response_model=CandidateOut, status_code=201)
def post_scorecard(
    candidate_id: int,
    payload: ScorecardCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    return add_scorecard(db, current_user, candidate_id, payload)


@router.post("/candidates/{candidate_id}/hire", response_model=HireResult)
def post_hire(
    candidate_id: int,
    payload: HireRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HireResult:
    return hire_candidate(db, current_user, candidate_id, payload)
