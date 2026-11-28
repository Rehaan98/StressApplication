# Psychological Stress AI: Application Architecture, Scoring, and Research Evidence Dossier

**Document status:** code-verified working draft  
**Prepared:** 2026-10-27  
**Repository:** `/Users/shaik/Documents/Psychological stress AI`  
**Commit inspected:** `43244f3 feat: add multimodal voice/face checks, companion bot, and synced trends`  
**Working tree at inspection:** clean  
**Scope:** repository inspection, runtime verification, test execution, and calculations on the existing synthetic artifacts. No application code was modified for this document.

> **Clinical and privacy boundary.** This is an engineering and research-evidence review, not a clinical validation, medical-device submission, legal opinion, or compliance certification. The stress classifier is trained only on synthetic data generated from PSS and physiological feature distributions. It has no external clinical validation. Do not describe its outputs as diagnosis, prognosis, or medical advice.

---

## 0. How to Read This Document

### 0.1 Evidence labels

| Label | Meaning |
|---|---|
| **Code-verified** | Directly observed in the current repository or reproduced from an existing artifact. |
| **Measured** | Produced by running the repository test/build commands or by reading persisted local database counts. |
| **Calculated audit** | Derived during this review from existing artifacts (for example, bootstrap confidence intervals); not an application feature. |
| **Documented only** | Claimed in repository prose but not implemented or not verifiable in code. |
| **Not validated** | Implemented heuristic or model whose clinical/real-world validity has not been established. |

### 0.2 Source-of-truth order used

1. Executable code and persisted artifacts (`.joblib`, `.json`, `.db`, CSV).
2. Tests and command output.
3. Design documentation (`SRS_DOCUMENT.md`, `ARCHITECTURE.md`, `SYSTEM_ARCHITECTURE_GUIDE.md`, `README.md`).
4. External literature and instrumentation guidance.

When documentation conflicts with code, this document records the documented claim, the code-verified behavior, and the implication.

---

## 1. Executive Summary

The repository is a full-stack psychological stress assessment application with:

- A FastAPI backend and async SQLAlchemy data layer.
- A Next.js/React frontend with 13 pages and 11 shared components.
- A 25-feature XGBoost classifier trained on 3,000 synthetic records.
- PSS-10 questionnaire scoring, physiological and workload inputs, SHAP/LIME explanations, and retrieval of coping protocols from a 12-item curated knowledge base.
- Standalone facial-expression, voice-stress, conversational-bot, and multimodal-session features.
- JWT authentication, bcrypt password hashing, and admin-only user endpoints.

The code-verified model result is:

| Metric | Value |
|---|---:|
| Held-out accuracy | **86.33%** |
| Macro precision | **86.02%** |
| Macro recall | **83.17%** |
| Macro F1 | **84.45%** |
| ROC-AUC (OVR macro) | **97.43%** |

That result is from a single synthetic 80/20 split. It does **not** establish real-world stress-detection accuracy. The SRS target of macro F1 `>= 85%` is not met. The SRS states no accuracy, precision, recall, or ROC-AUC acceptance threshold; ROC-AUC `0.9743` is high on the synthetic holdout but is not a passed contractual target.

The most important correctness and safety findings are:

1. **PSS-10 content/scoring mismatch.** The assessment UI displays a different item order from the canonical PSS-10 while the backend applies canonical reverse scoring. Two displayed items are scored in the wrong direction, one displayed item is non-standard, and the official item 6 is absent. The worst-case total-score error is about **±12 points**, which can cross a PSS severity-band boundary.
2. **No real-data validation.** Training labels are generated from the same feature family used for prediction. Synthetic class boundaries are percentiles of the generated composite, not clinical cutoffs. The preprocessing artifact is fitted before the train/test split, creating leakage.
3. **Facial and voice stress mappings are heuristic.** FER+ predicts eight emotions, not stress; the app maps emotion probabilities to hand-set stress priors. Voice stress uses hand weights and thresholds. Neither is a trained, calibrated stress detector.
4. **Multimodal fusion is explicitly provisional.** It is deterministic and confidence-aware but uses uncalibrated heuristic confidences and inconsistent severity-band definitions across components.
5. **Authorization gaps.** `POST /rag` accepts any prediction ID, allowing cross-user retrieval of stress level and tailored interventions. Voice and conversation sessions are not bound to the authenticated user.
6. **Audit claims are false.** `audit_logs` exists as a model but no production endpoint writes to it; local audit count is 0. README/SRS/architecture claims of complete audit logging are unimplemented.
7. **Tracker claims are false.** Tracker endpoints are placeholders. `tracker_*` fields are accepted and merged into physiological values, but they are not stored as tracker telemetry.
8. **Privacy claims need qualification.** Facial images are not stored, but numeric facial results are stored; multimodal sessions persist voice transcripts; RAG logs persist query text; optional conversation LLM calls send content externally. `anonymized` is not an accurate description of transmitted frames.
9. **Operational claims need qualification.** Conversation/voice/multimodal state is process-local memory. Docker runs one worker, but `start.sh backend-prod` defaults to four workers. Only facial inference is offloaded from the async event loop; ML, SHAP/LIME, and voice feature extraction are blocking calls.
10. **Documentation is substantially stale.** The landing page and architecture guide claim 97% accuracy; the guide claims 37 tests and six tables; the SRS/README/architecture docs claim clinician capabilities and complete audit trails; the SRS claims HIPAA/HTTPS compliance; README/SRS claim a 2.5-second facial interval. Current code has 86.33% synthetic accuracy, 123 tests, eight ORM tables, no clinician routes, no compliance certification, no audit writes, and a 1.5-second facial interval.

---

## 2. System Overview

### 2.1 Technology stack

| Layer | Technology | Verified notes |
|---|---|---|
| Frontend | Next.js `14.1.0`, React `18`, TypeScript, Tailwind CSS, Recharts, Framer Motion, Lucide | `frontend/package.json`; production build succeeds with two hook warnings. |
| Backend | FastAPI, Uvicorn, Pydantic v2, async SQLAlchemy | API prefix `/api/v1`; OpenAPI/docs enabled. |
| Authentication | JWT HS256, bcrypt, HTTP Bearer | 7-day access token, 30-day refresh token issued but no refresh endpoint. |
| Database | SQLite (development), PostgreSQL 15 (Docker) | `DATABASE_URL` defaults to `sqlite+aiosqlite:///./stress_ai.db`; asyncpg in Docker. |
| ML | XGBoost `2.1.4`, scikit-learn `1.6.1`, joblib `1.5.3`, SHAP, LIME | Artifact is `XGBClassifier`; feature space is 25 dimensions. |
| Facial | OpenCV Haar cascade + FER+ ONNX (`emotion-ferplus-8`) | `onnxruntime 1.19.2`; 8 emotion classes; 64×64 raw-intensity input. |
| Audio | librosa/numpy feature extraction; optional faster-whisper/OpenAI STT | Standalone voice analysis is rule-based, not a trained classifier. |
| Retrieval | TF-IDF + cosine similarity | 12 interventions, 47 protocol steps; no embeddings or generative model. |
| Deployment | Docker Compose, Nginx frontend image | Hard-coded default database/JWT secrets in compose. |

### 2.2 Local verification environment

- macOS (`darwin`), Python `3.9.6` virtual environment (`venv`).
- Dockerfile targets Python `3.11`.
- Next.js `14.1.0`.
- Local `onnxruntime 1.19.2` initially failed to import due to a missing `onnxruntime_pybind11_state` binary; a cached universal2 wheel was reinstalled for verification. This was an environment repair, not a repository change.
- `venv/bin/pytest -q`: **123 passed, 4 warnings** in 21.23 s.
- `npx tsc --noEmit`: clean.
- `npm run build`: successful; two ESLint `react-hooks/exhaustive-deps` warnings.

### 2.3 Logical module map

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Next.js frontend                                                     │
│ landing / auth / dashboard / assessment / facial / predictions       │
│ explainability / RAG / analytics / conversation / admin / settings  │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ HTTPS/JSON; Bearer token in localStorage
┌───────────────────────────────▼──────────────────────────────────────┐
│ FastAPI /api/v1                                                       │
│ auth · users · assessments · predictions · explainability · RAG       │
│ analytics · admin · reports · facial · tracker · voice · conversation│
│ transcription · multimodal · multimodal sessions                     │
└───────┬───────────────────┬────────────────────┬─────────────────────┘
        │                   │                    │
┌───────▼────────┐  ┌───────▼─────────┐  ┌───────▼────────────────────┐
│ StressService  │  │ MLService       │  │ Retrieval / conversation   │
│ PSS scoring    │  │ XGBoost + SHAP  │  │ TF-IDF, optional LLM, STT  │
│ neutral defaults│ │ LIME            │  │ safety / voice language    │
└───────┬────────┘  └───────┬─────────┘  └───────┬────────────────────┘
        │                   │                    │
┌───────▼───────────────────▼────────────────────▼────────────────────┐
│ SQLAlchemy ORM / SQLite or PostgreSQL                               │
│ users · stress_assessments · predictions · explainability_logs      │
│ rag_coping_logs · audit_logs · facial_analyses · multimodal          │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.4 Request lifecycle

1. The frontend authenticates with `/api/v1/auth/login` and stores the access token in `localStorage`.
2. `frontend/src/lib/api.ts` attaches `Authorization: Bearer <token>` and applies a 30-second request timeout.
3. FastAPI resolves the current user through `HTTPBearer`, decodes the JWT, checks that the token type is `access`, and loads the user by ID.
4. Endpoint-specific ownership checks are applied inconsistently. Assessment, prediction, explainability, facial-history, and multimodal records are owner-scoped. RAG prediction lookup, voice sessions, and conversation sessions are not fully owner-scoped.
5. Services read/write the database and return Pydantic response models.
6. On startup, `Base.metadata.create_all` creates missing ORM tables; there are no migrations.

### 2.5 Deployment topology

- `docker-compose.yml` defines PostgreSQL 15, a backend image, a frontend image, and an Nginx frontend.
- The backend image command runs Uvicorn with `--workers 1`.
- `start.sh backend-prod` defaults to `STRESSAI_WORKERS=4`.
- The application's conversation, voice, and multimodal session stores are in-process Python dictionaries. Multi-worker or multi-replica deployment without a shared session store will split or lose session state.
- No CI workflow, migration framework, or frontend test suite was found.
- The repository contains no `LICENSE` file even though README and its badge say MIT.

---

## 3. Data Model and Data Governance

### 3.1 ORM tables

The ORM defines eight tables. `database/init.sql` defines only six; the two newer facial/multimodal tables are created at application startup by `Base.metadata.create_all`.

| Table | Purpose | Important fields | Verification notes |
|---|---|---|---|
| `users` | Accounts and roles | `email`, `full_name`, `hashed_password`, `role`, `is_active`, `is_verified` | Roles: `admin`, `clinician`, `user`; registration auto-sets `is_verified=True`. |
| `stress_assessments` | Questionnaire and physiological inputs | `pss_q1..q10`, `total_pss`, HR, HRV, sleep, activity, workload, sentiment, anxiety, notes | Neutral defaults are filled before persistence; API validation ranges are wider than training ranges. |
| `predictions` | Model output | `predicted_class_id`, `stress_level`, `confidence_score`, `class_probabilities`, `model_version` | Synthetic-model predictions; no calibration metadata stored. |
| `explainability_logs` | Explanation record | `shap_top_drivers`, `lime_rules`, `all_features` | Service persists only top SHAP drivers; aggregate detail is incomplete. |
| `rag_coping_logs` | Retrieval audit | `query_text`, `retrieved_interventions`, `prediction_id` | Written on every RAG call, including facial analyses; query text may contain emotion or user text. |
| `audit_logs` | Intended security audit | `action`, `ip_address`, `details` | No production code writes it; local row count is 0. |
| `facial_analyses` | Numeric facial results | emotion probabilities, score, level, confidence, model, source | No image/embedding stored; one row per analyzed frame. |
| `multimodal_assessments` | Fused assessment | modality results, overall score/category, confidence, fusion version, voice transcript | Voice transcript may persist free speech; recommendations/notes are not stored. |

### 3.2 Relationships

```text
users 1─N stress_assessments 1─N predictions 1─1 explainability_logs
users 1─N rag_coping_logs       (optional prediction FK)
users 1─N facial_analyses
users 1─N multimodal_assessments (optional assessment FK)
users 1─N audit_logs            (model exists; unused)
```

### 3.3 Schema/operations gaps

- `database/init.sql` has six tables and omits `facial_analyses` and `multimodal_assessments`.
- No Alembic or other migration path is present.
- ORM startup creation is not a substitution for versioned migrations; schema drift is already documented.
- `audit_logs` is not populated.
- `database/seed_data.py` creates three demo accounts in SQLite; `database/init.sql` also inserts demo accounts for PostgreSQL.
- `stress_ai.db` is the current development DB; `psych_stress.db` is older and lacks the two newer tables.

### 3.4 Local database snapshot

| Table | `stress_ai.db` | `psych_stress.db` |
|---|---:|---:|
| `users` | 4 | 2 |
| `stress_assessments` | 14 | 1 |
| `predictions` | 10 | 1 |
| `explainability_logs` | 9 | 1 |
| `rag_coping_logs` | **731** | 1 |
| `audit_logs` | **0** | 0 |
| `facial_analyses` | 673 | table absent |
| `multimodal_assessments` | 20 | table absent |

The 731 RAG rows versus 673 facial rows and 10 predictions is consistent with repeated RAG writes from facial analysis and the predictions page polling `/rag` every 30 seconds.

### 3.5 Data inventory and privacy relevance

| Data | Where it lives | Persistence |
|---|---|---|
| Name, email, bcrypt password hash | `users` | Indefinite until manually deleted; no account-deletion endpoint. |
| PSS responses, HR, HRV, sleep, workload, mood, anxiety, free-text notes | `stress_assessments` | Indefinite; sensitive psychological/health data. |
| Model probabilities, stress label | `predictions` | Indefinite. |
| SHAP/LIME explanations | `explainability_logs` | Top SHAP drivers and LIME rules; indefinite. |
| RAG query text and retrieved interventions | `rag_coping_logs` | Indefinite; facial calls use strings such as `dominant emotion ...`. |
| Numeric facial emotion probabilities and stress score | `facial_analyses` | One row per frame; no raw image. |
| Voice transcript (multimodal only) | `multimodal_assessments.voice_transcript` | Indefinite; standalone `/voice/analyze` does not persist. |
| Conversation history | In-process memory | 30-minute idle TTL; not a database record. |
| Voice-conversation state | In-process memory keyed by session ID | No idle-pruning of the manager map; 300-second max conversation duration. |
| Audit events | `audit_logs` | None written. |

**No privacy policy, terms of service, records-of-processing, data-retention schedule, data-subject export, account deletion, or consent-record store was found.** The SRS requires consent before facial processing, but only the integrated multimodal panel has explicit mic/camera checkboxes; standalone facial and voice pages rely on browser permission prompts.

---

## 4. End-to-End Workflows

### 4.1 Registration and login

1. `POST /auth/register` accepts email, password, and optional full name; assigns role `user`, `is_active=True`, `is_verified=True`.
2. Password hashing uses bcrypt with 12 rounds; legacy `salt$sha256` verification remains supported.
3. A JWT access token and refresh token are returned. The frontend stores the access token only.
4. `GET /auth/me` returns the current profile.
5. There is no email verification, password-reset flow, refresh-token endpoint, login rate limit, or lockout.
6. `get_current_user` does not reject `is_active=False`.

### 4.2 Questionnaire → prediction → explanation → coping

1. The user completes `frontend/src/app/assessment/page.tsx`; only answered items are sent.
2. The backend fills unanswered PSS items with `2` and missing physiological/workload fields with neutral defaults.
3. `StressService` computes `total_pss` using canonical reverse items `4,5,7,8`.
4. `POST /predictions/` engineer features, scales them with the persisted imputer/scaler, runs XGBoost, and persists a prediction.
5. `MLService` computes SHAP and LIME, persists top drivers and rules, and returns the prediction with explanation.
6. The predictions page reads the prediction and calls `POST /rag` to retrieve tailored interventions.
7. `RAGService` fetches the prediction, retrieves up to three protocols, and writes a `rag_coping_logs` row.

**Critical caveat:** the UI's displayed PSS item order does not match the canonical item order used by the backend scoring formula. See §8.

### 4.3 Facial stress scan

1. `frontend/src/app/facial/page.tsx` requests camera access and captures a JPEG every `1500 ms` (`CAPTURE_INTERVAL_MS = 1500`).
2. The frame is base64-encoded and posted to `/facial/analyze`.
3. `FacialService` decodes the frame, rejects payloads over `4 MB`, downsizes to at most `640 px`, detects the largest face with a Haar cascade, crops, converts to grayscale, resizes to `64×64`, and runs FER+ ONNX.
4. A smile cascade calibrates the CNN output; the eight class probabilities are combined with hand-set stress priors.
5. The numeric result is persisted in `facial_analyses`.
6. The endpoint calls RAG with the dominant emotion and writes a `rag_coping_logs` row on every analysis.
7. The response includes interventions; the frontend displays emotion bars, a stress gauge, and a session trend.

The raw image is not persisted. The frame **is transmitted to the backend**, so “your video never leaves the browser” is false; “only a small frame is transmitted and not stored as an image” is accurate.

### 4.4 Voice stress analysis

1. `VoicePanel` records audio, optionally transcribes with browser speech recognition, converts to 16 kHz mono WAV base64, and posts `/voice/analyze`.
2. `analyze_voice_stress` decodes audio, computes acoustic features, computes text language score when a transcript exists, fuses them, and returns a score/level/confidence plus optional RAG interventions.
3. The service checks VAD/quietness and can mark evidence as insufficient.
4. No voice result is persisted.
5. Voice typing has three possible paths: browser SpeechRecognition in `VoicePanel`, local Transformers.js Whisper-tiny.en in `ConversationBot`, and optional backend STT (`none` by default; `local` faster-whisper; `openai` Whisper API).

### 4.5 Multimodal assessment and session

1. `POST /multimodal/assess` accepts an optional assessment ID, voice audio/transcript, and facial image/reading ID.
2. Questionnaire, voice, and face are scored independently. Missing modalities are `None`, never filled with neutral scores.
3. Available modality scores are fused with confidence-aware weights.
4. Recommendations are retrieved from RAG using the fused level when at least one modality is available.
5. The result is persisted as a `multimodal_assessments` row; raw audio and frames are not stored, but the voice transcript is stored.
6. The session workflow (`/multimodal/sessions`) adds state (`collecting`, `provisional`, `completed`, etc.), 900-second sync-window staleness flags, a 30-minute idle TTL, and user-bound ownership checks.

### 4.6 Conversation bot

1. `POST /conversation/start` creates an in-memory session, optionally personalized by `user_name`.
2. Each message is scored by the voice-language analyzer, checked for safety language, and answered either by the deterministic offline response engine or, if configured, by an OpenAI-compatible LLM.
3. Sessions have a 30-minute idle TTL and are dropped on `DELETE /conversation/{id}`.
4. Session IDs are not bound to a user; any authenticated caller who knows a session ID can read or delete it.
5. Crisis/self-harm language receives supportive safety text and referral language, not emergency dispatch or diagnosis.

### 4.7 Analytics and export

1. `GET /analytics/user` aggregates the user's assessments, predictions, facial history, multimodal history, distributions, trends, and model performance.
2. `GET /analytics/admin` aggregates system-wide counts and distributions for admins.
3. `GET /reports/csv` returns the user's assessments as CSV.
4. `ReportService` is documented as “PDF/CSV” but only CSV is implemented.
5. `_load_model_performance()` reads `eval_metrics.json` at runtime for accuracy/F1/precision/recall/ROC-AUC, but hard-codes `model_type="GradientBoosting / XGBoost Classifier"` and `xai_status="Active (SHAP & LIME)"` instead of deriving them from the selected artifact.
6. `active_users_7d` is `max(assessment_users, prediction_users, facial_users)`, not a distinct union of all active users; it can undercount users whose only activity is split across tables.

---

## 5. Synthetic Data and Feature Engineering

### 5.1 Dataset provenance

`ml_engine/data/generate_synthetic_stress_dataset.py` is the only training-data generator. The checked-in CSV contains **3,000 rows × 23 columns**:

| Class | Count | Share |
|---|---:|---:|
| Low (`0`) | 450 | 15% |
| Moderate (`1`) | 1,500 | 50% |
| High (`2`) | 750 | 25% |
| Severe (`3`) | 300 | 10% |

There is no real patient, wearable, or survey data in the repository.

### 5.2 Label-generation formula

For each synthetic row:

```text
composite =
    0.40 * (total_pss / 40)
  + 0.25 * (1 - hrv_sdnn / 120)
  + 0.20 * (1 - sleep_hours / 10)
  + 0.15 * ((anxiety_score - 1) / 9)
  + N(0, 0.015)
```

The result is clipped to `[0,1]`. Labels are assigned at the 15th, 65th, and 90th percentiles of the generated composite:

```text
Moderate cutoff: 0.399528065
High cutoff:     0.503391556
Severe cutoff:   0.571157497
```

The generator's comments mention sentiment, but the implemented label formula uses **anxiety score**, not sentiment. Physical activity, sleep efficiency, work hours, screen time, breaks, and sentiment do not directly determine the label.

### 5.3 Dataset ranges

| Variable | Synthetic range | Mean/notes |
|---|---:|---|
| `total_pss` | 5–33 | Mean 20.22; official PSS bands: 109 Low / 2,752 Moderate / 139 High. |
| `heart_rate` | 60–97.3 bpm | Training distribution, not full API range. |
| `hrv_sdnn` | 21.1–87 ms | Higher values generally lower generated stress. |
| `sleep_hours` | 3.7–9.7 | |
| `sleep_efficiency` | 58.6–98.8% | |
| `physical_activity_min` | 0–81 | |
| `work_hours` | 4.4–13.9 | |
| `screen_time_hours` | 1–9.2 | |
| `breaks_per_day` | 1–6 | |
| `sentiment_score` | -0.75–0.81 | |
| `anxiety_score` | 1.3–9.1 | |

**Important:** synthetic labels do not align with official PSS bands. For example, class `Low` contains PSS totals up to 21, class `High` starts at 18, and class `Severe` starts at 21. The model therefore cannot be interpreted as predicting official PSS severity bands.

### 5.4 Feature space

`FEATURE_COLUMNS` has 25 entries:

1. `pss_q1` … `pss_q10`
2. `total_pss`
3. `heart_rate`
4. `hrv_sdnn`
5. `sleep_hours`
6. `sleep_efficiency`
7. `physical_activity_min`
8. `work_hours`
9. `screen_time_hours`
10. `breaks_per_day`
11. `sentiment_score`
12. `anxiety_score`
13. `hrv_to_hr_ratio`
14. `sleep_deficiency_index`
15. `work_stress_factor`
16. `composite_strain_index`

The four engineered features are:

```text
hrv_to_hr_ratio = hrv_sdnn / (heart_rate + 1e-5)

sleep_deficiency_index =
    max(0, 8 - sleep_hours) * 0.7
  + ((100 - sleep_efficiency) / 100) * 3

work_stress_factor =
    (work_hours + screen_time_hours) / (max(1, breaks_per_day) * 2)

composite_strain_index =
    0.35 * (total_pss / 40)
  + 0.25 * (anxiety_score / 10)
  + 0.20 * (1 - (sentiment_score + 1) / 2)
  + 0.20 * sleep_deficiency_index
```

`composite_strain_index` is **not bounded to [0,1]**; the observed synthetic maximum is about `1.327`. A test named `test_composite_strain_between_0_and_1` currently allows values up to `2.0`, so the name overstates the assertion.

### 5.5 Preprocessing and leakage

- Imputation: median (`SimpleImputer`).
- Scaling: `RobustScaler`.
- Split: `train_test_split(test_size=0.2, random_state=42, stratify=y)`.
- **Leakage:** `train_pipeline.py` calls `preprocessor.preprocess_df(df, is_training=True)` on the full 3,000-row dataset and only then splits. The imputer and scaler therefore see test-set distributions. Correct practice is to fit on training data only and transform validation/test data separately.
- The checked-in preprocessor artifact contains the fitted imputer/scaler; inference correctly reuses it.

### 5.6 Dataset limitations

- PSS item distributions are independent uniform draws; real PSS items are correlated.
- Physiological variables are generated linearly from the PSS latent score plus Gaussian noise.
- The label uses four of the features that the model also receives, creating **target circularity**.
- Synthetic Severe cases are only 10% of rows and are generated at the tail of a hand-built composite.
- The generator's default is 2,500 rows, but training and the checked-in CSV use 3,000.
- There is no missing-data simulation matching real questionnaire non-response, no site/device effects, and no demographic variation.
- No external dataset is used for validation.

---

## 6. Model Development

### 6.1 Candidate models and cross-validation

`StressModelTrainer` evaluates three candidates with 5-fold stratified CV and macro-F1:

| Candidate | Key parameters | CV macro-F1 |
|---|---|---:|
| Random Forest | `n_estimators=150`, `max_depth=10`, `min_samples_split=4` | 0.8234041122 |
| Gradient Boosting | `n_estimators=120`, `max_depth=4`, `learning_rate=0.1` | 0.8231427189 |
| XGBoost | `n_estimators=150`, `max_depth=5`, `learning_rate=0.08`, `subsample=0.85`, `colsample_bytree=0.85` | **0.8246032285** |

XGBoost is selected. The `GridSearchCV` calls use an **empty `param_grid`**, so the reported “grid search” is only a cross-validated evaluation of fixed hyperparameters; no hyperparameter tuning occurs.

### 6.2 Persisted artifact

`ml_engine/models/stress_model.joblib` contains:

- `model_name`: `XGBoost`
- `model`: `XGBClassifier`
- `cv_results`: the three CV scores above
- multiclass objective `multi:softprob`, `eval_metric=mlogloss`

Inference requires compatible scikit-learn/XGBoost/joblib versions. `ml_engine/predict.py` loads the model and preprocessor from `ml_engine/models/`.

### 6.3 Fallback predictor

If artifacts are missing, `ml_engine/predict.py` uses a hand-built score:

```text
score =
    0.40 * (total_pss / 40)
  + 0.25 * (1 - min(hrv_sdnn, 100) / 100)
  + 0.20 * (1 - min(sleep_hours, 8) / 8)
  + 0.15 * (anxiety_score / 10)
```

with bands `<0.30 Low`, `<0.55 Moderate`, `<0.75 High`, else `Severe`, plus fixed hand-set probability vectors. That fallback is not the trained model and should not be presented as a model output.

### 6.4 Global feature importance

The artifact's XGBoost feature importances are led by:

| Feature | Importance |
|---|---:|
| `total_pss` | 0.31103 |
| `composite_strain_index` | 0.10061 |
| `hrv_to_hr_ratio` | 0.06946 |
| `anxiety_score` | 0.06193 |
| `hrv_sdnn` | 0.05342 |
| `sleep_hours` | 0.03209 |
| `sleep_deficiency_index` | 0.03059 |

PSS items, sleep efficiency, work hours, screen time, and other inputs follow at lower importance. The dominance of `total_pss` and `composite_strain_index` is expected because the synthetic label was constructed from those same variables; it is not independent evidence that these are the most important clinical drivers.

---

## 7. Evaluation Results

### 7.1 Reported held-out results

`ml_engine/models/eval_metrics.json` reports a 600-row synthetic test set:

| Metric | Value |
|---|---:|
| Accuracy | 0.8633 |
| Macro precision | 0.8602 |
| Macro recall | 0.8317 |
| Macro F1 | 0.8445 |
| ROC-AUC (OVR macro) | 0.9743 |
| Weighted precision | 0.8640 |
| Weighted recall | 0.8633 |
| Weighted F1 | 0.8629 |

Confusion matrix (rows = actual, columns = predicted):

```text
[[72, 18,  0,  0],
 [12, 272, 16,  0],
 [ 0, 16, 128,  6],
 [ 0,  0, 14, 46]]
```

Per-class results:

| Class | Support | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| Low | 90 | 0.8571 | 0.8000 | 0.8276 | 0.9883 |
| Moderate | 300 | 0.8889 | 0.9067 | 0.8977 | 0.9655 |
| High | 150 | 0.8101 | 0.8533 | 0.8312 | 0.9582 |
| Severe | 60 | 0.8846 | 0.7667 | 0.8214 | 0.9850 |

`model_evaluator.py` labels the per-class `recall` field as “accuracy” in the report; the values above are recalls. The evaluator does not compute log loss, MCC, kappa, top-k accuracy, calibration, or confidence intervals.

### 7.2 Supplementary audit metrics

Recomputed from the saved test predictions/artifact:

| Diagnostic | Value |
|---|---:|
| Balanced accuracy | 0.8317 |
| Weighted ROC-AUC | 0.9691 |
| Multiclass log loss | 0.3378 |
| MCC | 0.78995 |
| Cohen's kappa | 0.78958 |
| Top-2 accuracy | 0.99833 |
| Mean maximum predicted probability | 0.8817 |

### 7.3 Bootstrap confidence intervals

Reproducible bootstrap with 2,000 replicates and `numpy.random.default_rng(42)`:

| Metric | 95% percentile interval | Median |
|---|---|---:|
| Accuracy | 0.8367–0.8900 | 0.8633 |
| Macro F1 | 0.8101–0.8762 | 0.8441 |
| ROC-AUC OVR macro | 0.9665–0.9810 | 0.9743 |

The macro-F1 interval includes values below the SRS 85% target. Intervals depend on the resampling method and seed; the point estimates, not the intervals, are stored in the app artifact.

### 7.4 Calibration and selective prediction

Post-hoc diagnostics on the synthetic test predictions:

| Diagnostic | Value |
|---|---:|
| ECE-10 | 0.0289 |
| MCE | 0.0586 |
| Multiclass Brier sum | 0.2052 |

Selective accuracy by maximum predicted probability:

| Threshold | Accuracy | Coverage |
|---:|---:|---:|
| 0.6 | 0.8819 | 0.9317 |
| 0.7 | 0.9052 | 0.8617 |
| 0.8 | 0.9204 | 0.7750 |
| 0.9 | 0.9434 | 0.6183 |

These are synthetic and post-hoc. The application does not display calibration metrics, does not apply a selective-prediction threshold, and does not expose confidence intervals.

### 7.5 Requirements and claim reconciliation

| Claim/target | Source | Verified status |
|---|---|---|
| Accuracy 86.3% | README table | Matches artifact. |
| Macro F1 84.5% | README table | Matches artifact. |
| ROC-AUC 97.4% | README table | Matches artifact. |
| Macro F1 `>= 85%` | SRS target | **Not met** (`84.45%`). |
| Accuracy 96–97% | `SYSTEM_ARCHITECTURE_GUIDE.md` | **Not supported**. |
| Accuracy 97%, macro F1 89.3%, ROC-AUC 99.5% | `SYSTEM_ARCHITECTURE_GUIDE.md` | **Not supported** by artifact or rerun. |
| “37 tests” | `SYSTEM_ARCHITECTURE_GUIDE.md` | **Outdated**; current collection is 123. |
| Synthetic cutoffs 0.35/0.58/0.78 | SRS/guide | **Incorrect**; actual percentiles are 0.399528065/0.503391556/0.571157497. |

### 7.6 What the evaluation proves — and does not prove

It proves that the pipeline can fit a synthetic, feature-derived multiclass target and produce plausible held-out accuracy on that same generated distribution. It does **not** prove:

- validity for real users or patients;
- measurement invariance across devices, languages, cultures, or clinical groups;
- calibration on real data;
- robustness to missingness, adversarial input, or distribution shift;
- that the predicted class corresponds to an official PSS or clinical band;
- fairness across demographic subgroups;
- that SHAP/LIME explanations are causal or clinically meaningful;
- that coping recommendations improve outcomes.

---

## 8. PSS-10 and Severity Scoring

### 8.1 Canonical PSS-10

The PSS-10 asks about the last month with a 0–4 frequency scale (`Never`, `Almost never`, `Sometimes`, `Fairly often`, `Very often`). Items 4, 5, 7, and 8 are positively worded and reverse-scored:

```text
total_pss =
    q1 + q2 + q3 + q6 + q9 + q10
  + (4 - q4) + (4 - q5) + (4 - q7) + (4 - q8)
```

Official item order used by the CMU scoring guidance:

| Item | Content | Scoring |
|---:|---|---|
| 1 | Upset by something unexpected | Normal |
| 2 | Unable to control important things | Normal |
| 3 | Nervous and stressed | Normal |
| 4 | Confident about handling personal problems | Reverse |
| 5 | Things were going your way | Reverse |
| 6 | Could not cope with all the things you had to do | Normal |
| 7 | Able to control irritations in your life | Reverse |
| 8 | Felt on top of things | Reverse |
| 9 | Angered by things outside your control | Normal |
| 10 | Difficulties piling up so high you could not overcome them | Normal |

Common descriptive bands are `0–13 Low`, `14–26 Moderate`, `27–40 High`. The CMU scoring page provides scoring instructions and notes that the PSS is not a diagnostic instrument; it does not provide validated diagnostic cutoffs for individual clinical decisions. The PSS is copyrighted; commercial use/reproduction may require permission from the rights holder.

### 8.2 Backend implementation

`StressService` correctly reverse-scores `pss_q4`, `pss_q5`, `pss_q7`, and `pss_q8` and sums all ten items. Unanswered items default to `2`, so an entirely skipped questionnaire yields:

```text
6 normal items × 2 + 4 reverse items × (4 - 2) = 12 + 8 = 20
```

which is `Moderate`.

### 8.3 Frontend content-validity defect

`frontend/src/app/assessment/page.tsx` uses this displayed order:

| Displayed item | Displayed content | Canonical item | Backend treatment | Result |
|---:|---|---:|---|---|
| q1 | Upset by unexpected event | 1 | Normal | Correct |
| q2 | Unable to control important things | 2 | Normal | Correct |
| q3 | Nervous and stressed | 3 | Normal | Correct |
| q4 | Confident handling problems | 4 (R) | Reverse | Correct |
| q5 | Things going your way | 5 (R) | Reverse | Correct |
| q6 | Able to control irritations | 7 (R) | **Normal** | **Wrong**; positive item not reversed |
| q7 | On top of things | 8 (R) | Reverse | Correct |
| q8 | Angered by outside things | 9 (normal) | **Reverse** | **Wrong**; negative item reversed |
| q9 | Unable to control how you spend time | Non-standard | Normal | Not the official item 6 |
| q10 | Difficulties piling up | 10 | Normal | Correct |

Canonical item 6 (“could not cope with all the things you had to do”) is absent. The displayed q9 substitutes a different negative item. Because the three affected items each contribute 0–4 points, the worst-case total-score discrepancy is approximately **±12 points**. This can change the descriptive band and therefore the model input, the multimodal questionnaire level, and RAG targeting.

The API is correct for clients that send canonical item numbers. The bug is in the frontend wording/order, not in `StressService`. Because `multimodal.py` scores the stored `pss_q*` fields with the canonical formula, it inherits the mismatch for assessments created through the frontend.

### 8.4 PSS-related limitations

- PSS measures perceived stress over the past month; facial/voice/multimodal inputs are momentary. Fusion mixes different time scales.
- The model's four-class output is not a PSS band.
- Neutral defaults for skipped items can bias totals toward the midpoint and are not a validated missing-data strategy.
- Free-text `notes` are not sentiment-analyzed; the UI sends a user-selected sentiment slider.
- PSS licensing and commercial-use terms must be confirmed before deployment.

## 9. Facial Expression Pipeline

### 9.1 Processing path

| Stage | Implementation | Notes |
|---|---|---|
| Capture | Browser `getUserMedia` + canvas JPEG | `frontend/src/app/facial/page.tsx` |
| Interval | `CAPTURE_INTERVAL_MS = 1500` | 1.5 s, not the documented 2.5 s. |
| Transport | Base64 JPEG in JSON | Frames are transmitted to the backend. |
| Size limit | 4 MB decoded payload | `MAX_IMAGE_BYTES = 4 * 1024 * 1024`. |
| Downscale | Longest side ≤ 640 px | Bounds inference cost. |
| Detection | OpenCV Haar frontal-face cascade | Largest detected face; minimum detection size 48×48. |
| Crop | 15% context margin | `margin=0.15`. |
| Preprocess | Grayscale, 64×64, raw float 0–255 | No ImageNet normalization; code comments warn that normalization collapses FER+ to neutral. |
| Model | FER+ `emotion-ferplus-8` ONNX | Input name `Input3`; output softmax over 8 classes. |
| Calibration | Smile cascade + neutral correction | See below. |
| Persistence | One numeric `facial_analyses` row | No image or embedding stored. |
| RAG | One `rag_coping_logs` row per analysis | `query_text="dominant emotion ..."`. |

Inference is wrapped in `asyncio.to_thread`; this is the only inference path that explicitly avoids blocking the async event loop.

### 9.2 Emotion labels and stress priors

FER+ label order:

```text
neutral, happiness, surprise, sadness, anger, disgust, fear, contempt
```

Hand-set priors on a 0–100 scale:

| Emotion | Prior |
|---|---:|
| Happiness | 8 |
| Neutral | 30 |
| Surprise | 48 |
| Contempt | 56 |
| Sadness | 66 |
| Fear | 75 |
| Disgust | 81 |
| Anger | 88 |

The stress score is the probability-weighted sum of these priors:

```text
stress_score = Σ (p_emotion × prior_emotion)
```

The priors are on the 0–100 scale, so the result is already 0–100; there is no additional ×100 multiplication. The score is rounded to one decimal.

### 9.3 Calibration heuristic

The code applies the following before scoring:

- If the Haar smile cascade detects a smile:
  - `happiness = max(happiness, 0.5)`
  - `neutral *= 0.3`
- Otherwise:
  - `neutral *= 0.85`
- Renormalize the eight probabilities.

This is a bias-correction heuristic, not probability calibration. It can amplify happiness when a smile is detected and suppress neutral responses. There is no temperature scaling, isotonic calibration, or validation against labeled webcam data.

### 9.4 Levels and confidence

| Score | Level |
|---:|---|
| `>= 80` | Severe |
| `>= 60` | High |
| `>= 35` | Moderate |
| `< 35` | Low |

`confidence_score` is the **maximum emotion probability**, not a confidence that the resulting stress level is correct. A high-confidence neutral prediction can therefore produce a low stress score with high facial confidence.

### 9.5 API behavior

- `POST /api/v1/facial/analyze` requires authentication.
- Empty/invalid base64 → 400.
- Payload over 4 MB → 413.
- No face detected → 422.
- The endpoint returns `interventions` populated through a RAG call.
- `GET /api/v1/facial/history` returns the user's own last 50 rows plus the latest score/level.
- No image is returned or stored.
- The response includes processing time and model name.

`facial_service.py` uses a module-level singleton analyzer and claims horizontal scalability. The facial inference itself is thread-offloaded, but session features elsewhere are process-local.

### 9.6 Verified local values

A verification image (`/tmp/lena.jpg`) produced approximately:

| Field | Value |
|---|---:|
| Dominant emotion | Neutral |
| Neutral probability | 0.9146 |
| Stress score | 33.0 |
| Stress level | Low |
| Processing time | ~37.6 ms |
| Model | `ferplus-fer2013` |

These values confirm that the ONNX path works; they are not a validation result.

### 9.7 Facial limitations and doc mismatches

- The model identifies **facial expression**, not stress. The stress mapping is heuristic.
- FER+ was trained on posed/curated face crops. Webcam lighting, occlusion, glasses, masks, head pose, and cultural display rules can change outputs.
- The smile/neutral correction is unvalidated and dataset-specific.
- The app does not expose emotion-class accuracy, false-positive rates, or subgroup performance.
- The docs say “FER2013 CNN” and README says 48×48; the actual ONNX model is FER+ with 64×64 input.
- README/SRS say frames are analyzed every 2.5 s; code uses 1.5 s.
- README says “video never leaves the browser”; frames are transmitted.
- “Anonymized frames” is not accurate: a face crop is biometric-adjacent data and is sent over the network.
- No standalone facial consent checkbox; browser camera permission is the only gate.
- Every frame is persisted as a numeric row and triggers a RAG log row, which can create high-volume sensitive behavioral data.
- Facial confidence is not calibrated and is not a clinical confidence measure.

---

## 10. Voice Stress Pipeline

### 10.1 Input and features

`backend/app/services/voice_service.py` accepts base64 audio, decodes it with `librosa`/`soundfile`, optionally uses `ffmpeg`, and extracts:

- pitch mean, standard deviation, range;
- RMS energy mean and standard deviation;
- speech/silence ratio;
- zero-crossing rate;
- spectral centroid, bandwidth, rolloff;
- 13 MFCC means;
- jitter and shimmer approximations.

`jitter` is the mean absolute difference between consecutive pitch estimates divided by mean pitch. `shimmer` is energy standard deviation divided by mean energy. These are simplified approximations, not clinical acoustic measures.

### 10.2 Acoustic stress score

Each indicator is normalized to `[0,1]`:

| Component | Transform | Weight |
|---|---|---:|
| Pitch variation | `min((pitch_range / pitch_mean) * 0.3, 1)` | 0.15 |
| Pitch mean | `min(max((pitch_mean/300 - 1) * 0.2, 0), 1)` | 0.15 |
| Energy variability | `min((energy_std / energy_mean) * 0.4, 1)` | 0.15 |
| Speech/silence ratio | `min(ratio * 0.5, 1)` | 0.10 |
| Zero-crossing rate | `min(zcr * 10, 1)` | 0.10 |
| Spectral centroid | `min(centroid / 4000, 1)` | 0.08 |
| MFCC-1 | `min(abs(mfcc_1) * 2, 1)` | 0.07 |
| Jitter | `min(jitter * 5, 1)` | 0.10 |
| Shimmer | `min(shimmer * 3, 1)` | 0.10 |

```text
acoustic_score = Σ(indicator_i × weight_i)
```

Weights sum to `1.0`. The score is clipped to `[0,1]`.

A “sad/flat tone” heuristic can lift the score to at least `0.62` when the signal is audible, low-pitched, subdued, and monotonous. This rule is a heuristic and can fire on quiet or tired speech.

Acoustic confidence:

```text
0.4
+ 0.4 * min(speech_silence_ratio, 1)
+ 0.2 * min(pitch_mean / 200, 1)
```

clamped to `[0.2, 1.0]`.

Acoustic levels are three-band:

```text
< 0.33      Low
< 0.60      Moderate
>= 0.60     High
```

### 10.3 VAD and audio-level handling

| Constant | Value | Purpose |
|---|---:|---|
| `ABSOLUTE_SILENCE_FLOOR` | 0.002 | Below this, no usable speech energy. |
| `QUIET_THRESHOLD` | 0.015 | Speech present but near noise floor. |
| `LOUD_THRESHOLD` | 0.35 | Loud speech. |

Audio labels: `silent`, `very_quiet`, `quiet`, `normal`, `loud`. The service can return `insufficient_evidence=True`, a quiet warning, and `voice_available=False` rather than inventing a result.

### 10.4 Text scoring

When a transcript is available, `voice_language.py` scores sentences with contextual rules:

| Rule | Effect |
|---|---:|
| Base per sentence | +0.22 |
| Severe/distress phrase | +0.20 each, cap 3 |
| Bare distress word | +0.10 each, cap 3 |
| Shutdown/withdrawal phrase | +0.10 each, cap 2 |
| Help-seeking phrase | +0.08, cap 1 |
| Positive phrase | −0.12 each, cap 2 |
| Amplifier with distress | +0.06 |
| Masking phrase with no other distress | Set to 0.30 |
| Safety phrase | Minimum 0.75 |
| Subject “other” / “mixed” | Damping weight 0.25 / 0.6 |
| Past tense | Damping weight 0.5 |

The contextual damping formula is:

```text
damped = 0.15 + (raw - 0.15) × subject_weight × tense_weight
```

Sentence aggregation:

```text
aggregate = 0.55 × max(sentence_scores) + 0.45 × mean(sentence_scores)
```

The aggregate is clipped to `[0.02, 0.97]`. If severe language is present and no safety phrase dominates, it is raised to at least `0.62`. Text confidence is:

```text
0.4 + 0.04 × word_count + (0.1 if safety phrase)
```

clamped to `[0.3, 0.9]`.

Negation handling is scope-aware, but rule-based. Sarcasm, indirect self-harm language, cultural idioms, and quoted speech remain difficult.

### 10.5 Voice/text fusion

```text
voice_weight_base = 0.45
text_weight_base  = 0.55
```

Each weight is multiplied by `max(0.05, confidence) × (0.5 + |score - 0.5| × 2)`, then normalized. The text weight is clamped to `[0.30, 0.70]`; the voice weight is `1 - text_weight`. Neither modality can disappear completely.

Post-fusion floors:

| Condition | Minimum fused score |
|---|---:|
| Severe text evidence | 0.66 |
| Help-seeking text | 0.62 |
| Sad/flat tone, unless calm veto | 0.61 |

Confidence is a weighted combination of modality confidences, clamped to `[0,1]`. The final level is three-band (`Low`, `Moderate`, `High`).

### 10.6 Sessions and persistence

- `POST /voice/analyze` does not persist audio or results.
- `POST /voice/start` accepts `session_id` and `user_id`; the `user_id` is not used for ownership.
- `POST /voice/turn` and `GET /voice/session/{session_id}` require authentication but do not check that the session belongs to the caller.
- Voice conversation managers are stored in a global in-process dictionary keyed by session ID.
- `max_session_duration` is 300 seconds, but the manager map is not idle-pruned; `reset_conversation_session` only runs on start/is not a general TTL reaper.
- Multi-worker deployment can route session calls to a different worker and lose state.

### 10.7 Voice limitations

- The acoustic score is a hand-weighted heuristic, not a trained classifier.
- Pitch tracking is sensitive to microphone, room noise, compression, and gender/age; there is no device or speaker normalization.
- Jitter/shimmer approximations are not equivalent to clinical acoustic perturbation measures.
- The text model is rule-based and English-centric; it does not detect all crisis language and can misread negation, quotes, or third-party statements.
- The three-band voice level is not the same as the four-band multimodal level.
- There is no external validation, calibration, fairness analysis, or test-retest reliability.
- The UI/README should not imply the voice score is a medical or “lie detector” measurement.

---

## 11. Multimodal Fusion

### 11.1 Fusion algorithm

`backend/app/services/multimodal.py` defines:

```text
FUSION_METHOD = "confidence-weighted-provisional-v1"
FUSION_VERSION = "1.0"
```

For each available modality `m`:

```text
effective_weight(m) =
    max(0.05, confidence_m) × (0.5 + |score_m - 0.5| × 2)
```

Weights are normalized to sum to 1. If any normalized weight exceeds `0.70`:

- clamp that weight to `0.70`;
- redistribute the remainder proportionally to the other available modalities.

Final score:

```text
fused_score = Σ(score_m × weight_m)
```

Final confidence:

```text
weighted mean of confidence_m
clamped to [0.15, 0.95]
```

Fused categories:

| Score | Category |
|---:|---|
| `< 0.33` | Low |
| `< 0.60` | Moderate |
| `< 0.80` | High |
| `>= 0.80` | Severe |

Missing modalities are unavailable; they are never assigned a neutral score. If all modalities are missing, the result is `score=None`, `level="Uncertain"`, and `insufficient=True`.

### 11.2 Modality handling

- Questionnaire score = `total_pss / 40`, confidence `0.85`.
- Voice score = voice/text fused score, with its own confidence.
- Facial score = facial stress score / 100, with max-emotion confidence.
- The ML prediction corroborates the questionnaire; it is not counted as a separate vote.
- Recommendations are retrieved from RAG using the fused category and voice transcript when available.
- `assessment_id` is optional; the questionnaire result can include an ML prediction and SHAP drivers.

### 11.3 Inconsistencies

1. **Questionnaire bands:** the questionnaire detail uses official three-band PSS interpretation (`<=13 Low`, `14–26 Moderate`, `>=27 High`). Fusion uses four bands on the normalized score. A PSS total of `32/40` is `High` in the detail but `0.80` → `Severe` in fusion.
2. **Voice bands:** voice detail uses three bands (`Low`, `Moderate`, `High`); fusion can assign `Severe`.
3. **Facial bands:** facial detail uses four bands with thresholds `35/60/80`; fusion converts to normalized `0.35/0.60/0.80` and uses `0.33/0.60/0.80`, so facial scores between `0.33` and `0.35` can be `Moderate` in fusion but `Low` in the facial detail.
4. **Assessment ID:** the response's `assessment_id` is set to the saved multimodal record ID, not the optional questionnaire/assessment ID. The DB row does store the actual `assessment_id` FK.
5. **GET reconstruction:** `GET /multimodal/{record_id}` returns empty `recommendations` and an empty `overall_note` because those are not persisted.
6. **Unavailable overall score:** finalization stores `overall_score=0.0` when no modality is available, while the category is `Uncertain`; the raw response uses `None`. Consumers must not interpret `0.0` as “no stress.”
7. **Rounded weights:** displayed weights are rounded to three decimals and may not sum exactly to `1.0`.
8. **PSS inheritance:** multimodal questionnaire scoring uses canonical reverse items, but any assessment created through the mismatched frontend carries the UI content error.

### 11.4 Session workflow

`backend/app/services/multimodal_session.py` implements:

- States: `idle → initializing → collecting → analyzing → finalizing → completed`; recoverable `error`; `cancelled`.
- Parallel questionnaire, voice, and facial slots.
- Sync window: `900 s` (`MULTIMODAL_SYNC_WINDOW_S`, default 900).
- Session idle TTL: `30 min` (`MULTIMODAL_SESSION_TTL_MIN`, default 30).
- Stale slots are flagged if older than 15 minutes; they are not silently treated as current.
- Sessions are user-bound; `fetch_session` checks `user_id`.
- Only the finalized result is persisted.
- Raw audio and frames are not stored; the transcript is stored in the final record.

### 11.5 Multimodal limitations

- Fusion weights and confidences are heuristic and uncalibrated.
- The questionnaire measures the past month, while voice/facial signals are momentary; the fusion has no explicit temporal model.
- Face and voice can be affected by mood, pain, fatigue, medication, culture, and context; the app cannot distinguish these.
- There is no gold-standard stress label for real multimodal data.
- No missing-modality sensitivity analysis, ablation, calibration, or external validation.
- Fused category bands are not clinically validated.
- The API is explicitly labeled provisional; the UI and docs should preserve that label rather than presenting a definitive diagnosis.

---

## 12. Explainability (SHAP and LIME)

### 12.1 Pipeline

`ml_engine/src/explainable_ai.py` implements:

- SHAP `TreeExplainer` for tree models, with `KernelExplainer` fallback.
- LIME `LimeTabularExplainer` with a background sample plus jitter.
- Per-instance top drivers (up to 7) and LIME if-then rules.
- `impact` labels `increases_stress` or `reduces_stress`.

`MLService` persists:

- `shap_top_drivers`
- `lime_rules`
- a model version, e.g. `xgboost-synthetic-v1`

`GET /explainability/{prediction_id}` returns the persisted top drivers and LIME rules. The prediction response can also include SHAP/LIME data.

### 12.2 Known correctness issues

1. **Class-relative impact labels.** SHAP values are computed for the predicted class. A positive value is labeled `increases_stress` even when the predicted class is `Low`; in that case, a positive contribution supports “Low,” so the label should be “supports the predicted class,” not “increases stress.” The current UI can mislead users about protective factors.
2. **Only top drivers persisted.** `explain_instance_shap` returns top 7 in `top_drivers` and all features in `all_features`, but `MLService` stores only `top_drivers`. The detail response's `all_features` therefore duplicates/approximates the top set rather than providing a complete attribution vector.
3. **LIME operates in scaled space.** Rules such as `total_pss > 22.0` can be in the `RobustScaler`-transformed space, so they are not direct raw clinical thresholds. The UI may display them as if they were raw units.
4. **No global explanation endpoint.** The frontend computes “What Matters Most for Stress Overall” by normalizing the current local SHAP drivers (`frontend/src/app/explainability/page.tsx`, around lines 206–212), not by loading the model's global feature importances or a global SHAP summary. If no local drivers exist, it shows hardcoded demo importance values.
5. **No stability or fidelity tests.** There are no tests for SHAP additivity, LIME local fidelity, rank stability, or agreement across repeated runs.
6. **Correlated features.** TreeSHAP can split credit among correlated synthetic features; the ranking should not be read as independent causal effects.

### 12.3 What explanations mean

SHAP/LIME explain the **model's output for a particular input**. They do not explain the user's biology, do not identify causes of stress, and do not establish that changing a feature would change the user's stress. The app should label them as model-attribution explanations, not clinical explanations.

### 12.4 Operational note

SHAP/LIME computation is called inline from async request handlers for predictions. Unlike facial inference, it is not offloaded to a thread. A single complex explanation can block the event loop for other requests.

---

## 13. Retrieval-Augmented Coping Interventions

### 13.1 Corpus

`ml_engine/rag/rag_knowledge_base.json` contains 12 curated, evidence-informed self-help protocols with 47 total steps:

| ID | Title | Category | Stress levels |
|---|---|---|---|
| `KB-CBT-01` | Cognitive Reframing for Perceived Overwhelm | CBT | High, Severe |
| `KB-ANS-02` | Box Breathing & Vagus Nerve Stimulation | Autonomic regulation | Moderate, High, Severe |
| `KB-SLP-03` | Circadian Synchronization & NSDR | Sleep hygiene | Moderate, High |
| `KB-WRK-04` | Pomodoro Ultradian Rhythm & Micro-Rest Breaks | Workload/ergonomics | Moderate, High |
| `KB-ACT-05` | Aerobic Somatic Tension Release | Physical activity | Moderate, High |
| `KB-MND-06` | Mindful Body Scan & Emotional Labeling | Mindfulness | Moderate, High, Severe |
| `KB-ANG-07` | Cool-Down Protocol for Anger & Irritability | Anger regulation | High, Severe |
| `KB-FEA-08` | Grounding & Worry Containment for Fear | Fear/anxiety | High, Severe |
| `KB-SAD-09` | Behavioural Activation for Low Mood | Sadness/mood | Moderate, High |
| `KB-SUR-10` | Sensory Downtime After Overstimulation | Overstimulation | Moderate |
| `KB-DIS-11` | Somatic Release for Disgust & Tension | Disgust/somatic | High |
| `KB-HAP-12` | Savoring & Positive Emotion Amplification | Positive emotion | Low |

Each item has `target_drivers`, `target_emotions`, `stress_levels`, a protocol, and an `evidence_base` label. The `evidence_base` strings are not citations or outcome evidence; there is no linked bibliography or contraindication section in the corpus.

### 13.2 Retrieval

`ml_engine/src/rag_engine.py`:

- Builds a `TfidfVectorizer(stop_words="english")` over title, category, summary, and target drivers.
- Constructs a query from stress level, top SHAP driver names, user query, and emotion.
- Computes cosine similarity.
- Boosts candidate scores:
  - `+0.25` per matching target driver;
  - `+0.4` for matching target emotion;
  - `+0.15` for matching stress level.
- Returns top `k` (default 3).
- Does **not** generate text or call an LLM.

The module docstring mentions a semantic-embedding fallback, but no embedding fallback is implemented. This is lexical retrieval only; paraphrases and semantically related but non-overlapping wording can be missed.

### 13.3 API behavior and logging

- `POST /api/v1/rag` requires authentication.
- It accepts `prediction_id`, `query_text`, and optional `emotion`.
- It loads the prediction by ID **without checking that the prediction belongs to the authenticated user**.
- If no prediction ID is supplied or the prediction is not found, it uses `stress_level="Moderate"`.
- It writes a `rag_coping_logs` row for every call.
- `frontend/src/app/predictions/page.tsx` calls `/rag` on load and every 30-second live-data poll, creating duplicate log rows.
- `frontend/src/app/facial/page.tsx` indirectly triggers a RAG call on every analyzed frame through the facial endpoint.
- The local database has 731 RAG logs versus 673 facial analyses and 10 predictions, consistent with this behavior.
- `MLService.get_prediction_detail` reads the most recent RAG log for the prediction; it does not create one when a prediction is first generated.

### 13.4 Privacy and security implications

`rag_coping_logs.query_text` can contain free text or emotion labels, and `retrieved_interventions` can reveal mental-health context. There is no user-facing explanation of this retention and no deletion endpoint. Because `/rag` accepts arbitrary prediction IDs, an authenticated attacker can obtain another user's stress level and intervention plan if they can guess or obtain a prediction UUID. This is an object-level authorization (IDOR) defect.

### 13.5 Evidence quality

The interventions are plausible self-help techniques with varying evidence:

- CBT, behavioral activation, breathing/HRV biofeedback, PMR, sleep hygiene, physical activity, affect labeling, and micro-breaks have research support in general or selected populations.
- The corpus's specific protocol wording, duration, targeting rules, and “evidence_base” labels have not been validated as a package.
- There is no screening for contraindications (e.g., breathing exercises for panic, physical activity limitations), no crisis escalation path inside the RAG cards, and no clinician review.
- The app should not call these “clinical interventions” or claim they treat a disorder.

### 13.6 Recommendations for the corpus

- Attach a real citation and evidence grade to each item.
- Add contraindications and “stop if” guidance.
- Differentiate immediate stabilization from ongoing coping.
- Add a crisis/safety card and local emergency guidance.
- Separate “what the evidence supports” from “what this app recommends.”
- Evaluate retrieval relevance and user outcomes, not just whether text is returned.

---

## 14. Conversation Bot and Speech-to-Text

### 14.1 Conversation architecture

`backend/app/services/conversation/` contains:

- `context.py`: in-memory sessions, history, facts/preferences, TTL.
- `manager.py`: start/message/history/end orchestration.
- `response.py`: deterministic offline response engine.
- `safety.py`: crisis/self-harm language detection and supportive response.
- `activities.py`: guided breathing, grounding, thought organization, relaxation, reflection, routine, supportive conversation.
- Optional LLM adapter for OpenAI-compatible chat completions.

Sessions:

- Created with a random UUID; optional `user_name` for a warmer greeting.
- Stored in process memory.
- Idle TTL `30 min` (`CONVERSATION_SESSION_TTL_MIN`), lazily pruned on access/create.
- Dropped on `DELETE /conversation/{session_id}`.
- Not bound to a `user_id`; any authenticated user who knows a session ID can read/delete it.
- Conversation content is not persisted to the database.

### 14.2 Safety behavior

`voice_language.py` detects safety-relevant phrases and assigns a high language score. `conversation/safety.py` returns a calm acknowledgment, a direct safety question, and guidance to contact a trusted person, a mental-health professional, local emergency services, or a crisis helpline. It does not dispatch emergency services and is not a substitute for crisis care.

Limitations:

- Phrase matching can miss indirect, sarcastic, quoted, or culturally specific expressions.
- It can false-positive on discussions about other people or media.
- No clinician is in the loop.
- No location-aware crisis-line lookup.
- The model should not be marketed as a suicide-risk assessment tool.

### 14.3 Optional LLM

If `CONVERSATION_LLM_API_KEY` is configured, conversation messages may be sent to an OpenAI-compatible endpoint (`CONVERSATION_LLM_BASE_URL`, default `https://api.openai.com/v1`; model default `gpt-4o-mini`). The repository does not contain a separate consent screen, PII-redaction layer, data-processing agreement, or retention disclosure for this external call. Without a key, the deterministic offline engine is used.

### 14.4 STT paths

| Path | Provider | Persistence | Notes |
|---|---|---|---|
| Browser SpeechRecognition | Web Speech API | Audio not stored by app | Used by `VoicePanel`; browser/vendor behavior varies. |
| Local browser Whisper | Transformers.js `Xenova/whisper-tiny.en` | In browser memory | Used by `ConversationBot`; assets under `public/vendor` / `public/models`. |
| Backend STT | `none` (default), `local` faster-whisper `tiny.en`, or `openai` Whisper API | Audio processed in memory | 10 MB limit; no provider → 503; provider keys server-side. |

`STT_PROVIDER` defaults to `none`; the backend does not pretend to transcribe when unconfigured. Standalone voice analysis can still use a typed transcript or browser transcription.

### 14.5 Conversation/STT limitations

- Conversation sessions are process-local and not owner-bound.
- The optional LLM path can send sensitive text to a third party without an explicit consent record.
- Browser speech recognition may use a cloud service depending on browser/OS.
- Local Whisper `tiny.en` is English-only and accuracy varies with microphone/noise.
- No STT evaluation (WER), language coverage, or accent/dialect testing.
- No rate limiting on conversation/message or transcription endpoints.

## 15. API Reference

### 15.1 Surface summary

- **43 business routes** under `/api/v1`.
- **48 total ASGI routes**, including `/health`, `/api/v1/openapi.json`, `/docs`, `/redoc`, and `/docs/oauth2-redirect`.
- All business routes require a Bearer token except `/auth/register` and `/auth/login`.
- Error codes are standard FastAPI/Pydantic codes: `400`, `401`, `403`, `404`, `413`, `422`, `500`; not every failure path is wrapped consistently.
- There is no versioned API deprecation policy.

### 15.2 Route table

| # | Method | Path | Access | Notes |
|---:|---|---|---|---|
| 1 | POST | `/api/v1/auth/register` | Public | Creates user; auto-verified; returns access + refresh token. |
| 2 | POST | `/api/v1/auth/login` | Public | Returns access + refresh token; checks `is_active` at login only. |
| 3 | GET | `/api/v1/auth/me` | Authenticated | Current profile. |
| 4 | GET | `/api/v1/users/` | Admin | List users. |
| 5 | PUT | `/api/v1/users/me` | Authenticated | Update own profile. |
| 6 | POST | `/api/v1/users/me/password` | Authenticated | Change own password. |
| 7 | POST | `/api/v1/assessments/` | Authenticated | Create questionnaire/physiological assessment; neutral defaults fill missing fields. |
| 8 | GET | `/api/v1/assessments/` | Owner | List own assessments. |
| 9 | GET | `/api/v1/assessments/{assessment_id}` | Owner | Read own assessment. |
| 10 | GET | `/api/v1/predictions/` | Owner | List own predictions. |
| 11 | GET | `/api/v1/predictions/{prediction_id}` | Owner | Read own prediction plus stored RAG data. |
| 12 | POST | `/api/v1/predictions/` | Owner | Run model + SHAP/LIME. |
| 13 | GET | `/api/v1/explainability/{prediction_id}` | Owner | Persisted explanation. |
| 14 | POST | `/api/v1/rag/` | Authenticated | **IDOR:** prediction lookup is not owner-scoped. |
| 15 | GET | `/api/v1/analytics/user` | Authenticated | Personal dashboard/trends/model metrics. |
| 16 | GET | `/api/v1/analytics/admin` | Admin | System-wide analytics. |
| 17 | GET | `/api/v1/admin/users` | Admin | Admin user list. |
| 18 | GET | `/api/v1/reports/csv` | Owner | CSV export only. |
| 19 | POST | `/api/v1/facial/analyze` | Authenticated | Base64 JPEG; 4 MB max; persists numeric result; calls RAG. |
| 20 | GET | `/api/v1/facial/history` | Owner | Last 50 facial rows. |
| 21 | POST | `/api/v1/tracker/ingest` | Authenticated | **Placeholder; no body; no ingestion.** |
| 22 | POST | `/api/v1/tracker/ingest-with-assessment` | Authenticated | **Placeholder: creates neutral assessment from defaults; no tracker data.** |
| 23 | POST | `/api/v1/voice/analyze` | Authenticated | Acoustic + optional text; no persistence. |
| 24 | POST | `/api/v1/voice/start` | Authenticated | `session_id` + ignored `user_id`; no ownership binding. |
| 25 | POST | `/api/v1/voice/turn` | Authenticated | Query parameters `session_id`, `user_text`; no ownership binding. |
| 26 | GET | `/api/v1/voice/session/{session_id}` | Authenticated | No ownership binding. |
| 27 | GET | `/api/v1/voice/transcribe/status` | Authenticated | Reports STT provider configuration. |
| 28 | POST | `/api/v1/voice/transcribe` | Authenticated | Multipart audio; 10 MB; 503 when no provider. |
| 29 | POST | `/api/v1/conversation/start` | Authenticated | In-memory session; optional display name; no user binding. |
| 30 | POST | `/api/v1/conversation/message` | Authenticated | In-memory; no ownership binding. |
| 31 | GET | `/api/v1/conversation/{session_id}` | Authenticated | No ownership binding. |
| 32 | DELETE | `/api/v1/conversation/{session_id}` | Authenticated | No ownership binding. |
| 33 | POST | `/api/v1/multimodal/assess` | Authenticated | Fuse available modalities; persist result. |
| 34 | GET | `/api/v1/multimodal/` | Owner | List own multimodal records. |
| 35 | GET | `/api/v1/multimodal/{record_id}` | Owner | Reconstructed detail; recommendations/note empty. |
| 36 | POST | `/api/v1/multimodal/sessions` | Authenticated | Create collecting session. |
| 37 | GET | `/api/v1/multimodal/sessions/{session_id}` | Owner | Session state. |
| 38 | POST | `/api/v1/multimodal/sessions/{session_id}/voice` | Owner | Add voice slot. |
| 39 | POST | `/api/v1/multimodal/sessions/{session_id}/face` | Owner | Add face slot. |
| 40 | POST | `/api/v1/multimodal/sessions/{session_id}/questionnaire` | Owner | Attach assessment. |
| 41 | GET | `/api/v1/multimodal/sessions/{session_id}/live` | Owner | Provisional live fusion. |
| 42 | POST | `/api/v1/multimodal/sessions/{session_id}/finalize` | Owner | Persist final result. |
| 43 | DELETE | `/api/v1/multimodal/sessions/{session_id}` | Owner | Cancel session. |

### 15.3 API behavior notes

- `/predictions/` and `/assessments/` use trailing slashes; clients must follow the actual route.
- `/analytics/` is not a route; the user route is `/analytics/user`.
- `/voice/turn` uses query parameters rather than a JSON body.
- `/voice/transcribe` is mounted under `/voice` from a separate router, producing `/voice/transcribe`.
- `/multimodal/sessions` is created with POST and cancelled with DELETE.
- The OpenAPI docs are enabled in all environments.
- There is no global exception-leakage policy; some voice endpoints return `detail=f"...{str(e)}"` to clients.

---

## 16. Security, Privacy, and Compliance Review

### 16.1 Authentication and authorization

| Control | Implemented? | Detail |
|---|---|---|
| Password hashing | Yes | bcrypt, 12 rounds; legacy SHA-256 verification. |
| JWT access token | Yes | HS256, 7 days. |
| Refresh token | Issued, not usable | No refresh endpoint; frontend discards it. |
| Token storage | Weak | `localStorage`; XSS can read it. |
| Token type check | Yes | Requires `type == "access"`. |
| Active-user check on every request | **No** | Deactivated user tokens remain valid until expiry. |
| Role check | Partial | Admin role enforced; clinician role has no dedicated routes. |
| Ownership checks | Partial | Assessments/predictions/explainability/multimodal are owner-scoped; RAG, voice, conversation are not. |
| Password reset | No | |
| Email verification | No | Registration auto-verifies. |
| Login rate limiting/lockout | No | |
| Logout/token revocation | No | |
| Audit trail | No writes | Model exists; local count 0. |

### 16.2 Key vulnerabilities and privacy gaps

| ID | Severity | Finding | Evidence/impact |
|---|---|---|---|
| S-01 | **Critical** | RAG object-level authorization bypass | `/rag` loads any `Prediction` by ID; can reveal stress level and interventions. |
| S-02 | **High/Critical** | PSS content/scoring mismatch | Up to ±12-point total error; can alter model input, multimodal band, and recommendations. |
| S-03 | **High** | No audit logging | Auth, predictions, RAG, and admin actions are not recorded despite documentation. |
| S-04 | **High** | Voice/conversation session IDs not owner-bound | Any authenticated user with a session ID can read/continue/delete it. |
| S-05 | **High** | Default secrets in deployment | `SECRET_KEY` and DB credentials are hard-coded defaults. |
| S-06 | **High** | No consent/retention/data-deletion program | Sensitive psychological, facial, transcript, and query data retained indefinitely. |
| S-07 | **High** | Unsupported clinical/privacy claims | “97% accurate,” “anonymized,” “HIPAA,” “audit” not supported. |
| S-08 | **Medium/High** | Token in `localStorage`; no CSP/security headers | XSS exposure; no defense-in-depth. |
| S-09 | **High** | Inactive users not rechecked | Access tokens remain valid after deactivation. |
| S-10 | **Medium** | No rate limits | Facial uploads, RAG polling, auth, conversation, and transcription can be abused. |
| S-11 | **Medium** | Process-local sessions | Multi-worker/multi-replica deployments lose conversation/voice/multimodal sessions. |
| S-12 | **Medium** | Event-loop blocking | ML/XAI/voice work runs inline in async endpoints. |
| S-13 | **Medium** | Sensitive data at rest unencrypted | SQLite/PostgreSQL store psychological data, transcripts, and query text in plaintext fields. |
| S-14 | **Medium** | External LLM/STT without consent record | Conversation text may be sent to a third party if configured. |
| S-15 | **Medium** | Public docs/OpenAPI | Schema exposure is not necessarily a vulnerability, but should be deliberate. |
| S-16 | **Medium** | No schema migrations | Startup `create_all` and stale `init.sql` create operational risk. |
| S-17 | **Medium** | No license file | README claims MIT; legal reuse status is unclear. |
| S-18 | **Low** | Build hook warnings | Two `react-hooks/exhaustive-deps` warnings; not a security defect. |

### 16.3 Data protection and compliance

- No privacy policy, terms, consent store, retention schedule, data-subject access/export, or account deletion was found.
- The PSS, facial, voice, and conversation features process sensitive mental-health-adjacent data.
- Facial frames are not stored as images, but numeric facial data and RAG query text are stored; multimodal sessions store the voice transcript.
- Password hashes are bcrypt; other sensitive fields are not field-level encrypted.
- No backup/disaster-recovery configuration, key-management service, secret manager, or audit-monitoring integration was found in the repository.
- No HIPAA, GDPR, medical-device, or institutional-review-board certification is evidenced. Do not claim compliance.
- The optional LLM/STT providers introduce third-party processing; a data-processing agreement and consent/notice are needed before production.
- Local development logs may expose errors; avoid logging tokens, audio, transcripts, or raw questionnaire data.

### 16.4 Recommended security fixes

1. Add ownership verification to `/rag` (`prediction.user_id == current_user.id`) and return 404 to avoid ID enumeration.
2. Bind voice and conversation sessions to the authenticated user; reject cross-user access.
3. Write audit events for auth, admin actions, predictions, RAG, facial, and multimodal access; make audit logs append-only and access-controlled.
4. Re-check `is_active` and role on every request; implement logout/token revocation and a refresh-token rotation endpoint.
5. Replace default secrets; require environment-provided secrets with startup validation.
6. Add rate limits and upload quotas; apply per-user and per-IP limits.
7. Add security headers (CSP, HSTS behind TLS termination, frame-ancestors, nosniff) and consider httpOnly cookie storage.
8. Add consent records, privacy notice, retention jobs, user export/deletion, and deletion propagation to logs/backups.
9. Move session state to a shared store (Redis/DB) or constrain deployment to one worker.
10. Offload ML, SHAP/LIME, and voice feature extraction to worker threads/processes; add timeouts.
11. Add automated security tests for IDOR, inactive users, rate limits, and secret configuration.
12. Provide a real license file or remove the MIT claim.

---

## 17. Frontend Application

### 17.1 Pages

| Route | Purpose | Notable behavior/risk |
|---|---|---|
| `/` | Landing/marketing | Claims `97% accurate at spotting stress`; says frames are “anonymized”; says 2.5 s facial interval. |
| `/login` | Login | Stores access token in `localStorage`. |
| `/register` | Registration | No consent/privacy notice. |
| `/dashboard` | Summary dashboard | Includes `VoicePanel`; live data refresh. |
| `/assessment` | PSS + physiology + workload form | PSS item/order mismatch; skipped items default neutral. |
| `/facial` | Live facial scan | 1.5 s capture; no standalone consent checkbox; sends frames. |
| `/predictions` | Latest prediction + XAI + RAG | Calls `/rag` every 30 s; demo fallback if no prediction. |
| `/explainability` | Prediction explanation | “Global” importance is local-derived; demo fallback. |
| `/rag-coping` | Coping protocols | Starts with demo interventions; silently falls back to demo if no result. |
| `/analytics` | Trends/distribution | Real data when available; demo sample only for `isDemo` new accounts. |
| `/conversation` | Companion chat | In-memory session; optional local Whisper; safety responses. |
| `/admin` | Admin overview | Claims audit oversight; no audit endpoints/UI. |
| `/settings` | Profile/password | Password change route exists. |

### 17.2 Components

`frontend/src/components/` contains 11 components:

`ConversationBot`, `GlassCard`, `LimeImpactList`, `MultimodalPanel`, `Navbar`, `RagInterventionCard`, `ShapBarChart`, `Sidebar`, `StatCard`, `StressGauge`, `VoicePanel`.

### 17.3 API client and polling

- Base URL: `NEXT_PUBLIC_API_URL` or `http://localhost:8000/api/v1`.
- Bearer token from `localStorage`; 401 clears the token.
- 30-second timeout.
- `notifyDataUpdated` coordinates refresh across pages.
- `useLiveData` polls at 30 s where used.
- The predictions page's combined `hydrate()` call fetches the prediction and calls `/rag`; each poll creates a new RAG log row.

### 17.4 UI fallbacks and messaging

- `predictions` has a comprehensive `DEMO_RESULT` when no prediction exists; it sets `isDemo` and should be treated as sample data.
- `rag-coping` initializes `DEMO_INTERVENTIONS` and falls back to them on empty/error without a visible “demo” label.
- `analytics` uses demo timeline/pie only when the account has no data; this is **not** a hardcoded “High” bug. Real `stress_distribution` values drive the pie chart.
- `explainability` labels the normalized local drivers as overall importance; this should be relabeled “top drivers for this prediction” or replaced with a true global endpoint.
- `facial` and `VoicePanel` rely on browser permissions; only `MultimodalPanel` has explicit mic/camera consent checkboxes.
- `admin` says “audit oversight” but the page only loads admin analytics and users.

### 17.5 Frontend validation status

- `npx tsc --noEmit`: passed.
- `npm run build`: passed; static generation of 13 app pages plus framework pages.
- Two ESLint warnings:
  - `ConversationBot.tsx:758` missing `stopAudioGraph` dependency.
  - `VoicePanel.tsx:608` missing `micDeviceId` dependency.
- No frontend unit/component/e2e tests and no automated accessibility checks were found.

---

## 18. Verification, Tests, and Reproducibility

### 18.1 Commands run

```bash
# Backend test suite
venv/bin/pytest -q

# Frontend type check
cd frontend && npx tsc --noEmit

# Frontend production build
cd frontend && npm run build
```

### 18.2 Results

| Check | Result |
|---|---|
| Backend tests | **123 passed**, 4 warnings, 21.23 s |
| Python type/runtime | Local Python 3.9.6; tests pass |
| Frontend TypeScript | Clean |
| Frontend production build | Successful; two hook warnings |
| Git working tree | Clean before document creation |
| Application code changes | None |

### 18.3 Test distribution

| Test file | Tests |
|---|---:|
| `tests/backend/test_assessments.py` | 7 |
| `tests/backend/test_audio_pipeline.py` | 10 |
| `tests/backend/test_auth.py` | 7 |
| `tests/backend/test_conversation.py` | 33 |
| `tests/backend/test_facial.py` | 5 |
| `tests/backend/test_multimodal_session.py` | 5 |
| `tests/backend/test_multimodal.py` | 10 |
| `tests/backend/test_rag.py` | 4 |
| `tests/backend/test_security_regression.py` | 5 |
| `tests/backend/test_stress_engine.py` | 9 |
| `tests/backend/test_transcribe.py` | 7 |
| `tests/ml/test_ml_pipeline.py` | 21 |
| **Total** | **123** |

### 18.4 What the tests cover

- Authentication happy paths, admin restrictions, profile/password changes.
- Assessment creation and prediction detail.
- Multimodal scoring, fusion reproducibility, missing modalities, user isolation, session state machine, stale-slot warnings, cancel/finalize errors.
- Facial valid/invalid/empty image behavior, history, auth requirement.
- Voice/audio pipeline and transcription provider behavior.
- Conversation flows and safety behavior.
- ML data generation, feature engineering, preprocessing, trainer selection, metric structure, RAG index/retrieval.

### 18.5 Test gaps

- No frontend tests.
- No IDOR test for `/rag`.
- No voice/conversation cross-user session test.
- No inactive-user-token test.
- No rate-limit or upload-abuse test.
- No PSS content-validity test comparing UI wording to canonical items.
- No test that multimodal questionnaire/fusion bands agree.
- No test that `GET /multimodal/{id}` returns recommendations or a correct `assessment_id`.
- No test for tracker ingestion because it is a stub.
- No calibration, fairness, subgroup, external-dataset, or clinical validation.
- The composite-strain test accepts values up to `2.0`, contradicting its name.
- Tests generally assert current behavior, so passing tests do not prove correctness or validity.

### 18.6 Reproducibility notes

- Random seed `42` is used for data generation, split, and model training.
- XGBoost/scikit-learn/joblib versions affect artifact compatibility and possibly numeric results.
- The checked-in `eval_metrics.json` is authoritative for the persisted artifact; a retrain may not reproduce it bit-for-bit across library versions.
- The preprocessing leakage should be fixed before treating any retrained metric as trustworthy.
- Bootstrap intervals in this document are audit calculations, not app output; preserve the seed/method if citing them.

---

## 19. Research Evidence Map

> This table maps constructs and intervention families to external evidence. It does **not** validate this application. The app's specific formulas, thresholds, implementation quality, and outcomes require separate evaluation.

| Area | What the literature supports | How this app uses it | Key caveats |
|---|---|---|---|
| Perceived stress / PSS-10 | PSS is a widely used self-report measure of perceived stress with substantial psychometric literature [1–4]. | 0–4 items, canonical reverse scoring, four synthetic classes. | Not diagnostic; app UI item order is wrong; synthetic labels are not PSS bands. |
| HRV | HRV reflects autonomic regulation and is associated with stress/health, but is affected by age, medication, posture, activity, and device [5–6]. | One SDNN value is a model feature. | Snapshot SDNN is not a stress diagnosis; no artifact correction or norms. |
| Sleep | Short/poor sleep is associated with stress and mood problems; causality is bidirectional [7]. | Sleep hours/efficiency are features and a deficiency index. | Self-report/device accuracy; no sleep-disorder screening. |
| Physical activity | Regular activity has broad health benefits and guideline support [8]. | Activity minutes are a feature; one coping item is activity-based. | Not a stand-alone stress treatment; medical limitations. |
| CBT | CBT has strong evidence for anxiety/depression [9]. | A brief cognitive-reframing protocol. | The app's four-step card is not full CBT or clinician-delivered therapy. |
| HRV biofeedback / breathing | HRV biofeedback and slow breathing have evidence for autonomic regulation [10]. | Box breathing and cooling protocols. | Breathing exercises can be uncomfortable for some; no screening; not validated as delivered. |
| Behavioral activation | Behavioral activation has evidence for depression [11]. | Low-mood protocol. | Not a depression treatment; no severity screening. |
| Affect labeling | Putting feelings into words can reduce amygdala reactivity in experimental settings [12]. | Body-scan/labeling protocol. | Brief experimental effect; not a crisis intervention. |
| PMR | Progressive muscle relaxation has evidence for anxiety [13]. | Somatic release/relaxation content. | Not tailored; no medical clearance. |
| Micro-breaks | Micro-breaks may improve well-being/performance with small effects [14]. | Pomodoro/micro-rest protocol. | Effect sizes vary; workplace context matters. |
| Digital detox | Evidence is mixed and adherence is difficult [15]. | Screen-time awareness content. | Not a substitute for clinical care. |
| Facial emotion recognition | FER+ models can classify posed/curated facial expressions [22–24]. | FER+ probabilities mapped to hand-set stress priors. | Expression ≠ stress; webcam domain shift; demographic bias; no calibration. |
| Voice stress | Acoustic features and speech under stress are studied [26, 28]. | Hand-weighted acoustic score plus rule-based text score. | No trained model; device/noise/language confounds; jitter/shimmer approximations. |
| Multimodal fusion | Multimodal approaches can outperform single modalities when properly designed and calibrated [27–28]. | Confidence-aware weighted fusion. | Weights/confidences are heuristic; no real-data validation; band inconsistency. |
| XAI | SHAP/LIME explain model behavior, with known instability and fidelity limits [19–21, 35]. | Per-prediction top drivers/rules. | Not causal; class-relative labels; LIME in scaled space; no stability tests. |
| RAG | Retrieval can ground responses in a corpus [29–30]. | TF-IDF retrieval of 12 protocols. | Lexical only; no generation; evidence labels not citations; no outcome evaluation. |
| Calibration / leakage | Calibration and leakage materially affect reported performance [32–34, 36]. | Metrics/artifact inspected. | App reports none of these; leakage exists in training. |
| Wearables | Consumer/wearable stress detection is an active research area with validation challenges [37]. | Tracker fields and tracker endpoints are described. | Tracker is not implemented; no device validation. |
| Speech recognition | Modern ASR can be robust, but small English models are limited [31]. | Optional local/server STT. | No WER evaluation; privacy varies by provider. |

### 19.1 Specific research cautions

- **PSS bands:** the app's four synthetic classes should not be presented as “Low/Moderate/High/Severe PSS.” They are percentile classes of a generated composite.
- **Facial priors:** the valence/arousal rationale is plausible but the specific numeric priors and thresholds are hand-set, not estimated from labeled stress outcomes.
- **Voice:** pitch/energy changes are not specific to stress; they can reflect excitement, illness, fatigue, microphone distance, or language.
- **Fusion:** combining weak, correlated signals can create false confidence; confidence-aware weighting does not fix uncalibrated inputs.
- **XAI:** a compelling chart is not evidence that the model is fair or clinically valid.
- **RAG:** a plausible coping card is not evidence that the user will benefit; recommendations need safety screening and outcome evaluation.

---

## 20. Limitations and Threats to Validity

### 20.1 Measurement validity

- Synthetic labels are circular: the target is generated from features the model receives.
- No real stress ground truth, clinical interview, or validated outcome.
- PSS UI content mismatch.
- Single-item anxiety/sentiment inputs with no psychometric validation.
- Facial/voice mapping from expression/acoustics to stress is heuristic.
- Multimodal bands are inconsistent across components.
- The app's “confidence” values are not calibrated probabilities.

### 20.2 Model validity

- Preprocessing leakage.
- Single random split; no repeated nested CV.
- No external test set.
- No fairness/subgroup analysis.
- No robustness/adversarial testing.
- No calibration before deployment.
- Severe class has only 60 test examples.
- Feature importances reflect synthetic construction.
- Artifact depends on pinned library versions.

### 20.3 Product and workflow validity

- Tracker endpoints are placeholders; no real wearable integration.
- No clinician workflow despite the role.
- No audit trail.
- No consent/retention/deletion program.
- No crisis-service integration.
- No user outcome or usability study.
- Recommendations are generic and may not fit comorbidities, culture, disability, or access needs.

### 20.4 Operational validity

- Blocking ML/XAI/voice work in async handlers.
- Process-local sessions versus multi-worker deployment.
- No migrations.
- No CI.
- No frontend tests.
- Default secrets and permissive operational posture.
- Local ONNX runtime issue shows dependency fragility.

### 20.5 Documentation validity

- Metrics, test counts, table counts, feature counts, facial model/interval, audit, clinician, HIPAA, consent, tracker, and license claims are inconsistent or false.
- The SRS itself contains both 22-dimensional and 25-dimensional feature statements.

---

## 21. Prioritized Recommendations

### P0 — correctness and safety before any pilot

1. **Fix PSS-10 content and scoring.** Use official item wording/order; ensure the stored q1–q10 map to the canonical items; add tests per item; re-score historical records or mark them invalid.
2. **Fix RAG authorization.** Scope prediction lookup to `current_user.id`; add regression tests.
3. **Remove or qualify unsupported claims.** Remove “97% accurate,” “anonymized,” “HIPAA-compliant,” “complete audit,” “clinician workflows,” and “production-ready” unless implemented and validated.
4. **Implement consent/privacy basics.** Privacy notice, facial/voice consent records, retention schedule, deletion/export, and third-party LLM/STT disclosure.
5. **Add audit events.** At minimum auth, admin changes, predictions, RAG, facial, and multimodal access; protect the audit store.
6. **Fix inactive-user and session ownership checks.** Recheck `is_active` on every request; bind voice/conversation sessions to users.

### P1 — measurement and engineering quality

7. **Remove training leakage and re-evaluate.** Split before fitting; use nested CV; report calibration and subgroup metrics.
8. **Run external validation.** Use an independent dataset and a prespecified protocol; do not tune on the test set.
9. **Calibrate facial/voice/fusion scores.** Use labeled outcome data and report reliability; if not possible, label them as heuristic demonstrations.
10. **Unify severity bands.** One documented mapping for questionnaire, voice, facial, and fusion; surface the source of each band.
11. **Fix XAI labels and global/local distinction.** Rename “increases stress” to “supports predicted class,” persist full attribution vectors, and use model global importances or a true global SHAP summary.
12. **Implement or remove tracker.** If retained, define device provenance, units, timestamps, sampling, validation, and storage; otherwise remove the endpoints and UI claims.
13. **Offload blocking work and add timeouts.**
14. **Move sessions to a shared store or enforce single-worker deployment.**
15. **Add rate limits and upload controls.**
16. **Fix security defaults, headers, token storage, refresh, and migrations.**
17. **Add CI, frontend tests, and integration tests for the gaps in §18.5.**

### P2 — product and documentation

18. **Reconcile all docs.** Replace 97/89.3/99.5 with artifact values; correct test count, table count, model/interval, tracker/audit/clinician/HIPAA claims.
19. **Fix README/MIT.** Add a LICENSE or remove the MIT claim; update Next.js badge.
20. **Make report behavior honest.** Implement PDF or rename/remove “PDF” from docstrings/UI.
21. **Label demo data.** Make every demo fallback visibly marked.
22. **Fix build warnings.**
23. **Add a safety/crisis card to RAG and multimodal outputs.**
24. **Add a model card and data card** covering intended use, non-use, training data, metrics, calibration, subgroup performance, and limitations.
25. **Plan a clinical/field evaluation** with IRB/ethics review, preregistration, sample-size justification, and safety monitoring.

---

## 22. Documentation Reconciliation

| Topic | Repository claim | Code-verified state | Action |
|---|---|---|---|
| Maturity | “Enterprise-grade” (README) | No CI, migrations, backups, compliance evidence, audit writes, or production secrets management | Remove or qualify. |
| Model accuracy | 97% (`SYSTEM_ARCHITECTURE_GUIDE.md`); 96–97% in diagram | 86.33% on synthetic holdout | Replace with artifact values and “synthetic only.” |
| Macro F1 | 89.3% (`SYSTEM_ARCHITECTURE_GUIDE.md`) | 84.45% | Replace. |
| ROC-AUC | 99.5% (`SYSTEM_ARCHITECTURE_GUIDE.md`) | 97.43% | Replace. |
| README metrics | 86.3% / 84.5% / 97.4% | Match artifact | Keep, add synthetic/validation caveat. |
| Model name | “GradientBoosting” (`SRS` line 386) | Artifact is `XGBClassifier` | Correct. |
| Tests | 37 (`SYSTEM_ARCHITECTURE_GUIDE.md`) | 123 | Update. |
| Tables | 6 (`SRS`, guide, `init.sql`) | 8 ORM tables; 6 in `init.sql` | Update docs and migration strategy. |
| Feature count | 22-dimensional (`SRS` line 382, `ARCHITECTURE.md`) while same SRS says 25-dimensional | 25 | Remove inconsistency. |
| Derived features | “5 derived” (`SRS`) | 4 | Correct. |
| Facial model | FER2013/48×48 (README), FER2013 CNN (SRS) | FER+ ONNX, 64×64 | Correct naming/input size. |
| Facial interval | 2.5 s (README/SRS) | 1.5 s | Correct. |
| Audit | Complete audit trail (README/ARCHITECTURE/SRS/guide) | No writes; local count 0 | Implement or remove. |
| Clinician | Clinician patient access (README/SRS/ARCHITECTURE) | Role exists; no clinician routes/views | Implement or remove. |
| HIPAA/HTTPS | HIPAA-compliant, HTTPS required (SRS) | No compliance certification; no in-app TLS enforcement | Remove legal/compliance claim. |
| Consent | Required before facial processing (SRS) | Only multimodal checkboxes; standalone pages lack consent | Implement. |
| Sentiment | VADER text sentiment (SRS/ARCHITECTURE) | User-selected slider; free text not analyzed | Correct docs. |
| PSS thresholds | 0.35/0.58/0.78 (SRS/guide) | Percentiles 0.399528065/0.503391556/0.571157497 | Correct. |
| “Video never leaves browser” | README | Frames are transmitted | Correct wording. |
| “Anonymized frames” | README/SRS/landing | Face crops transmitted; numeric data stored | Qualify or remove. |
| Tracker ingestion | `POST /tracker/data`, `GET /tracker/history` (SRS API-011) | Stub `POST /tracker/ingest`, `/tracker/ingest-with-assessment`; no body, history, or telemetry storage | Implement or correct docs. |
| Report | PDF/CSV service | CSV only | Rename or implement PDF. |
| Next.js | 14.2 badge | 14.1.0 | Update. |
| License | MIT | No LICENSE file | Add license or remove claim. |
| Demo accounts | 3 seeded | `seed_data.py`/`init.sql` seed 3; local DB has 4 users | Explain test user/local state. |
| `audit_logs` | “Complete” | Guide’s own table shows 0 | Reconcile. |
| Global XAI | “Overall importance” UI | Local SHAP normalized; demo fallback | Relabel/implement global. |
| `multimodal` archive | Detail returns recommendations/notes | GET returns empty recommendations/empty note | Persist or reconstruct. |

---

## 23. Reproducibility Appendix

### 23.1 Exact verification commands

```bash
# From repository root
venv/bin/pytest -q

# From frontend/
npx tsc --noEmit
npm run build
```

### 23.2 Observed output summary

```text
123 passed, 4 warnings in 21.23s
```

```text
Next.js 14.1.0
✓ Compiled successfully
Linting and checking validity of types ...
./src/components/ConversationBot.tsx
758:6 Warning: React Hook useCallback has a missing dependency: 'stopAudioGraph'
./src/components/VoicePanel.tsx
608:6 Warning: React Hook useCallback has a missing dependency: 'micDeviceId'
✓ Generating static pages (16/16)
```

### 23.3 Local database counts

`stress_ai.db`:

```text
users: 4
stress_assessments: 14
predictions: 10
explainability_logs: 9
rag_coping_logs: 731
audit_logs: 0
facial_analyses: 673
multimodal_assessments: 20
```

`psych_stress.db` (older schema):

```text
users: 2
stress_assessments: 1
predictions: 1
explainability_logs: 1
rag_coping_logs: 1
audit_logs: 0
facial_analyses: table absent
multimodal_assessments: table absent
```

### 23.4 Synthetic data summary

- 3,000 rows, 23 columns.
- Class counts: 450 / 1,500 / 750 / 300.
- Official PSS band counts: 109 Low / 2,752 Moderate / 139 High.
- Label cutoffs: `0.399528065`, `0.503391556`, `0.571157497`.
- Model artifact: XGBoost, 25 features, 5-fold CV macro-F1 0.8246032285.
- Test set: 600 rows; metrics as in §7.

### 23.5 Environment caveat

The local `onnxruntime 1.19.2` installation initially could not import `onnxruntime_pybind11_state`; reinstalling the cached universal2 wheel repaired the local environment. The repository itself was not changed. This dependency fragility should be addressed with pinned, tested platform wheels in CI.

---

## 24. References

1. Cohen, S., Kamarck, T., & Mermelstein, R. (1983). A global measure of perceived stress. *Journal of Health and Social Behavior*, 24(4), 385–396. https://doi.org/10.2307/2136404
2. Cohen, S., & Williamson, G. (1988). Perceived stress in a probability sample of the United States. In S. Spacapan & S. Oskamp (Eds.), *The Social Psychology of Health* (pp. 31–67). Sage. (Standard PSS-10 source.)
3. Carnegie Mellon University. *PSS Scoring*. https://www.cmu.edu/dietrich/psychology/stress-immunity-disease-lab/scales/html/pssscoring.html
4. Lee, E.-H. (2012). Review of the psychometric evidence of the Perceived Stress Scale. *Asian Nursing Research*, 6(4), 121–127. https://doi.org/10.1016/j.anr.2012.08.004
5. Task Force of the European Society of Cardiology and the North American Society of Pacing and Electrophysiology. (1996). Heart rate variability: Standards of measurement, physiological interpretation, and clinical use. *Circulation*, 93(5), 1043–1065. https://doi.org/10.1161/01.CIR.93.5.1043
6. Thayer, J. F., Åhs, F., Fredrikson, M., Sollers, J. J., & Wager, T. D. (2012). A meta-analysis of heart rate variability and neuroimaging studies: Implications for heart rate variability as a marker of stress and health. *Neuroscience & Biobehavioral Reviews*, 36(2), 747–756. https://doi.org/10.1016/j.neubiorev.2011.11.009
7. Irish, L. A., Kline, C. E., Gunn, H. E., Buysse, D. J., & Hall, M. H. (2015). The role of sleep hygiene in promoting public health: A review of empirical evidence. *Sleep Medicine Reviews*, 22, 23–36. https://doi.org/10.1016/j.smrv.2014.10.001
8. Bull, F. C., Al-Ansari, S. S., Biddle, S., Borodulin, K., et al. (2020). World Health Organization 2020 guidelines on physical activity and sedentary behaviour. *British Journal of Sports Medicine*, 54(24), 1451–1462. https://doi.org/10.1136/bjsports-2020-102955
9. Hofmann, S. G., Asnaani, A., Vonk, I. J. J., Sawyer, A. T., & Fang, A. (2012). The efficacy of cognitive behavioral therapy: A review of meta-analyses. *Cognitive Therapy and Research*, 36(5), 427–440. https://doi.org/10.1007/s10608-012-9476-1
10. Lehrer, P. M., & Gevirtz, R. (2014). Heart rate variability biofeedback: How and why does it work? *Frontiers in Psychology*, 5, 756. https://doi.org/10.3389/fpsyg.2014.00756
11. Ekers, D., Webster, L., Van Straten, A., Cuijpers, P., Richards, D., & Gilbody, S. (2014). Behavioural activation for depression: An update of meta-analysis of effectiveness and sub group analysis. *PLoS ONE*, 9(6), e100100. https://doi.org/10.1371/journal.pone.0100100
12. Lieberman, M. D., Eisenberger, N. I., Crockett, M. J., Tom, S. M., Pfeifer, J. H., & Way, B. M. (2007). Putting feelings into words: Affect labeling disrupts amygdala activity in response to affective stimuli. *Psychological Science*, 18(5), 421–428. https://doi.org/10.1111/j.1467-9280.2007.01916.x
13. Conrad, A., & Roth, W. T. (2007). Muscle relaxation therapy for anxiety disorders: It works but how? *Journal of Anxiety Disorders*, 21(3), 243–264. https://doi.org/10.1016/j.janxdis.2006.08.001
14. Albulescu, P., Macsinga, I., Rusu, A., Sulea, C., Bodnaru, A., & Tulbure, B. T. (2022). “Give me a break!” A systematic review and meta-analysis on the efficacy of micro-breaks for increasing well-being and performance. *PLoS ONE*, 17(8), e0272460. https://doi.org/10.1371/journal.pone.0272460
15. Radtke, T., Apel, T., Schenkel, K., Keller, J., & von Lindern, E. (2021). Digital detox: An effective solution in the smartphone era? A systematic literature review. *Mobile Media & Communication*. https://doi.org/10.1177/20501579211028647
16. Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794. https://doi.org/10.1145/2939672.2939785
17. Breiman, L. (2001). Random forests. *Machine Learning*, 45, 5–32. https://doi.org/10.1023/A:1010933404324
18. Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *The Annals of Statistics*, 29(5), 1189–1232. https://doi.org/10.1214/aos/1013203451
19. Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. *arXiv:1705.07874*. https://arxiv.org/abs/1705.07874
20. Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., et al. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2, 56–67. https://doi.org/10.1038/s42256-019-0138-9
21. Ribeiro, M. T., Singh, S., & Guestrin, C. (2016). “Why should I trust you?” Explaining the predictions of any classifier. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 1135–1144. https://doi.org/10.1145/2939672.2939778
22. Goodfellow, I. J., Erhan, D., Carrier, P. L., Courville, A., et al. (2013). Challenges in representation learning: A report on three machine learning contests. *arXiv:1307.0414*. https://arxiv.org/abs/1307.0414
23. Barsoum, E., Zhang, C., Ferrer, C. C., & Zhang, Z. (2016). Training deep networks for facial expression recognition with crowd-sourced label distribution. *Proceedings of the 18th ACM International Conference on Multimodal Interaction*. https://doi.org/10.1145/2993148.2993165
24. Russell, J. A. (1980). A circumplex model of affect. *Journal of Personality and Social Psychology*, 39(6), 1161–1178. https://doi.org/10.1037/h0077714
25. Viola, P., & Jones, M. (2001). Rapid object detection using a boosted cascade of simple features. *Proceedings of the 2001 IEEE Computer Society Conference on Computer Vision and Pattern Recognition*. https://doi.org/10.1109/CVPR.2001.990517
26. Eyben, F., Scherer, K. R., Schuller, B. W., Sundberg, J., et al. (2016). The Geneva Minimalistic Acoustic Parameter Set (GeMAPS) for voice research and affective computing. *IEEE Transactions on Affective Computing*, 7(2), 190–202. https://doi.org/10.1109/TAFFC.2015.2457417
27. Baltrušaitis, T., Ahuja, C., & Morency, L.-P. (2019). Multimodal machine learning: A survey and taxonomy. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 41(2), 423–443. https://doi.org/10.1109/TPAMI.2018.2798607
28. Hansen, J. H. L., & Patil, S. (2007). Speech under stress: Analysis, modeling and recognition. In *Speaker Classification II* (Lecture Notes in Computer Science). https://doi.org/10.1007/978-3-540-74200-5_6
29. Lewis, P., Perez, E., Piktus, A., Petroni, F., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *arXiv:2005.11401*. https://arxiv.org/abs/2005.11401
30. Salton, G., & Buckley, C. (1988). Term-weighting approaches in automatic text retrieval. *Information Processing & Management*, 24(5), 513–523. https://doi.org/10.1016/0306-4573(88)90021-0
31. Radford, A., Kim, J. W., Xu, T., Brockman, G., et al. (2022). Robust speech recognition via large-scale weak supervision. *arXiv:2212.04356*. https://arxiv.org/abs/2212.04356
32. Niculescu-Mizil, A., & Caruana, R. (2005). Predicting good probabilities with supervised learning. *Proceedings of the 22nd International Conference on Machine Learning*. https://doi.org/10.1145/1102351.1102430
33. Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. *arXiv:1706.04599*. https://arxiv.org/abs/1706.04599
34. Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. *ACM Transactions on Knowledge Discovery from Data*, 6(4), 1–21. https://doi.org/10.1145/2382577.2382579
35. Slack, D., Hilgard, S., Jia, E., Singh, S., & Gornet, H. (2020). Fooling LIME and SHAP: Adversarial attacks on post hoc explanation methods. *Proceedings of the AAAI/ACM Conference on AI, Ethics, and Society*. https://doi.org/10.1145/3375627.3375830
36. Chen, R. J., Lu, M. Y., Chen, T. Y., Williamson, D. F. K., & Mahmood, F. (2021). Synthetic data in machine learning for medicine and healthcare. *Nature Biomedical Engineering*, 5, 493–497. https://doi.org/10.1038/s41551-021-00751-8
37. Taskasaplidis, G., Fotiadis, D. I., & Bamidis, P. D. (2024). Review of stress detection methods using wearable sensors. *IEEE Access*. https://doi.org/10.1109/access.2024.3373010
38. ONNX Model Zoo. *Emotion Ferplus 8*. https://huggingface.co/onnxmodelzoo/emotion-ferplus-8 and https://github.com/onnx/models

---

## 25. Appendix: Findings by Severity

### Critical

- PSS UI/content mismatch can change the stress class and recommendations.
- RAG IDOR exposes another user's prediction context.
- Unsupported clinical claims could cause harm or regulatory exposure.

### High

- No audit logging.
- No consent/retention/deletion program.
- Default deployment secrets.
- Voice/conversation session ownership gaps.
- Inactive users remain authorized.
- Synthetic-only validation and preprocessing leakage.
- Privacy claims (“anonymized,” “video never leaves browser”) are inaccurate.
- Tracker/audit/clinician/HIPAA claims are false.
- Multimodal/voice/facial severity bands disagree.

### Medium

- Event-loop blocking.
- Process-local session state vs multi-worker deployment.
- No rate limits.
- localStorage token and missing security headers.
- Stale `init.sql` and no migrations.
- Report/PDF mismatch.
- XAI label and global/local issues.
- RAG log duplication from polling.
- No CI/frontend tests.

### Low

- Two frontend hook warnings.
- Next.js badge/version mismatch.
- README 2.5 s vs 1.5 s.
- No LICENSE file.

---

## 26. Appendix: Suggested Model and Data Cards

### 26.1 Model card outline

- **Model:** XGBoost multiclass classifier, 25 features, 3,000 synthetic rows.
- **Intended use:** demonstration/research prototype of a self-report + physiological stress workflow.
- **Not intended for:** diagnosis, triage, emergency detection, employment/school decisions, insurance, or clinical decision-making.
- **Training data:** synthetic generator, seed 42, class shares 15/50/25/10.
- **Evaluation:** single synthetic 80/20 split; accuracy 86.33%, macro F1 84.45%, ROC-AUC 97.43%; no external validation.
- **Calibration:** not applied; ECE-10 0.0289 on synthetic test only.
- **Subgroups:** not evaluated.
- **Limitations:** circular synthetic labels, leakage, distribution shift, no clinical ground truth.
- **Ethical risks:** false reassurance, stigma, over-reliance, privacy, bias.
- **Monitoring:** none implemented.

### 26.2 Data card outline

- **Source:** synthetic generator; no human subjects.
- **Features:** PSS items, total PSS, HR, HRV, sleep, activity, workload, sentiment, anxiety, engineered features.
- **Labels:** percentile classes of a composite of PSS, HRV, sleep, and anxiety.
- **Sensitive data:** psychological/health-adjacent inputs; local DB stores plaintext questionnaires.
- **Missingness:** neutral defaults, not real missingness.
- **Bias:** no demographic variables; synthetic distributions do not represent any population.
- **Retention:** not defined in the app.
- **License:** PSS instrument licensing must be verified separately.

---

## 27. Appendix: Open Questions

1. What is the intended regulatory status and clinical claim (wellness, screening, research, medical device)?
2. Which PSS license applies to commercial deployment?
3. Will the product support clinicians, and if so, what access-control and audit model is required?
4. What data-retention period and deletion process are required by the target jurisdiction?
5. Will facial/voice data be processed on-device, in the backend, or by a third party?
6. Which deployment topology is intended (single worker vs multi-replica)?
7. Is external LLM/STT processing allowed, and what consent/DPA is required?
8. What real-world outcome will be measured to validate the product?
9. Who reviews safety escalations and crisis-language false positives/negatives?
10. What is the plan for model monitoring, drift, and recalibration after deployment?

---

## 28. Appendix: Change Log for This Dossier

- Inspected repository at commit `43244f3`.
- Verified 43 business API routes and 48 total ASGI routes.
- Counted 8 ORM tables and inspected local SQLite row counts.
- Reproduced 123 passing backend tests.
- Ran TypeScript check and production build.
- Audited PSS scoring and identified the frontend content mismatch.
- Audited facial, voice, multimodal, XAI, RAG, conversation, and STT implementations.
- Calculated supplementary metrics, calibration diagnostics, selective accuracy, and bootstrap intervals from existing artifacts.
- Reconciled README/SRS/architecture claims against code.
- Verified 38 references against Crossref, arXiv, or publisher/model-card pages; citations support background claims, not this application's validation.
- Made no application code changes and no commits.


