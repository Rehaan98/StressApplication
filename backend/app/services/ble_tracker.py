"""
Server-side Bluetooth LE fitness-tracker bridge.

The browser cannot access Bluetooth on Safari/Firefox, so the backend connects
to a BLE heart-rate device through the host's Bluetooth stack and streams
readings to the web app over a WebSocket.

Only the standard Heart Rate Service is used:

* Heart Rate Service                 0x180D
* Heart Rate Measurement             0x2A37 (notify)
* Battery Service                    0x180F
* Battery Level                      0x2A19 (read/notify)

Readings are not persisted here. The frontend decides when to save a snapshot
through the existing /tracker/ingest endpoints.
"""

from __future__ import annotations

import asyncio
import logging
import platform
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

try:
    from bleak import BleakClient, BleakScanner
    from bleak.exc import BleakError

    BLEAK_AVAILABLE = True
except Exception:  # pragma: no cover - exercised only when bleak is missing
    BleakClient = None  # type: ignore[assignment]
    BleakScanner = None  # type: ignore[assignment]
    BleakError = Exception  # type: ignore[assignment,misc]
    BLEAK_AVAILABLE = False

logger = logging.getLogger("stress_ai.ble")

HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"
BATTERY_SERVICE_UUID = "0000180f-0000-1000-8000-00805f9b34fb"
BATTERY_LEVEL_UUID = "00002a19-0000-1000-8000-00805f9b34fb"

MAX_SAMPLES = 300  # ~5 minutes at one notification per second
RR_WINDOW_SECONDS = 5 * 60
HRV_WINDOW_BEATS = 60


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _epoch_ms() -> int:
    return int(time.time() * 1000)


def parse_heart_rate_measurement(data: bytes) -> Optional[Dict[str, Any]]:
    """Parse a GATT Heart Rate Measurement packet.

    Layout (Bluetooth GATT specification):
      flags (uint8), heart rate (uint8 or uint16), optional energy expended
      (uint16), optional RR intervals (uint16, units of 1/1024 s).
    """
    if not data or len(data) < 2:
        return None

    flags = data[0]
    offset = 1
    is_16_bit = bool(flags & 0x01)

    if is_16_bit:
        if offset + 2 > len(data):
            return None
        bpm = int.from_bytes(data[offset : offset + 2], "little")
        offset += 2
    else:
        bpm = data[offset]
        offset += 1

    contact_supported = bool(flags & 0x04)
    sensor_contact = bool(flags & 0x02) if contact_supported else None

    energy_expended: Optional[int] = None
    if flags & 0x08:
        if offset + 2 <= len(data):
            energy_expended = int.from_bytes(data[offset : offset + 2], "little")
        offset += 2

    rr_intervals: List[float] = []
    if flags & 0x10:
        while offset + 1 < len(data):
            raw = int.from_bytes(data[offset : offset + 2], "little")
            offset += 2
            rr_ms = (raw / 1024.0) * 1000.0
            # Reject implausible beats (30-200 BPM) caused by motion artefacts.
            if 300.0 <= rr_ms <= 2000.0:
                rr_intervals.append(rr_ms)

    if bpm < 20 or bpm > 250:
        return None

    return {
        "bpm": bpm,
        "sensor_contact": sensor_contact,
        "rr_intervals": rr_intervals,
        "energy_expended": energy_expended,
    }


def compute_hrv(rr_intervals: List[float]) -> Tuple[Optional[float], Optional[float]]:
    """Return short-term SDNN and RMSSD (ms) over the latest beats."""
    recent = rr_intervals[-HRV_WINDOW_BEATS:]
    if len(recent) < 2:
        return None, None

    mean = sum(recent) / len(recent)
    sdnn = (sum((rr - mean) ** 2 for rr in recent) / len(recent)) ** 0.5

    diff_squares = sum(
        (recent[index] - recent[index - 1]) ** 2
        for index in range(1, len(recent))
    )
    rmssd = (diff_squares / (len(recent) - 1)) ** 0.5
    return sdnn, rmssd


def _friendly_error(error: Exception) -> str:
    message = str(error)
    lowered = message.lower()
    if "not authorized" in lowered or "privacy" in lowered:
        return (
            "macOS blocked Bluetooth access. Grant Bluetooth permission to the "
            "app running the backend (Terminal/iTerm/OpenCode) in System Settings "
            "→ Privacy & Security → Bluetooth, then restart the backend."
        )
    if "turned off" in lowered:
        return (
            "Bluetooth is off or still starting. Turn Bluetooth on, grant the "
            "backend terminal Bluetooth permission, and try again."
        )
    if "not found" in lowered or "not discovered" in lowered:
        return (
            "That device is no longer visible. Scan again, wake the device, and "
            "keep it close to the computer."
        )
    return message or "Bluetooth operation failed."


class BleTrackerManager:
    """Single active BLE heart-rate connection shared by WebSocket clients."""

    def __init__(self) -> None:
        self._client: Optional[Any] = None
        self._owner_id: Optional[str] = None
        self._address: Optional[str] = None
        self._device_name: Optional[str] = None
        self._connected_at: Optional[str] = None
        self._last_updated: Optional[str] = None
        self._heart_rate: Optional[float] = None
        self._hrv_sdnn: Optional[float] = None
        self._rmssd: Optional[float] = None
        self._sensor_contact: Optional[bool] = None
        self._battery: Optional[int] = None
        self._error: Optional[str] = None
        self._hint: Optional[str] = None
        self._samples: Deque[Dict[str, Any]] = deque(maxlen=MAX_SAMPLES)
        self._rr_buffer: Deque[Tuple[int, float]] = deque()
        self._subscribers: Set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()
        self._scan_cache: Dict[str, Dict[str, Any]] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._scan_retry_used = False

    # ── status / subscriptions ────────────────────────────────────────────────

    @property
    def available(self) -> bool:
        return BLEAK_AVAILABLE and platform.system() in {"Darwin", "Linux", "Windows"}

    def _status_payload(self) -> Dict[str, Any]:
        return {
            "type": "status",
            "available": self.available,
            "connected": self._client is not None,
            "device_name": self._device_name,
            "address": self._address,
            "connected_at": self._connected_at,
            "heart_rate": self._heart_rate,
            "hrv_sdnn": self._hrv_sdnn,
            "rmssd": self._rmssd,
            "sensor_contact": self._sensor_contact,
            "battery": self._battery,
            "samples": list(self._samples),
            "last_updated": self._last_updated,
            "error": self._error,
            "hint": self._hint,
        }

    def status(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        payload = self._status_payload()
        payload["can_control"] = (
            self._owner_id is None or user_id is None or self._owner_id == user_id
        )
        return payload

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._subscribers.discard(queue)

    def _broadcast(self, event: Dict[str, Any]) -> None:
        for queue in list(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass

    # ── scanning ──────────────────────────────────────────────────────────────

    async def scan(self, timeout: float = 8.0) -> Dict[str, Any]:
        if not self.available:
            return {
                "devices": [],
                "hint": "Bluetooth LE is not available in this environment.",
            }

        timeout = max(3.0, min(float(timeout), 20.0))

        async with self._lock:
            try:
                try:
                    found = await BleakScanner.discover(
                        timeout=timeout, return_adv=True
                    )
                except BleakError as error:
                    # CoreBluetooth sometimes reports "turned off" on the first
                    # scan after process start while the manager is powering up.
                    if "turned off" in str(error).lower() and not self._scan_retry_used:
                        self._scan_retry_used = True
                        await asyncio.sleep(1.5)
                        found = await BleakScanner.discover(
                            timeout=timeout, return_adv=True
                        )
                    else:
                        raise
            except Exception as error:
                self._error = _friendly_error(error)
                self._hint = self._error
                logger.warning("BLE scan failed: %s", error)
                return {"devices": [], "hint": self._error}

            devices: List[Dict[str, Any]] = []
            for address, (device, advertisement) in found.items():
                name = (device.name or advertisement.local_name or "").strip()
                service_uuids = {
                    str(uuid).lower() for uuid in (advertisement.service_uuids or [])
                }
                has_heart_rate = HEART_RATE_SERVICE_UUID in service_uuids
                if not name and not has_heart_rate:
                    continue

                entry = {
                    "address": address,
                    "name": name or "Unnamed heart-rate device",
                    "rssi": getattr(advertisement, "rssi", None),
                    "has_heart_rate": has_heart_rate,
                }
                self._scan_cache[address] = entry
                devices.append(entry)

            self._error = None
            self._scan_retry_used = False

            devices.sort(
                key=lambda item: (
                    not item["has_heart_rate"],
                    -(item["rssi"] or -999),
                    item["name"].lower(),
                )
            )

            hint = None
            if not devices:
                hint = (
                    "No named Bluetooth devices found. Wake the tracker, enable "
                    "heart-rate broadcast/pairing mode, and keep it near the computer."
                )
            elif not any(item["has_heart_rate"] for item in devices):
                hint = (
                    "No device advertised the standard heart-rate service. If your "
                    "watch has a broadcast-heart-rate mode, enable it, then scan again. "
                    "You can still try connecting to a listed device."
                )

            self._hint = hint
            return {"devices": devices[:40], "hint": hint}

    # ── connection lifecycle ──────────────────────────────────────────────────

    async def connect(self, address: str, user_id: str) -> Dict[str, Any]:
        if not self.available:
            raise RuntimeError("Bluetooth LE is not available in this environment.")

        async with self._lock:
            if self._client is not None:
                if self._owner_id and self._owner_id != user_id:
                    raise PermissionError(
                        "Another user is already connected to a Bluetooth device."
                    )
                await self._disconnect_locked()

            cached = self._scan_cache.get(address) or {}
            self._device_name = cached.get("name") or address
            self._address = address
            self._owner_id = user_id
            self._error = None
            self._hint = None
            self._loop = asyncio.get_running_loop()

            client = BleakClient(
                address,
                disconnected_callback=self._on_disconnected,
                timeout=20.0,
            )

            try:
                await client.connect()

                services = client.services
                characteristic = services.get_characteristic(
                    HEART_RATE_MEASUREMENT_UUID
                )
                if characteristic is None:
                    raise BleakError(
                        "This device does not expose the standard heart-rate "
                        "service. Enable heart-rate broadcast mode or use a "
                        "chest strap."
                    )

                await client.start_notify(
                    characteristic, self._on_heart_rate_notification
                )

                self._client = client
                self._connected_at = _now_iso()
                self._last_updated = None
                self._heart_rate = None
                self._hrv_sdnn = None
                self._rmssd = None
                self._sensor_contact = None
                self._battery = None
                self._samples.clear()
                self._rr_buffer.clear()

                await self._read_battery(client)
                self._broadcast(self._status_payload())
                logger.info(
                    "BLE tracker connected: %s (%s) for user %s",
                    self._device_name,
                    address,
                    user_id,
                )
                return self._status_payload()

            except Exception as error:
                self._client = None
                self._owner_id = None
                self._connected_at = None
                self._error = _friendly_error(error)
                try:
                    await client.disconnect()
                except Exception:
                    pass
                logger.warning("BLE connect failed for %s: %s", address, error)
                raise RuntimeError(self._error) from error

    async def disconnect(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        async with self._lock:
            if self._client is None:
                return self._status_payload()
            if user_id and self._owner_id and self._owner_id != user_id:
                raise PermissionError(
                    "Only the user who connected the device can disconnect it."
                )
            await self._disconnect_locked()
            return self._status_payload()

    async def _disconnect_locked(self) -> None:
        client = self._client
        self._client = None
        self._owner_id = None
        self._address = None
        self._device_name = None
        self._connected_at = None
        self._last_updated = None
        self._heart_rate = None
        self._hrv_sdnn = None
        self._rmssd = None
        self._sensor_contact = None
        self._battery = None
        self._samples.clear()
        self._rr_buffer.clear()

        if client is not None:
            try:
                await client.disconnect()
            except Exception as error:
                logger.debug("BLE disconnect ignored: %s", error)

        self._broadcast({"type": "disconnected"})

    async def _read_battery(self, client: Any) -> None:
        try:
            value = await client.read_gatt_char(BATTERY_LEVEL_UUID)
            if value:
                self._battery = int(value[0])
        except Exception:
            # Battery service is optional on many heart-rate devices.
            return

        try:
            await client.start_notify(
                BATTERY_LEVEL_UUID, self._on_battery_notification
            )
        except Exception:
            pass

    # ── bleak callbacks ───────────────────────────────────────────────────────

    def _on_disconnected(self, _client: Any) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self._handle_unexpected_disconnect)

    def _handle_unexpected_disconnect(self) -> None:
        if self._client is None:
            return
        self._client = None
        self._owner_id = None
        self._address = None
        self._device_name = None
        self._connected_at = None
        self._heart_rate = None
        self._hrv_sdnn = None
        self._rmssd = None
        self._sensor_contact = None
        self._battery = None
        self._samples.clear()
        self._rr_buffer.clear()
        self._error = "The Bluetooth device disconnected."
        self._broadcast({"type": "disconnected", "reason": self._error})
        logger.info("BLE tracker disconnected unexpectedly")

    def _on_heart_rate_notification(self, _sender: Any, data: bytearray) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self._process_heart_rate, bytes(data))

    def _on_battery_notification(self, _sender: Any, data: bytearray) -> None:
        if data:
            self._battery = int(data[0])

    def _process_heart_rate(self, data: bytes) -> None:
        parsed = parse_heart_rate_measurement(data)
        if parsed is None:
            return

        now_ms = _epoch_ms()
        now_iso = _now_iso()

        if parsed["rr_intervals"]:
            for rr in parsed["rr_intervals"]:
                self._rr_buffer.append((now_ms, rr))
            cutoff = now_ms - RR_WINDOW_SECONDS * 1000
            while self._rr_buffer and self._rr_buffer[0][0] < cutoff:
                self._rr_buffer.popleft()

        sdnn, rmssd = compute_hrv([rr for _, rr in self._rr_buffer])

        self._heart_rate = float(parsed["bpm"])
        self._hrv_sdnn = round(sdnn, 1) if sdnn is not None else None
        self._rmssd = round(rmssd, 1) if rmssd is not None else None
        self._sensor_contact = parsed["sensor_contact"]
        self._last_updated = now_iso
        self._error = None

        sample = {"t": now_ms, "bpm": parsed["bpm"]}
        self._samples.append(sample)

        self._broadcast(
            {
                "type": "reading",
                "heart_rate": self._heart_rate,
                "hrv_sdnn": self._hrv_sdnn,
                "rmssd": self._rmssd,
                "sensor_contact": self._sensor_contact,
                "battery": self._battery,
                "recorded_at": now_iso,
                "sample": sample,
            }
        )

    async def shutdown(self) -> None:
        async with self._lock:
            await self._disconnect_locked()


ble_tracker_manager = BleTrackerManager()
