"""
Backend integration tests for the hardening work:

- refresh-token rotation and inactive-account enforcement
- admin user updates, self-lockout guard, and audit-log access
- RAG prediction ownership (IDOR regression)
- tracker ingestion, history and assessment creation
- global (model-level) explainability endpoint
- multimodal detail reconstruction
- canonical PSS-10 scoring
"""

import uuid

import pytest
import asyncio
from httpx import AsyncClient
from sqlalchemy.future import select

from backend.app.main import app
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.user import User


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


def _email(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}@stressai.com"


async def _register(client: AsyncClient, prefix: str, password: str = "TestPass@2026"):
    email = _email(prefix)
    res = await client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": f"{prefix.title()} User",
        "password": password,
    })
    assert res.status_code == 201, res.text
    data = res.json()
    return email, data, {"Authorization": f"Bearer {data['access_token']}"}


async def _promote_to_admin(email: str) -> None:
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).where(User.email == email))
        user = res.scalars().first()
        assert user is not None
        user.role = "admin"
        await db.commit()


async def _create_prediction(client: AsyncClient, headers: dict):
    assessment = await client.post("/api/v1/assessments/", json={
        "pss_q1": 3, "pss_q2": 3, "pss_q3": 3, "pss_q4": 1, "pss_q5": 1,
        "pss_q6": 3, "pss_q7": 1, "pss_q8": 2, "pss_q9": 3, "pss_q10": 3,
        "heart_rate": 82.0, "hrv_sdnn": 44.0, "sleep_hours": 6.0,
        "sleep_efficiency": 78.0, "physical_activity_min": 20.0,
        "work_hours": 10.0, "screen_time_hours": 7.5, "breaks_per_day": 2,
        "sentiment_score": -0.1, "anxiety_score": 6.5,
    }, headers=headers)
    assert assessment.status_code == 201, assessment.text
    assessment_id = assessment.json()["id"]

    prediction = await client.post(
        "/api/v1/predictions/",
        json={"assessment_id": assessment_id},
        headers=headers,
    )
    assert prediction.status_code == 201, prediction.text
    return assessment_id, prediction.json()


@pytest.mark.asyncio
async def test_refresh_token_rotation():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, tokens, _ = await _register(client, "refresh")

        refreshed = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": tokens["refresh_token"],
        })
        assert refreshed.status_code == 200, refreshed.text
        new_tokens = refreshed.json()
        assert new_tokens["access_token"] != tokens["access_token"]
        assert new_tokens["refresh_token"] != tokens["refresh_token"]

        me = await client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {new_tokens['access_token']}",
        })
        assert me.status_code == 200
        assert me.json()["email"] == tokens["user"]["email"]

        # An access token must not be accepted as a refresh token.
        wrong_type = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": tokens["access_token"],
        })
        assert wrong_type.status_code == 401


@pytest.mark.asyncio
async def test_inactive_user_existing_token_and_refresh_are_rejected():
    async with AsyncClient(app=app, base_url="http://test") as client:
        admin_email, _, admin_headers = await _register(client, "admin_inactive")
        await _promote_to_admin(admin_email)

        target_email, target_tokens, target_headers = await _register(client, "inactive_target")
        target_id = target_tokens["user"]["id"]

        deactivated = await client.patch(
            f"/api/v1/admin/users/{target_id}",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert deactivated.status_code == 200, deactivated.text
        assert deactivated.json()["is_active"] is False

        me = await client.get("/api/v1/auth/me", headers=target_headers)
        assert me.status_code == 403

        login = await client.post("/api/v1/auth/login", json={
            "email": target_email, "password": "TestPass@2026",
        })
        assert login.status_code == 403

        refreshed = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": target_tokens["refresh_token"],
        })
        assert refreshed.status_code == 403


@pytest.mark.asyncio
async def test_admin_update_guards_and_audit_log_access():
    async with AsyncClient(app=app, base_url="http://test") as client:
        admin_email, _, admin_headers = await _register(client, "admin_guard")
        await _promote_to_admin(admin_email)
        admin_me = await client.get("/api/v1/auth/me", headers=admin_headers)
        admin_id = admin_me.json()["id"]

        # Self-lockout is rejected.
        self_off = await client.patch(
            f"/api/v1/admin/users/{admin_id}",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert self_off.status_code == 400

        self_demote = await client.patch(
            f"/api/v1/admin/users/{admin_id}",
            json={"role": "user"},
            headers=admin_headers,
        )
        assert self_demote.status_code == 400

        # Non-admin users cannot update accounts or read audit logs.
        _, _, user_headers = await _register(client, "not_admin")
        _, other_tokens, _ = await _register(client, "audit_target")

        forbidden_update = await client.patch(
            f"/api/v1/admin/users/{other_tokens['user']['id']}",
            json={"role": "clinician"},
            headers=user_headers,
        )
        assert forbidden_update.status_code == 403

        forbidden_logs = await client.get("/api/v1/admin/audit-logs", headers=user_headers)
        assert forbidden_logs.status_code == 403

        # Admin can promote, rename, verify, and the action is recorded.
        promoted = await client.patch(
            f"/api/v1/admin/users/{other_tokens['user']['id']}",
            json={
                "role": "clinician",
                "full_name": "Audit Target Renamed",
                "is_verified": True,
            },
            headers=admin_headers,
        )
        assert promoted.status_code == 200
        assert promoted.json()["role"] == "clinician"
        assert promoted.json()["full_name"] == "Audit Target Renamed"
        assert promoted.json()["is_verified"] is True

        logs = await client.get("/api/v1/admin/audit-logs?limit=200", headers=admin_headers)
        assert logs.status_code == 200
        actions = [entry["action"] for entry in logs.json()]
        assert "ADMIN_USER_UPDATED" in actions
        assert "USER_REGISTERED" in actions


@pytest.mark.asyncio
async def test_failed_login_is_audited():
    async with AsyncClient(app=app, base_url="http://test") as client:
        admin_email, _, admin_headers = await _register(client, "admin_audit")
        await _promote_to_admin(admin_email)

        bad = await client.post("/api/v1/auth/login", json={
            "email": _email("missing_login"),
            "password": "DefinitelyWrong@2026",
        })
        assert bad.status_code == 401

        logs = await client.get(
            "/api/v1/admin/audit-logs?limit=200&action=LOGIN_FAILED",
            headers=admin_headers,
        )
        assert logs.status_code == 200
        assert any(entry["action"] == "LOGIN_FAILED" for entry in logs.json())


@pytest.mark.asyncio
async def test_rag_prediction_ownership_blocks_idor():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, _, owner_headers = await _register(client, "rag_owner")
        _, _, other_headers = await _register(client, "rag_other")

        _, prediction = await _create_prediction(client, owner_headers)

        owned = await client.post("/api/v1/rag/", json={
            "prediction_id": prediction["id"],
            "query_text": "help me relax",
            "top_k": 2,
        }, headers=owner_headers)
        assert owned.status_code == 200, owned.text

        foreign = await client.post("/api/v1/rag/", json={
            "prediction_id": prediction["id"],
            "query_text": "help me relax",
            "top_k": 2,
        }, headers=other_headers)
        assert foreign.status_code == 404


@pytest.mark.asyncio
async def test_tracker_ingestion_history_latest_and_assessment():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, tokens, headers = await _register(client, "tracker")
        user_id = tokens["user"]["id"]

        created = await client.post("/api/v1/tracker/ingest", json={
            "source": "apple_health",
            "device_name": "Apple Watch",
            "heart_rate": 88,
            "hrv_sdnn": 35,
            "sleep_hours": 5.5,
            "sleep_efficiency": 71,
            "physical_activity_min": 18,
            "work_hours": 10,
            "screen_time_hours": 9,
            "breaks_per_day": 2,
            "sentiment_score": -0.3,
            "anxiety_score": 7,
        }, headers=headers)
        assert created.status_code == 201, created.text
        reading = created.json()["reading"]
        assert reading["user_id"] == user_id
        assert reading["heart_rate"] == 88

        history = await client.get("/api/v1/tracker/history", headers=headers)
        assert history.status_code == 200
        assert any(item["id"] == reading["id"] for item in history.json())

        latest = await client.get("/api/v1/tracker/latest", headers=headers)
        assert latest.status_code == 200
        assert latest.json()["id"] == reading["id"]

        empty = await client.post("/api/v1/tracker/ingest", json={"source": "manual"}, headers=headers)
        assert empty.status_code == 422

        combined = await client.post("/api/v1/tracker/ingest-with-assessment", json={
            "source": "fitbit",
            "heart_rate": 91,
            "hrv_sdnn": 30,
            "sleep_hours": 5,
            "anxiety_score": 8,
        }, headers=headers)
        assert combined.status_code == 201, combined.text
        payload = combined.json()
        # Unanswered PSS items use the neutral value 2: 6*2 + 4*(4-2) = 20.
        assert payload["total_pss"] == 20

        assessment = await client.get(
            f"/api/v1/assessments/{payload['assessment_id']}", headers=headers
        )
        assert assessment.status_code == 200
        assert assessment.json()["heart_rate"] == 91

        # Values that are valid for wearables but outside the narrower
        # assessment schema must not turn the combined endpoint into a 500.
        # The reading keeps the real values; incompatible fields fall back to
        # neutral assessment defaults.
        wide = await client.post("/api/v1/tracker/ingest-with-assessment", json={
            "source": "garmin",
            "heart_rate": 200,
            "hrv_sdnn": 240,
            "physical_activity_min": 500,
            "work_hours": 22,
            "breaks_per_day": 40,
        }, headers=headers)
        assert wide.status_code == 201, wide.text
        wide_payload = wide.json()
        assert wide_payload["reading"]["heart_rate"] == 200
        assert wide_payload["reading"]["hrv_sdnn"] == 240
        assert wide_payload["reading"]["physical_activity_min"] == 500
        assert wide_payload["reading"]["work_hours"] == 22
        assert wide_payload["reading"]["breaks_per_day"] == 40
        assert "outside the assessment's supported range" in wide_payload["message"]

        wide_assessment = await client.get(
            f"/api/v1/assessments/{wide_payload['assessment_id']}", headers=headers
        )
        assert wide_assessment.status_code == 200
        wide_data = wide_assessment.json()
        assert wide_data["heart_rate"] == 72.0
        assert wide_data["hrv_sdnn"] == 55.0
        assert wide_data["physical_activity_min"] == 30.0
        assert wide_data["work_hours"] == 8.0
        assert wide_data["breaks_per_day"] == 4

        # Tracker values of zero must win over non-zero questionnaire values
        # instead of being treated as "missing" by an `or` fallback.
        zero_merge = await client.post("/api/v1/assessments/", json={
            "breaks_per_day": 6,
            "tracker_breaks_per_day": 0,
            "physical_activity_min": 45,
            "tracker_physical_activity_min": 0,
            "sentiment_score": 0.4,
            "tracker_sentiment_score": 0.0,
        }, headers=headers)
        assert zero_merge.status_code == 201, zero_merge.text
        zero_detail = await client.get(
            f"/api/v1/assessments/{zero_merge.json()['id']}", headers=headers
        )
        assert zero_detail.status_code == 200
        assert zero_detail.json()["breaks_per_day"] == 0
        assert zero_detail.json()["physical_activity_min"] == 0
        assert zero_detail.json()["sentiment_score"] == 0.0

        # Another user cannot see the first user's tracker history.
        _, _, other_headers = await _register(client, "tracker_other")
        other_history = await client.get("/api/v1/tracker/history", headers=other_headers)
        assert other_history.status_code == 200
        assert other_history.json() == []


@pytest.mark.asyncio
async def test_global_explainability_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, _, headers = await _register(client, "global_xai")

        res = await client.get("/api/v1/explainability/global", headers=headers)
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["method"] in ("mean_absolute_shap", "heuristic_weights")
        assert data["features"], "expected at least one globally important feature"
        assert data["features"][0]["importance"] >= data["features"][-1]["importance"]
        total_pct = sum(item["importance_pct"] for item in data["features"])
        assert 99.0 <= total_pct <= 101.0

        unauth = await client.get("/api/v1/explainability/global")
        assert unauth.status_code == 401


@pytest.mark.asyncio
async def test_multimodal_detail_reconstructs_assessment_and_notes():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, _, headers = await _register(client, "mm_detail")

        assessment = await client.post("/api/v1/assessments/", json={
            "pss_q1": 3, "pss_q2": 3, "pss_q3": 3, "pss_q4": 1, "pss_q5": 1,
            "pss_q6": 3, "pss_q7": 1, "pss_q8": 2, "pss_q9": 3, "pss_q10": 3,
        }, headers=headers)
        assert assessment.status_code == 201
        assessment_id = assessment.json()["id"]

        created = await client.post("/api/v1/multimodal/assess", json={
            "assessment_id": assessment_id,
        }, headers=headers)
        assert created.status_code == 200, created.text
        record_id = created.json()["id"]
        assert created.json()["assessment_id"] == assessment_id

        detail = await client.get(f"/api/v1/multimodal/{record_id}", headers=headers)
        assert detail.status_code == 200, detail.text
        data = detail.json()
        assert data["assessment_id"] == assessment_id
        assert data["overall_note"]
        assert isinstance(data["recommendations"], list)

        _, _, other_headers = await _register(client, "mm_detail_other")
        foreign = await client.get(f"/api/v1/multimodal/{record_id}", headers=other_headers)
        assert foreign.status_code == 404


@pytest.mark.asyncio
async def test_pss10_reverse_scoring_and_item_order():
    async with AsyncClient(app=app, base_url="http://test") as client:
        _, _, headers = await _register(client, "pss_scoring")

        # All normal items maxed, all reverse items at zero → maximum 40.
        maxed = await client.post("/api/v1/assessments/", json={
            "pss_q1": 4, "pss_q2": 4, "pss_q3": 4, "pss_q4": 0, "pss_q5": 0,
            "pss_q6": 4, "pss_q7": 0, "pss_q8": 0, "pss_q9": 4, "pss_q10": 4,
        }, headers=headers)
        assert maxed.status_code == 201, maxed.text
        assert maxed.json()["total_pss"] == 40

        # All reverse items maxed, all normal items at zero → minimum 0.
        minimum = await client.post("/api/v1/assessments/", json={
            "pss_q1": 0, "pss_q2": 0, "pss_q3": 0, "pss_q4": 4, "pss_q5": 4,
            "pss_q6": 0, "pss_q7": 4, "pss_q8": 4, "pss_q9": 0, "pss_q10": 0,
        }, headers=headers)
        assert minimum.status_code == 201, minimum.text
        assert minimum.json()["total_pss"] == 0
