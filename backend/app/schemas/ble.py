"""
Schemas for the server-side Bluetooth LE tracker bridge.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class BleScanRequest(BaseModel):
    timeout_seconds: float = Field(default=8.0, ge=3.0, le=20.0)


class BleDeviceResponse(BaseModel):
    address: str
    name: str
    rssi: Optional[int] = None
    has_heart_rate: bool = False


class BleScanResponse(BaseModel):
    devices: List[BleDeviceResponse] = Field(default_factory=list)
    hint: Optional[str] = None


class BleConnectRequest(BaseModel):
    address: str = Field(..., min_length=1, max_length=200)


class BleSample(BaseModel):
    t: int
    bpm: int


class BleStatusResponse(BaseModel):
    available: bool
    connected: bool
    device_name: Optional[str] = None
    address: Optional[str] = None
    connected_at: Optional[datetime] = None
    heart_rate: Optional[float] = None
    hrv_sdnn: Optional[float] = None
    rmssd: Optional[float] = None
    sensor_contact: Optional[bool] = None
    battery: Optional[int] = None
    samples: List[BleSample] = Field(default_factory=list)
    last_updated: Optional[datetime] = None
    error: Optional[str] = None
    hint: Optional[str] = None
    can_control: bool = True
