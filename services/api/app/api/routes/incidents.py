"""Incident management and AI analysis endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_api_key
from app.db.models import Incident, utcnow
from app.db.session import get_db
from app.domain import IncidentStatus, Severity
from app.observability.metrics import INCIDENTS_CREATED
from app.schemas.analysis import AnalysisResponse
from app.schemas.incident import IncidentCreate, IncidentList, IncidentRead, IncidentUpdate
from app.services.analysis import analyze_incident

router = APIRouter(prefix="/incidents", tags=["incidents"])


def _get_or_404(incident_id: int, db: Session) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return incident


@router.post(
    "",
    response_model=IncidentRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    summary="Create an incident",
)
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)) -> Incident:
    incident = Incident(**payload.model_dump())
    db.add(incident)
    db.commit()
    db.refresh(incident)
    INCIDENTS_CREATED.labels(severity=incident.severity).inc()
    return incident


@router.get("", response_model=IncidentList, summary="List incidents")
def list_incidents(
    status_filter: IncidentStatus | None = Query(default=None, alias="status"),
    severity: Severity | None = None,
    service: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> IncidentList:
    filters = []
    if status_filter:
        filters.append(Incident.status == status_filter)
    if severity:
        filters.append(Incident.severity == severity)
    if service:
        filters.append(Incident.service == service)

    total = db.scalar(select(func.count(Incident.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Incident)
        .where(*filters)
        .order_by(Incident.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return IncidentList(
        items=[IncidentRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{incident_id}", response_model=IncidentRead, summary="Get one incident")
def get_incident(incident_id: int, db: Session = Depends(get_db)) -> Incident:
    return _get_or_404(incident_id, db)


@router.patch(
    "/{incident_id}",
    response_model=IncidentRead,
    dependencies=[Depends(require_api_key)],
    summary="Update an incident",
)
def update_incident(
    incident_id: int, payload: IncidentUpdate, db: Session = Depends(get_db)
) -> Incident:
    incident = _get_or_404(incident_id, db)
    updates = payload.model_dump(exclude_unset=True)

    previous_status = incident.status
    for field, value in updates.items():
        setattr(incident, field, value)

    if payload.status == "resolved" and previous_status != "resolved":
        incident.resolved_at = utcnow()
    elif payload.status is not None and payload.status != "resolved":
        incident.resolved_at = None

    db.commit()
    db.refresh(incident)
    return incident


@router.delete(
    "/{incident_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_api_key)],
    summary="Delete an incident",
)
def delete_incident(incident_id: int, db: Session = Depends(get_db)) -> Response:
    incident = _get_or_404(incident_id, db)
    db.delete(incident)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{incident_id}/analyze",
    response_model=AnalysisResponse,
    dependencies=[Depends(require_api_key)],
    summary="Run AI incident analysis (RAG + severity model)",
)
def analyze(incident_id: int, db: Session = Depends(get_db)) -> AnalysisResponse:
    incident = _get_or_404(incident_id, db)
    analysis = analyze_incident(incident)

    incident.severity = analysis.predicted_severity
    incident.ai_analysis = analysis.model_dump(mode="json")
    db.commit()
    db.refresh(incident)
    return analysis
