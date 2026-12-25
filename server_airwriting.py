"""
Serveur Air Writing — Virtual Whiteboard
Port 8001 — WebSocket temps réel pour détection main/doigt
Stratégie double :
  1. MediaPipe Tasks API (≥ 0.10) — HandLandmarker en mode VIDEO
  2. Fallback → mediapipe.solutions.hands (ancienne API)

Gestes :
  - Index seul levé         → gesture = "hover"  (déplacement sans tracé)
  - Index + Majeur levés    → gesture = "draw"   (tracé actif)
  - Poing / tous baissés    → gesture = "erase"  (effacer)
  - Autre                   → gesture = "idle"

Modèle Tasks API requis : hand_landmarker.task
  Téléchargement : https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
"""

import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import asyncio
import json
import time
import base64
import threading
from typing import Optional, List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

# ═══════════════════════════════════════════════════════════════════
#  IMPORTS VISION — double stratégie avec fallback
# ═══════════════════════════════════════════════════════════════════

HAS_CV      = False
USE_TASKS   = False   # True  → Tasks API (≥ 0.10)
USE_LEGACY  = False   # True  → solutions.hands  (ancienne API)
_import_err = ""

try:
    import cv2 as cv
    import numpy as np
    HAS_CV = True
except ImportError as e:
    _import_err = f"OpenCV manquant : {e}"

if HAS_CV:
    # ── Tentative 1 : Tasks API ────────────────────────────────────
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as _mp_python
        from mediapipe.tasks.python import vision as _mp_vision
        # Vérification que les classes nécessaires sont présentes
        _HandLandmarker        = _mp_vision.HandLandmarker
        _HandLandmarkerOptions = _mp_vision.HandLandmarkerOptions
        _RunningMode           = _mp_vision.RunningMode
        _BaseOptions           = _mp_python.BaseOptions
        USE_TASKS = True
    except (ImportError, AttributeError) as e:
        _import_err = f"Tasks API indisponible ({e})"

    if not USE_TASKS:
        # ── Tentative 2 : ancienne API solutions.hands ─────────────
        try:
            import mediapipe as mp
            _mp_hands = mp.solutions.hands
            _mp_draw  = mp.solutions.drawing_utils
            USE_LEGACY = True
        except (ImportError, AttributeError) as e:
            _import_err += f" | solutions.hands indisponible ({e})"

# Chemin du modèle Tasks
MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task"
)

# ═══════════════════════════════════════════════════════════════════
#  ÉTAT GLOBAL
# ═══════════════════════════════════════════════════════════════════

class AirState:
    def __init__(self):
        self.running:    bool  = False
        self.camera_ok:  bool  = False
        self.gesture:    str   = "idle"   # idle | hover | draw | erase
        self.pen_down:   bool  = False
        self.x:          float = 0.0      # coordonnée normalisée 0–1
        self.y:          float = 0.0
        self.ws_clients: list  = []
        self.cap               = None
        self.frame_b64:  str   = ""       # miniature JPEG en base64
        self._lock             = threading.Lock()

air = AirState()

# ═══════════════════════════════════════════════════════════════════
#  HELPERS — connexions du squelette main
# ═══════════════════════════════════════════════════════════════════

_HAND_CONNECTIONS = [
    (0, 1),  (1, 2),  (2, 3),  (3, 4),        # pouce
    (0, 5),  (5, 6),  (6, 7),  (7, 8),         # index
    (0, 9),  (9, 10), (10,11), (11,12),         # majeur
    (0,13), (13,14), (14,15), (15,16),          # annulaire
    (0,17), (17,18), (18,19), (19,20),          # auriculaire
    (5, 9),  (9,13), (13,17),                   # paume
]


def _fingers_up_tasks(landmarks) -> List[bool]:
    """
    landmarks : liste de NormalizedLandmark (Tasks API).
    Retourne [index_up, majeur_up, annulaire_up, auriculaire_up].
    """
    tips = [8, 12, 16, 20]
    pips = [6, 10, 14, 18]
    return [landmarks[t].y < landmarks[p].y for t, p in zip(tips, pips)]


def _fingers_up_legacy(hand_lm) -> List[bool]:
    """
    hand_lm : HandLandmark de l'ancienne API (solutions.hands).
    Retourne [index_up, majeur_up, annulaire_up, auriculaire_up].
    """
    tips = [8, 12, 16, 20]
    pips = [6, 10, 14, 18]
    lm = hand_lm.landmark
    return [lm[t].y < lm[p].y for t, p in zip(tips, pips)]


def detect_gesture(up: List[bool]) -> str:
    """
    up = [index, majeur, annulaire, auriculaire]
    Retourne : 'draw' | 'hover' | 'erase' | 'idle'
    """
    idx, mid, ring, pinky = up
    if idx and mid and not ring and not pinky:
        return "draw"
    if idx and not mid:
        return "hover"
    if not any(up):
        return "erase"
    return "idle"


def draw_hand_cv(frame, pts: List[tuple]):
    """Dessine le squelette de la main (liste de (x_px, y_px))."""
    for a, b in _HAND_CONNECTIONS:
        cv.line(frame, pts[a], pts[b], (80, 200, 120), 2, cv.LINE_AA)
    for pt in pts:
        cv.circle(frame, pt, 4, (255, 255, 255), -1, cv.LINE_AA)
        cv.circle(frame, pt, 4, (50, 160, 90),    1, cv.LINE_AA)


# ═══════════════════════════════════════════════════════════════════
#  BOUCLE CAMÉRA — Tasks API (mode VIDEO avec timestamp)
# ═══════════════════════════════════════════════════════════════════

def _camera_loop_tasks(loop: asyncio.AbstractEventLoop):
    """Thread caméra utilisant la MediaPipe Tasks API (mode VIDEO)."""

    # Vérification du modèle
    if not os.path.isfile(MODEL_PATH):
        print(f"⚠  Modèle introuvable : {MODEL_PATH}")
        print("   Téléchargez-le depuis :")
        print("   https://storage.googleapis.com/mediapipe-models/"
              "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task")
        air.camera_ok = False
        return

    # Créer le HandLandmarker en mode VIDEO (supporte les timestamps)
    base_options = _BaseOptions(model_asset_path=MODEL_PATH)
    options = _HandLandmarkerOptions(
        base_options=base_options,
        running_mode=_RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.5,
    )

    try:
        detector = _HandLandmarker.create_from_options(options)
    except Exception as e:
        print(f"⚠  Impossible de créer HandLandmarker : {e}")
        air.camera_ok = False
        return

    # Ouvrir la caméra
    cap = cv.VideoCapture(0, cv.CAP_DSHOW)   # CAP_DSHOW plus fiable sur Windows
    if not cap.isOpened():
        cap = cv.VideoCapture(0)             # fallback sans backend
    if not cap.isOpened():
        print("⚠  Impossible d'ouvrir la caméra (index 0).")
        air.camera_ok = False
        detector.close()
        return

    cap.set(cv.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv.CAP_PROP_FPS, 30)

    air.camera_ok = True
    air.cap = cap
    THUMB_SIZE = (160, 120)
    start_ms   = int(time.time() * 1000)

    print("✔  Caméra ouverte — Tasks API (mode VIDEO) actif")

    while air.running:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        frame = cv.flip(frame, 1)
        h, w  = frame.shape[:2]

        # Convertir BGR → RGB
        rgb      = cv.cvtColor(frame, cv.COLOR_BGR2RGB)
        ts_ms    = int(time.time() * 1000) - start_ms

        try:
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result   = detector.detect_for_video(mp_image, ts_ms)
        except Exception as e:
            print(f"⚠  Erreur détection : {e}")
            time.sleep(0.033)
            continue

        gesture  = "idle"
        pen_down = False
        nx, ny   = air.x, air.y

        if result.hand_landmarks:
            lm = result.hand_landmarks[0]   # première main

            nx = lm[8].x
            ny = lm[8].y

            up       = _fingers_up_tasks(lm)
            gesture  = detect_gesture(up)
            pen_down = (gesture == "draw")

            pts = [(int(l.x * w), int(l.y * h)) for l in lm]
            draw_hand_cv(frame, pts)

            cx, cy = int(nx * w), int(ny * h)
            color  = (0, 255, 0) if pen_down else (255, 165, 0)
            cv.circle(frame, (cx, cy), 14, color, 3, cv.LINE_AA)

            label_map = {"draw": "TRACE", "hover": "DEPL.", "erase": "EFFACE", "idle": "IDLE"}
            cv.putText(frame, label_map.get(gesture, gesture),
                       (10, 30), cv.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv.LINE_AA)

        # Miniature base64
        thumb = cv.resize(frame, THUMB_SIZE)
        _, buf = cv.imencode('.jpg', thumb, [cv.IMWRITE_JPEG_QUALITY, 60])
        b64   = base64.b64encode(buf).decode('utf-8')

        with air._lock:
            air.gesture   = gesture
            air.pen_down  = pen_down
            air.x         = nx
            air.y         = ny
            air.frame_b64 = b64

        data = {
            "type":     "point",
            "x":        round(nx, 4),
            "y":        round(ny, 4),
            "pen_down": pen_down,
            "gesture":  gesture,
            "frame":    b64,
        }
        asyncio.run_coroutine_threadsafe(_broadcast(data), loop)

        time.sleep(0.033)   # ~30 fps

    cap.release()
    detector.close()
    air.camera_ok = False
    air.running   = False
    print("■  Caméra fermée (Tasks API).")


# ═══════════════════════════════════════════════════════════════════
#  BOUCLE CAMÉRA — ancienne API solutions.hands (fallback)
# ═══════════════════════════════════════════════════════════════════

def _camera_loop_legacy(loop: asyncio.AbstractEventLoop):
    """Thread caméra utilisant l'ancienne mediapipe.solutions.hands."""

    hands = _mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    )

    cap = cv.VideoCapture(0, cv.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv.VideoCapture(0)
    if not cap.isOpened():
        print("⚠  Impossible d'ouvrir la caméra (index 0).")
        air.camera_ok = False
        hands.close()
        return

    cap.set(cv.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv.CAP_PROP_FPS, 30)

    air.camera_ok = True
    air.cap = cap
    THUMB_SIZE = (160, 120)

    print("✔  Caméra ouverte — solutions.hands (legacy) actif")

    while air.running:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        frame = cv.flip(frame, 1)
        h, w  = frame.shape[:2]

        rgb    = cv.cvtColor(frame, cv.COLOR_BGR2RGB)
        result = hands.process(rgb)

        gesture  = "idle"
        pen_down = False
        nx, ny   = air.x, air.y

        if result.multi_hand_landmarks:
            hand_lm = result.multi_hand_landmarks[0]
            lm      = hand_lm.landmark

            nx = lm[8].x
            ny = lm[8].y

            up       = _fingers_up_legacy(hand_lm)
            gesture  = detect_gesture(up)
            pen_down = (gesture == "draw")

            # Dessiner le squelette via mp.solutions
            _mp_draw.draw_landmarks(frame, hand_lm, _mp_hands.HAND_CONNECTIONS)

            cx, cy = int(nx * w), int(ny * h)
            color  = (0, 255, 0) if pen_down else (255, 165, 0)
            cv.circle(frame, (cx, cy), 14, color, 3, cv.LINE_AA)

            label_map = {"draw": "TRACE", "hover": "DEPL.", "erase": "EFFACE", "idle": "IDLE"}
            cv.putText(frame, label_map.get(gesture, gesture),
                       (10, 30), cv.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv.LINE_AA)

        # Miniature base64
        thumb = cv.resize(frame, THUMB_SIZE)
        _, buf = cv.imencode('.jpg', thumb, [cv.IMWRITE_JPEG_QUALITY, 60])
        b64   = base64.b64encode(buf).decode('utf-8')

        with air._lock:
            air.gesture   = gesture
            air.pen_down  = pen_down
            air.x         = nx
            air.y         = ny
            air.frame_b64 = b64

        data = {
            "type":     "point",
            "x":        round(nx, 4),
            "y":        round(ny, 4),
            "pen_down": pen_down,
            "gesture":  gesture,
            "frame":    b64,
        }
        asyncio.run_coroutine_threadsafe(_broadcast(data), loop)

        time.sleep(0.033)

    cap.release()
    hands.close()
    air.camera_ok = False
    air.running   = False
    print("■  Caméra fermée (legacy).")


# ═══════════════════════════════════════════════════════════════════
#  SÉLECTEUR de boucle
# ═══════════════════════════════════════════════════════════════════

def _camera_loop(loop: asyncio.AbstractEventLoop):
    """Choisit automatiquement Tasks API ou legacy selon disponibilité."""
    if USE_TASKS and os.path.isfile(MODEL_PATH):
        _camera_loop_tasks(loop)
    elif USE_LEGACY:
        _camera_loop_legacy(loop)
    else:
        print("⚠  Aucun backend MediaPipe disponible.")
        air.camera_ok = False
        air.running   = False


# ═══════════════════════════════════════════════════════════════════
#  BROADCAST WebSocket
# ═══════════════════════════════════════════════════════════════════

async def _broadcast(data: dict):
    dead = []
    for ws in list(air.ws_clients):
        try:
            await ws.send_text(json.dumps(data))
        except Exception:
            dead.append(ws)
    for ws in dead:
        if ws in air.ws_clients:
            air.ws_clients.remove(ws)


# ═══════════════════════════════════════════════════════════════════
#  FASTAPI APPLICATION
# ═══════════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    air.running = False   # nettoyage à l'arrêt du serveur

app = FastAPI(title="Air Writing Server", version="3.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ──────────────────────────────────────────────────────────

@app.get("/status")
def get_status():
    model_ok = os.path.isfile(MODEL_PATH)
    backend  = "tasks" if USE_TASKS else ("legacy" if USE_LEGACY else "none")
    return {
        "has_cv":    HAS_CV,
        "use_tasks": USE_TASKS,
        "use_legacy": USE_LEGACY,
        "backend":   backend,
        "model_ok":  model_ok,
        "running":   air.running,
        "camera_ok": air.camera_ok,
        "gesture":   air.gesture,
        "x":         round(air.x, 4),
        "y":         round(air.y, 4),
        "clients":   len(air.ws_clients),
        "import_err": _import_err if not (USE_TASKS or USE_LEGACY) else "",
    }


def _can_start() -> Optional[str]:
    """Retourne un message d'erreur si on ne peut pas démarrer, None sinon."""
    if not HAS_CV:
        return "opencv-python non installé. Lancez : pip install opencv-python"
    if not USE_TASKS and not USE_LEGACY:
        return f"mediapipe non disponible. {_import_err}. Lancez : pip install mediapipe"
    if USE_TASKS and not os.path.isfile(MODEL_PATH):
        return (
            f"Modèle HandLandmarker introuvable ({MODEL_PATH}). "
            "Téléchargez-le depuis : https://storage.googleapis.com/mediapipe-models/"
            "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
        )
    return None


@app.post("/start")
async def start_capture():
    if air.running:
        return {"status": "already_running"}
    err = _can_start()
    if err:
        return {"status": "error", "detail": err}

    air.running = True
    loop = asyncio.get_running_loop()   # ✅ Python 3.10+ safe
    t = threading.Thread(target=_camera_loop, args=(loop,), daemon=True)
    t.start()
    backend = "tasks" if (USE_TASKS and os.path.isfile(MODEL_PATH)) else "legacy"
    return {"status": "started", "backend": backend}


@app.post("/stop")
async def stop_capture():
    air.running = False
    return {"status": "stopped"}


@app.websocket("/ws/airwriting")
async def ws_airwriting(ws: WebSocket):
    await ws.accept()
    air.ws_clients.append(ws)

    model_ok = os.path.isfile(MODEL_PATH)
    backend  = "tasks" if USE_TASKS else ("legacy" if USE_LEGACY else "none")

    # État initial
    await ws.send_text(json.dumps({
        "type":       "status",
        "has_cv":     HAS_CV,
        "use_tasks":  USE_TASKS,
        "use_legacy": USE_LEGACY,
        "backend":    backend,
        "model_ok":   model_ok,
        "running":    air.running,
        "camera_ok":  air.camera_ok,
    }))

    try:
        while True:
            try:
                msg  = await asyncio.wait_for(ws.receive_text(), timeout=5.0)
                data = json.loads(msg)

                if data.get("cmd") == "start":
                    if not air.running:
                        err = _can_start()
                        if err:
                            await ws.send_text(json.dumps({"type": "error", "detail": err}))
                        else:
                            air.running = True
                            loop = asyncio.get_running_loop()   # ✅ Python 3.10+ safe
                            t = threading.Thread(
                                target=_camera_loop, args=(loop,), daemon=True
                            )
                            t.start()
                    await ws.send_text(json.dumps({
                        "type":    "status",
                        "running": air.running,
                        "backend": backend,
                    }))

                elif data.get("cmd") == "stop":
                    air.running = False
                    await ws.send_text(json.dumps({"type": "status", "running": False}))

                elif data.get("cmd") == "ping":
                    await ws.send_text(json.dumps({"type": "pong"}))

            except asyncio.TimeoutError:
                try:
                    await ws.send_text(json.dumps({"type": "ping"}))
                except Exception:
                    break

    except WebSocketDisconnect:
        pass
    finally:
        if ws in air.ws_clients:
            air.ws_clients.remove(ws)


# ═══════════════════════════════════════════════════════════════════
#  LANCEMENT DIRECT
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn

    print("=" * 62)
    print("  AIR WRITING SERVER — Virtual Whiteboard  v3.0")
    print("  http://localhost:8001")
    print("  WebSocket : ws://localhost:8001/ws/airwriting")
    print("=" * 62)

    if not HAS_CV:
        print("✗  OpenCV manquant → pip install opencv-python")
    elif USE_TASKS:
        print("✔  Backend : MediaPipe Tasks API (HandLandmarker, mode VIDEO)")
        if os.path.isfile(MODEL_PATH):
            print(f"✔  Modèle  : {os.path.basename(MODEL_PATH)}")
        else:
            print(f"✗  Modèle introuvable : {MODEL_PATH}")
            print("   Téléchargement :")
            print("   https://storage.googleapis.com/mediapipe-models/"
                  "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task")
    elif USE_LEGACY:
        print("✔  Backend : mediapipe.solutions.hands (legacy fallback)")
        print("   ℹ  Installez mediapipe ≥ 0.10 pour la Tasks API.")
    else:
        print("✗  MediaPipe introuvable → pip install mediapipe")
        if _import_err:
            print(f"   Détail : {_import_err}")

    print("=" * 62)
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")
