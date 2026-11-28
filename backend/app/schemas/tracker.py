"""
Fitness tracker ingestion schemas.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator

METRIC_FIELDS = (
    "heart_rate",
    "hrv_sdnn",
    "sleep_hours",
    "sleep_efficiency",
    "physical_activity_min",
    "work_hours",
    "screen_time_hours",
    "breaks_per_day",
    "sentiment_score",
    "anxiety_score",
)


class TrackerIngestRequest(BaseModel):
    source: str = Field(default="manual", max_length=50)
    device_name: Optional[str] = Field(default=None, max_length=120)
    recorded_at: Optional[datetime] = None

    heart_rate: Optional[float] = Field(default=None, ge=40, le=220)
    hrv_sdnn: Optional[float] = Field(default=None, ge=1, le=250)
    sleep_hours: Optional[float] = Field(default=None, ge=0, le=24)
    sleep_efficiency: Optional[float] = Field(default=None, ge=0, le=100)
    physical_activity_min: Optional[float] = Field(default=None, ge=0, le=600)

    work_hours: Optional[float] = Field(default=None, ge=0, le=24)
    screen_time_hours: Optional[float] = Field(default=None, ge=0, le=24)
    breaks_per_day: Optional[int] = Field(default=None, ge=0, le=50)
    sentiment_score: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    anxiety_score: Optional[float] = Field(default=None, ge=0.0, le=10.0)

    @model_validator(mode="after")
    def require_at_least_one_metric(self):
        if not any(getattr(self, field) is not None for field in METRIC_FIELDS):
            raise ValueError("Provide at least one tracker metric.")
        return self


class TrackerReadingResponse(BaseModel):
    id: str
    user_id: str
    source: str
    device_name: Optional[str] = None
    recorded_at: datetime
    heart_rate: Optional[float] = None
    hrv_sdnn: Optional[float] = None
    sleep_hours: Optional[float] = None
    sleep_efficiency: Optional[float] = None
    physical_activity_min: Optional[float] = None
    work_hours: Optional[float] = None
    screen_time_hours: Optional[float] = None
    breaks_per_day: Optional[int] = None
    sentiment_score: Optional[float] = None
    anxiety_score: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TrackerIngestResponse(BaseModel):
    reading: TrackerReadingResponse
    message: str


class TrackerAssessmentResponse(BaseModel):
    reading: TrackerReadingResponse
    assessment_id: str
    total_pss: int
    message: str
