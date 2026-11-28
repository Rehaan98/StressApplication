"""
Fitness tracker reading SQLAlchemy model.

Stores one timestamped snapshot pushed from a wearable or entered manually.
Readings are immutable history records; they are never merged in place.
"""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey

from backend.app.core.database import Base


class TrackerReading(Base):
    __tablename__ = "tracker_readings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), index=True, nullable=False)

    source = Column(String(50), nullable=False, default="manual")
    device_name = Column(String(120), nullable=True)
    recorded_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    # Physiological metrics (all optional — a device may report a subset)
    heart_rate = Column(Float, nullable=True)
    hrv_sdnn = Column(Float, nullable=True)
    sleep_hours = Column(Float, nullable=True)
    sleep_efficiency = Column(Float, nullable=True)
    physical_activity_min = Column(Float, nullable=True)

    # Workload / wellbeing metrics
    work_hours = Column(Float, nullable=True)
    screen_time_hours = Column(Float, nullable=True)
    breaks_per_day = Column(Integer, nullable=True)
    sentiment_score = Column(Float, nullable=True)
    anxiety_score = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
