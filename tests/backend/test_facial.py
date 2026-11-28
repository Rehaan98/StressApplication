"""
Backend API Integration Tests — Facial Expression Analysis
"""

import base64
import os
import pytest
import asyncio
import numpy as np
from httpx import AsyncClient
from backend.app.main import app
from ml_engine.facial.fer_detector import FacialStressAnalyzer, HSEMOTION_LABELS

TEST_FACE_PATH = "/tmp/lena.jpg"
TEST_FACE_URL = "https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/lena.jpg"


def _ensure_face_image() -> bool:
    if os.path.exists(TEST_FACE_PATH):
        return True
    try:
        import urllib.request
        urllib.request.urlretrieve(TEST_FACE_URL, TEST_FACE_PATH)
        return os.path.exists(TEST_FACE_PATH)
    except Exception:
        return False


FACE_AVAILABLE = _ensure_face_image()


def _load_face_b64() -> str:
    with open(TEST_FACE_PATH, "rb") as f:
        return base64.b64encode(f.read()).decode()


no_face_image = pytest.mark.skipif(
    not FACE_AVAILABLE,
    reason="No face sample image available (offline environment)."
)


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module")
async def auth_token():
    async with AsyncClient(app=app, base_url="http://test") as client:
        res = await client.post("/api/v1/auth/register", json={
            "email": "facial_test@stressai.com",
            "full_name": "Facial Tester",
            "password": "Facial@2026"
        })
        if res.status_code != 201:
            # already registered from previous run — login instead
            res = await client.post("/api/v1/auth/login", json={
                "email": "facial_test@stressai.com",
                "password": "Facial@2026"
            })
        return res.json().get("access_token", "")


@pytest.mark.asyncio
@no_face_image
async def test_analyze_face_image(auth_token):
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/facial/analyze",
            json={"image": _load_face_b64(), "source": "webcam"},
            headers={"Authorization": f"Bearer {auth_token}"}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["face_detected"] is True
    assert data["dominant_emotion"] in {
        "neutral", "happiness", "surprise", "sadness", "anger", "disgust", "fear", "contempt"
    }
    assert 0 <= data["stress_score"] <= 100
    assert data["stress_level"] in {"Low", "Moderate", "High", "Severe"}
    assert data["confidence_score"] > 0
    assert set(data["emotion_probabilities"]) == set(HSEMOTION_LABELS)
    assert sum(data["emotion_probabilities"].values()) == pytest.approx(1.0, abs=0.01)
    assert data["model"] in {"hsemotion-enet-b0-affectnet", "ferplus-fer2013"}


def test_emotion_mapping_supports_every_hsemotion_class(monkeypatch):
    class FaceCascade:
        @staticmethod
        def detectMultiScale(*_args, **_kwargs):
            return np.asarray([[24, 24, 80, 80]])

    analyzer = FacialStressAnalyzer(download_if_missing=False)
    monkeypatch.setattr(analyzer, "hsemotion_session", object())
    monkeypatch.setattr(analyzer, "face_cascade", FaceCascade())
    frame = np.zeros((128, 128, 3), dtype=np.uint8)

    for index, emotion in enumerate(HSEMOTION_LABELS):
        probabilities = np.zeros(len(HSEMOTION_LABELS), dtype=np.float32)
        probabilities[index] = 1.0
        monkeypatch.setattr(
            analyzer,
            "_hsemotion_emotions",
            lambda _frame, _x, _y, _w, _h, values=probabilities: values,
        )
        result = analyzer.analyze_frame(frame)
        assert result["dominant_emotion"] == emotion


@pytest.mark.asyncio
@no_face_image
async def test_live_preview_analysis_is_not_persisted(auth_token):
    async with AsyncClient(app=app, base_url="http://test") as client:
        before = await client.get(
            "/api/v1/facial/history?limit=200",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        response = await client.post(
            "/api/v1/facial/analyze",
            json={"image": _load_face_b64(), "source": "webcam", "persist": False},
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        after = await client.get(
            "/api/v1/facial/history?limit=200",
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200
    assert response.json()["id"] is None
    assert after.json()["total"] == before.json()["total"]


@pytest.mark.asyncio
async def test_analyze_invalid_image(auth_token):
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/facial/analyze",
            json={"image": "not-base64!!!", "source": "webcam"},
            headers={"Authorization": f"Bearer {auth_token}"}
        )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_analyze_empty_image(auth_token):
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/facial/analyze",
            json={"image": "", "source": "webcam"},
            headers={"Authorization": f"Bearer {auth_token}"}
        )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_facial_history(auth_token):
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get(
            "/api/v1/facial/history",
            headers={"Authorization": f"Bearer {auth_token}"}
        )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert data["total"] >= 1
    assert "current_stress_score" in data
    assert data["daily_trends"]
    assert data["daily_trends"][-1]["reading_count"] >= 1


@pytest.mark.asyncio
@no_face_image
async def test_facial_requires_auth():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/facial/analyze",
            json={"image": _load_face_b64(), "source": "webcam"}
        )
    assert response.status_code == 401
