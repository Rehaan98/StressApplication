"""
Facial Expression Recognition & Stress Estimation Engine

Pipeline:
1. Decode incoming image frame (JPEG/PNG bytes or numpy BGR array).
2. Detect frontal faces using OpenCV Haar cascades (bundled, zero-download).
3. Crop the largest face, grayscale, resize to 64x64.
4. Classify expression with an AffectNet-trained HSEmotion ONNX model
   (with the bundled FER+ model as an offline fallback) → 8 emotion probabilities.
5. Map emotion probabilities to an experimental expression index. This is not
   a validated measure or diagnosis of psychological stress.

The primary HSEmotion model uses AffectNet-derived weights for in-the-wild
facial expressions. The bundled FER+ ONNX model remains an offline fallback.
Neither model is trained to measure psychological stress.

Designed for real-time, large-scale serving:
- Model & cascade loaded once as a singleton (thread-safe ONNX session).
- Inference runs off the event loop (backend uses asyncio.to_thread).
- Input frames are downsampled to max 640px to bound inference cost.
- Stateless: every call is independent → horizontally scalable behind N uvicorn workers.
"""

import os
import time
from typing import Dict, Any, Optional, List, Tuple

import numpy as np

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:  # pragma: no cover
    cv2 = None
    CV2_AVAILABLE = False

try:
    import onnxruntime as ort
    ONNX_AVAILABLE = True
except ImportError:  # pragma: no cover
    ort = None
    ONNX_AVAILABLE = False

# FER+ (FER2013 extended) label order used by the fallback model.
EMOTION_LABELS: List[str] = [
    "neutral", "happiness", "surprise", "sadness", "anger", "disgust", "fear", "contempt"
]
HSEMOTION_LABELS: List[str] = [
    "anger", "contempt", "disgust", "fear", "happiness", "neutral", "sadness", "surprise"
]

# Illustrative emotion-to-expression-index weights (0–100 scale). These values
# are not trained or validated against a stress ground-truth dataset.
EMOTION_STRESS_MAP: Dict[str, float] = {
    "happiness": 8.0,
    "neutral": 30.0,
    "surprise": 48.0,
    "contempt": 56.0,
    "sadness": 66.0,
    "fear": 75.0,
    "disgust": 81.0,
    "anger": 88.0,
}

STRESS_LEVELS: List[Tuple[str, float]] = [
    ("Severe", 80.0),
    ("High", 60.0),
    ("Moderate", 35.0),
    ("Low", 0.0),
]

_MODEL_URL = (
    "https://github.com/onnx/models/raw/main/validated/vision/body_analysis/"
    "emotion_ferplus/model/emotion-ferplus-8.onnx"
)

_MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
_MODEL_PATH = os.path.join(_MODELS_DIR, "emotion_ferplus.onnx")
_HSEMOTION_CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "stressai", "facial")
_HSEMOTION_MODEL_PATH = os.path.join(_HSEMOTION_CACHE_DIR, "enet_b0_8_best_afew.onnx")
_HSEMOTION_MODEL_URL = (
    "https://github.com/HSE-asavchenko/face-emotion-recognition/blob/main/"
    "models/affectnet_emotions/onnx/enet_b0_8_best_afew.onnx?raw=true"
)


def stress_level_for_score(score: float) -> str:
    for label, threshold in STRESS_LEVELS:
        if score >= threshold:
            return label
    return "Low"


class FacialStressAnalyzer:
    """
    Thread-safe, singleton-friendly facial expression stress analyzer.

    Usage:
        analyzer = FacialStressAnalyzer()
        result = analyzer.analyze_image(image_bytes)
        result = analyzer.analyze_frame(numpy_bgr_frame)
    """

    _instance: Optional["FacialStressAnalyzer"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, model_path: str = _MODEL_PATH, download_if_missing: bool = True):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self.model_path = model_path
        self.session: Optional[Any] = None
        self.hsemotion_session: Optional[Any] = None
        self.hsemotion_input_name = "input"
        self.model_name = "unavailable"
        self.face_cascade: Optional[Any] = None
        self.is_loaded = False
        self.is_cnn = False
        self._load(download_if_missing)

    # ------------------------------------------------------------------ #
    # Loading
    # ------------------------------------------------------------------ #
    def _load(self, download_if_missing: bool) -> None:
        if not CV2_AVAILABLE:
            return
        bundled = os.path.join(_MODELS_DIR, "haarcascade_frontalface_default.xml")
        cv_data = os.path.join(
            os.path.dirname(cv2.__file__), "data", "haarcascade_frontalface_default.xml"
        )
        cascade_path = bundled if os.path.exists(bundled) else cv_data
        if os.path.exists(cascade_path):
            self.face_cascade = cv2.CascadeClassifier(cascade_path)

        if ONNX_AVAILABLE:
            hsemotion_path = _HSEMOTION_MODEL_PATH
            if not os.path.exists(hsemotion_path) and download_if_missing:
                hsemotion_path = self.download_hsemotion_model() or ""
            if hsemotion_path and os.path.exists(hsemotion_path):
                try:
                    self.hsemotion_session = ort.InferenceSession(
                        hsemotion_path, providers=["CPUExecutionProvider"]
                    )
                    self.hsemotion_input_name = self.hsemotion_session.get_inputs()[0].name
                    self.model_name = "hsemotion-enet-b0-affectnet"
                    self.is_cnn = True
                except Exception as exc:  # pragma: no cover
                    print(f"[FacialStressAnalyzer] HSEmotion ONNX load failed ({exc}); trying FER+ fallback.")
                    self.hsemotion_session = None

            # Keep the bundled FER+ model as a reliable offline fallback.
            if self.hsemotion_session is None:
                if not os.path.exists(self.model_path) and download_if_missing:
                    self._download_model()
                if os.path.exists(self.model_path):
                    try:
                        self.session = ort.InferenceSession(
                            self.model_path, providers=["CPUExecutionProvider"]
                        )
                        self.model_name = "ferplus-fer2013"
                        self.is_cnn = True
                    except Exception as exc:  # pragma: no cover
                        print(f"[FacialStressAnalyzer] FER+ ONNX load failed ({exc}).")
                        self.session = None

        self.is_loaded = True

    @staticmethod
    def download_hsemotion_model() -> Optional[str]:
        """Download the AffectNet-trained HSEmotion ONNX model into the user cache."""
        import urllib.request

        os.makedirs(_HSEMOTION_CACHE_DIR, exist_ok=True)
        if os.path.exists(_HSEMOTION_MODEL_PATH) and os.path.getsize(_HSEMOTION_MODEL_PATH) > 1_000_000:
            return _HSEMOTION_MODEL_PATH

        partial_path = _HSEMOTION_MODEL_PATH + ".download"
        try:
            print("[FacialStressAnalyzer] Downloading AffectNet HSEmotion model...")
            with urllib.request.urlopen(_HSEMOTION_MODEL_URL, timeout=20) as response:
                with open(partial_path, "wb") as output:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
            if os.path.getsize(partial_path) <= 1_000_000:
                raise ValueError("Downloaded HSEmotion model is unexpectedly small.")
            os.replace(partial_path, _HSEMOTION_MODEL_PATH)
            return _HSEMOTION_MODEL_PATH
        except Exception as exc:  # pragma: no cover - offline startup uses FER+ fallback
            print(f"[FacialStressAnalyzer] HSEmotion download failed ({exc}); using FER+ fallback.")
            try:
                if os.path.exists(partial_path):
                    os.remove(partial_path)
            except OSError:
                pass
            return None

    @staticmethod
    def download_model() -> Optional[str]:
        """Fetch the FER2013-trained ONNX model (idempotent, resumable)."""
        import urllib.request

        os.makedirs(_MODELS_DIR, exist_ok=True)
        if os.path.exists(_MODEL_PATH) and os.path.getsize(_MODEL_PATH) > 1_000_000:
            return _MODEL_PATH
        try:
            print(f"[FacialStressAnalyzer] Downloading FER2013 emotion model ({_MODEL_URL})...")
            urllib.request.urlretrieve(_MODEL_URL, _MODEL_PATH)
            print(f"[FacialStressAnalyzer] Model saved to {_MODEL_PATH}")
            return _MODEL_PATH
        except Exception as exc:  # pragma: no cover
            print(f"[FacialStressAnalyzer] Model download failed: {exc}")
            return None

    def _download_model(self) -> None:
        path = self.download_model()
        if path and self.session is None and ONNX_AVAILABLE:
            self.session = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
            self.is_cnn = True

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def analyze_image(
        self, image_bytes: bytes, max_size: int = 640
    ) -> Dict[str, Any]:
        """Analyze an encoded image (JPEG/PNG bytes)."""
        started = time.perf_counter()
        if not CV2_AVAILABLE:
            return self._unavailable("opencv not installed")

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return {"error": "Could not decode image", "face_detected": False}

        result = self.analyze_frame(frame, max_size=max_size)
        result["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
        return result

    def analyze_frame(self, frame_bgr: np.ndarray, max_size: int = 640) -> Dict[str, Any]:
        """Analyze an in-memory BGR frame (as delivered by OpenCV/webcam)."""
        started = time.perf_counter()
        base = {
            "face_detected": False,
            "num_faces": 0,
            "dominant_emotion": None,
            "emotion_probabilities": {},
            "stress_score": 50.0,
            "stress_level": "Moderate",
            "face_box": None,
            "model": self.model_name,
            "processing_ms": 0.0,
        }
        if not CV2_AVAILABLE:
            base["error"] = "opencv not installed"
            return base

        frame = self._downscale(frame_bgr, max_size)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray_for_detection = cv2.equalizeHist(gray)

        if self.face_cascade is None:
            base["error"] = "face cascade unavailable"
            return base

        faces = self.face_cascade.detectMultiScale(
            gray_for_detection, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48)
        )
        if len(faces) == 0:
            base["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
            return base

        faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
        base["face_detected"] = True
        base["num_faces"] = int(len(faces))
        x, y, w, h = faces[0]
        base["face_box"] = [int(x), int(y), int(w), int(h)]

        labels = EMOTION_LABELS
        if self.hsemotion_session is not None:
            labels = HSEMOTION_LABELS
            probs = self._hsemotion_emotions(frame, x, y, w, h)
        elif self.session is not None:
            # Preserve original grayscale pixels for FER+; histogram equalizing
            # the classifier input can shift its output distribution.
            probs = self._cnn_emotions(gray, x, y, w, h)
        else:
            probs = None

        if probs is None or len(probs) != len(labels):
            base["error"] = "The facial-expression model could not analyze this frame."
            base["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
            return base

        base["emotion_probabilities"] = {
            k: round(float(v), 4) for k, v in zip(labels, probs)
        }
        idx = int(np.argmax(probs))
        base["dominant_emotion"] = labels[idx]
        base["stress_score"] = round(
            float(np.sum(np.array(probs) * np.array([EMOTION_STRESS_MAP[label] for label in labels]))),
            1,
        )
        base["stress_level"] = stress_level_for_score(base["stress_score"])
        base["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
        return base

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #
    def _hsemotion_emotions(
        self, frame_bgr: np.ndarray, x: int, y: int, w: int, h: int, margin: float = 0.15
    ) -> Optional[np.ndarray]:
        """Run the AffectNet-trained HSEmotion classifier on a color face crop."""
        try:
            pad_x, pad_y = int(w * margin), int(h * margin)
            x0, y0 = max(x - pad_x, 0), max(y - pad_y, 0)
            x1 = min(x + w + pad_x, frame_bgr.shape[1])
            y1 = min(y + h + pad_y, frame_bgr.shape[0])
            face = frame_bgr[y0:y1, x0:x1]
            face = cv2.resize(face, (224, 224), interpolation=cv2.INTER_LINEAR)
            face = face.astype(np.float32) / 255.0
            mean = np.asarray([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.asarray([0.229, 0.224, 0.225], dtype=np.float32)
            face = (face - mean) / std
            tensor = face.transpose(2, 0, 1)[np.newaxis, ...].astype(np.float32)
            output = self.hsemotion_session.run(
                None, {self.hsemotion_input_name: tensor}
            )[0][0]
            return self._softmax(np.asarray(output, dtype=np.float32)[:len(HSEMOTION_LABELS)])
        except Exception as exc:  # pragma: no cover - model/runtime dependent
            print(f"[FacialStressAnalyzer] HSEmotion inference failed: {exc}")
            return None

    @staticmethod
    def _downscale(frame: np.ndarray, max_size: int) -> np.ndarray:
        h, w = frame.shape[:2]
        scale = max_size / max(h, w)
        if scale < 1.0:
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        return frame

    def _cnn_emotions(self, gray: np.ndarray, x: int, y: int, w: int, h: int, margin: float = 0.15) -> Optional[np.ndarray]:
        try:
            # Include a margin of context around the face: FER models are
            # trained on face boxes that extend past the tight crop.
            pad_x, pad_y = int(w * margin), int(h * margin)
            x0, y0 = max(x - pad_x, 0), max(y - pad_y, 0)
            x1 = min(x + w + pad_x, gray.shape[1])
            y1 = min(y + h + pad_y, gray.shape[0])
            face = gray[y0:y1, x0:x1]
            face = cv2.resize(face, (64, 64), interpolation=cv2.INTER_AREA)
            # IMPORTANT: this model was trained on raw 0-255 float input.
            # Normalizing to [0,1] / [-1,1] breaks it — it collapses to a
            # constant "neutral" output for every input (verified against
            # original FER2013 training images).
            inp = face.astype(np.float32).reshape(1, 1, 64, 64)
            out = self.session.run(None, {"Input3": inp})[0]  # type: ignore[union-attr]
            probs = self._softmax(out[0])
            return probs
        except Exception as exc:  # pragma: no cover
            print(f"[FacialStressAnalyzer] CNN inference failed: {exc}")
            return None

    @staticmethod
    def _softmax(logits: np.ndarray) -> np.ndarray:
        logits = logits - np.max(logits)
        exp = np.exp(logits)
        return exp / exp.sum()

    @staticmethod
    def _unavailable(reason: str) -> Dict[str, Any]:
        return {
            "error": reason,
            "face_detected": False,
            "num_faces": 0,
            "dominant_emotion": None,
            "emotion_probabilities": {},
            "stress_score": 50.0,
            "stress_level": "Moderate",
            "face_box": None,
            "model": "unavailable",
            "processing_ms": 0.0,
        }
