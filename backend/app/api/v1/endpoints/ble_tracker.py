"""
Live Bluetooth LE fitness-tracker endpoints.

REST endpoints control scanning/connection; the WebSocket streams parsed
heart-rate, HRV, sensor-contact and battery updates to the browser.
"""

import asyncio
import logging
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.v1.endpoints.auth import get_current_user
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.security import decode_token
from backend.app.models.user import User
from backend.app.schemas.ble import (
    BleConnectRequest,
    BleScanRequest,
    BleScanResponse,
    BleStatusResponse,
)
from backend.app.services.audit_service import AuditService
from backend.app.services.ble_tracker import ble_tracker_manager
from backend.app.services.user_service import UserService

logger = logging.getLogger("stress_ai.ble")

router = APIRouter()


@router.get(
    "/status",
    response_model=BleStatusResponse,
    summary="Get the live Bluetooth tracker status",
)
async def get_ble_status(current_user: User = Depends(get_current_user)):
    return ble_tracker_manager.status(current_user.id)


@router.post(
    "/scan",
    response_model=BleScanResponse,
    summary="Scan for nearby Bluetooth LE devices",
)
async def scan_ble_devices(
    body: Optional[BleScanRequest] = None,
    current_user: User = Depends(get_current_user),
):
    timeout = body.timeout_seconds if body else 8.0
    return await ble_tracker_manager.scan(timeout)


@router.post(
    "/connect",
    response_model=BleStatusResponse,
    summary="Connect to a Bluetooth LE heart-rate device",
)
async def connect_ble_device(
    body: BleConnectRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    try:
        result = await ble_tracker_manager.connect(body.address, current_user.id)
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)
        )

    await AuditService.record(
        "BLE_TRACKER_CONNECTED",
        user_id=current_user.id,
        request=request,
        details={
            "address": body.address,
            "device_name": result.get("device_name"),
        },
    )
    return result


@router.post(
    "/disconnect",
    response_model=BleStatusResponse,
    summary="Disconnect the live Bluetooth heart-rate device",
)
async def disconnect_ble_device(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    try:
        result = await ble_tracker_manager.disconnect(current_user.id)
    except PermissionError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error))

    await AuditService.record(
        "BLE_TRACKER_DISCONNECTED",
        user_id=current_user.id,
        request=request,
    )
    return result


@router.websocket("/stream")
async def stream_ble_readings(websocket: WebSocket):
    """Authenticate with `{"type":"auth","token":"<access token>"}`.

    The first server message is the current status (including recent samples);
    subsequent messages are live reading or disconnected events.
    """
    await websocket.accept()

    try:
        auth_message = await asyncio.wait_for(websocket.receive_json(), timeout=10.0)
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError):
        await websocket.close(code=1008)
        return

    token = auth_message.get("token") if isinstance(auth_message, dict) else None
    payload = decode_token(token or "")
    if not payload or payload.get("type") != "access" or not payload.get("sub"):
        await websocket.close(code=1008)
        return

    user_id = str(payload["sub"])
    try:
        async with AsyncSessionLocal() as db:
            user = await UserService.get_user_by_id(db, user_id)
            if not user.is_active:
                await websocket.close(code=1008)
                return
    except HTTPException:
        await websocket.close(code=1008)
        return

    queue = ble_tracker_manager.subscribe()
    try:
        await websocket.send_json(ble_tracker_manager.status(user_id))
        while True:
            event = await queue.get()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    except Exception as error:
        logger.debug("BLE WebSocket closed: %s", error)
    finally:
        ble_tracker_manager.unsubscribe(queue)
