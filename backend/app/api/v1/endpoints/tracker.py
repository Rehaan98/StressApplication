"""
Fitness Tracker Data Ingestion API Endpoints

Allows users to push timestamped physiological and activity data from
wearable devices (Apple Health, Google Fit, Fitbit, Garmin, etc.) or enter
readings manually. Readings are stored as immutable history and can optionally
be turned into a stress assessment in the same call.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc

from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.tracker import TrackerReading
from backend.app.api.v1.endpoints.auth import get_current_user
from backend.app.schemas.assessment import StressAssessmentCreate
from backend.app.schemas.tracker import (
    TrackerIngestRequest,
    TrackerIngestResponse,
    TrackerAssessmentResponse,
    TrackerReadingResponse,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.stress_service import StressService

router = APIRouter()


def _assessment_from_tracker(
    data: TrackerIngestRequest,
) -> tuple[StressAssessmentCreate, List[str]]:
    """Build an assessment from a tracker reading.

    Trackers legitimately report wider ranges than a clinical stress
    assessment accepts (for example a workout heart rate above 160 BPM).
    Those values stay in the tracker reading, but are omitted here so the
    assessment schema can fill its neutral default instead of raising a
    validation error.
    """
    payload = {
        "heart_rate": data.heart_rate,
        "hrv_sdnn": data.hrv_sdnn,
        "sleep_hours": data.sleep_hours,
        "sleep_efficiency": data.sleep_efficiency,
        "physical_activity_min": data.physical_activity_min,
        "work_hours": data.work_hours,
        "screen_time_hours": data.screen_time_hours,
        "breaks_per_day": data.breaks_per_day,
        "sentiment_score": data.sentiment_score,
        "anxiety_score": data.anxiety_score,
    }
    dropped: List[str] = []
    while True:
        try:
            return StressAssessmentCreate(**payload), dropped
        except ValidationError as exc:
            invalid = {
                str(error["loc"][0])
                for error in exc.errors()
                if error.get("loc") and error["loc"][0] in payload
            }
            if not invalid:
                raise
            for field in invalid:
                payload.pop(field, None)
                dropped.append(field)


def _store_reading(db: AsyncSession, user_id: str, data: TrackerIngestRequest) -> TrackerReading:
    reading = TrackerReading(
        user_id=user_id,
        source=(data.source or "manual").strip()[:50],
        device_name=(data.device_name or "").strip()[:120] or None,
        recorded_at=data.recorded_at,
        heart_rate=data.heart_rate,
        hrv_sdnn=data.hrv_sdnn,
        sleep_hours=data.sleep_hours,
        sleep_efficiency=data.sleep_efficiency,
        physical_activity_min=data.physical_activity_min,
        work_hours=data.work_hours,
        screen_time_hours=data.screen_time_hours,
        breaks_per_day=data.breaks_per_day,
        sentiment_score=data.sentiment_score,
        anxiety_score=data.anxiety_score,
    )
    # Let the model default populate recorded_at when the client omits it.
    if reading.recorded_at is None:
        from datetime import datetime, timezone
        reading.recorded_at = datetime.now(timezone.utc)
    db.add(reading)
    return reading


@router.post(
    "/ingest",
    response_model=TrackerIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest one fitness-tracker reading",
)
async def ingest_tracker_data(
    data: TrackerIngestRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reading = _store_reading(db, current_user.id, data)
    await db.commit()
    await db.refresh(reading)

    await AuditService.record(
        "TRACKER_READING_INGESTED",
        user_id=current_user.id,
        request=request,
        details={"reading_id": reading.id, "source": reading.source},
    )
    return TrackerIngestResponse(
        reading=TrackerReadingResponse.model_validate(reading),
        message="Tracker reading saved.",
    )


@router.post(
    "/ingest-with-assessment",
    response_model=TrackerAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest tracker data and create a stress assessment",
)
async def ingest_tracker_with_assessment(
    data: TrackerIngestRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # PSS items are intentionally left unset: the assessment schema fills the
    # neutral value (2) for every skipped question. Compatible tracker metrics
    # are copied into the physiological/workload columns so they are persisted
    # as part of the assessment and used by the ML pipeline.
    assessment_data, dropped_metrics = _assessment_from_tracker(data)

    # Add the reading to the same session before creating the assessment.
    # StressService.create_assessment commits, so the reading and assessment
    # are written atomically: a validation failure never leaves a partial
    # reading behind.
    reading = _store_reading(db, current_user.id, data)
    assessment = await StressService.create_assessment(db, current_user.id, assessment_data)
    await db.refresh(reading)

    message = (
        "Tracker reading saved and a stress assessment was created with "
        "neutral questionnaire defaults. Complete the Stress Check for a "
        "full PSS-10 assessment."
    )
    if dropped_metrics:
        message += (
            f" {len(dropped_metrics)} reading value(s) were outside the "
            "assessment's supported range and used neutral defaults in the "
            "assessment: "
            + ", ".join(sorted(dropped_metrics))
            + ". The full reading is preserved in tracker history."
        )

    await AuditService.record(
        "TRACKER_ASSESSMENT_CREATED",
        user_id=current_user.id,
        request=request,
        details={
            "reading_id": reading.id,
            "assessment_id": assessment.id,
            "source": reading.source,
        },
    )
    return TrackerAssessmentResponse(
        reading=TrackerReadingResponse.model_validate(reading),
        assessment_id=assessment.id,
        total_pss=assessment.total_pss,
        message=message,
    )


@router.get(
    "/history",
    response_model=List[TrackerReadingResponse],
    summary="List recent tracker readings",
)
async def list_tracker_history(
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(TrackerReading)
        .where(TrackerReading.user_id == current_user.id)
        .order_by(desc(TrackerReading.recorded_at))
        .limit(limit)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.get(
    "/latest",
    response_model=Optional[TrackerReadingResponse],
    summary="Get the most recent tracker reading",
)
async def get_latest_tracker_reading(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(TrackerReading)
        .where(TrackerReading.user_id == current_user.id)
        .order_by(desc(TrackerReading.recorded_at))
        .limit(1)
    )
    res = await db.execute(stmt)
    return res.scalars().first()
