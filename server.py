"""
Serveur FastAPI — Traceur 3 Axes v3
Firmware GRBL-like : G-code direct, arc G2/G3, look-ahead
"""
import os
import re
import asyncio
import time
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Compatibilité protobuf Python 3.14
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

# Planificateur G-code (arc + look-ahead)
try:
    from gcode_planner import process_gcode
    HAS_PLANNER = True
except ImportError:
    HAS_PLANNER = False
    print("Warning: gcode_planner.py introuvable — arc et look-ahead désactivés")

# ── Serial (optionnel si pas d'Arduino connecté) ──
try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False
    print("Warning: pyserial non installé — mode simulation")

# ── IA Gemini (optionnel) ──
try:
    import google.generativeai as genai
    HAS_GENAI = True
except Exception as e:
    print(f"Warning: google.generativeai non disponible: {e}")
    HAS_GENAI = False

# ══════════════════════════════════════════════════
#  CONSTANTES STYLO (positions machine absolues)
# ══════════════════════════════════════════════════
PEN_UP_MM   = 5.0   # Z machine quand le stylo est LEVÉ (déplacement rapide)
PEN_DOWN_MM = 0.0   # Z machine quand le stylo est POSÉ (tracé)

# ══════════════════════════════════════════════════
#  ÉTAT GLOBAL
# ══════════════════════════════════════════════════
class MachineState:
    def __init__(self):
        self.x: float = 0.0
        self.y: float = 0.0
        self.z: float = 0.0           # Z LOGIQUE (0 = sommet après HOME, négatif = descente)
        self.offset_x: float = 0.0
        self.offset_y: float = 0.0
        self.offset_z: float = 0.0   # Offset accumulé par Set Z=0 (négatif = descente)
        self.zmax_mm: float = 0.0    # Position physique Zmax en mm (lu depuis Arduino au homing)
        self.speed: float = 60.0
        self.status: str = "IDLE"       # IDLE, RUNNING, PAUSED, ERROR, HOMING
        self.connected: bool = False
        self.port: str = ""
        self.baud: int = 115200
        self.serial_conn: Optional[object] = None
        self.gcode_queue: list = []
        self.gcode_index: int = 0
        self.paused: bool = False
        self.running: bool = False
        self.logs: list = []
        self.history: list = []
        self._ws_clients: list = []

    def z_to_physical(self, logical_z: float) -> float:
        """
        Convertit Z logiciel en mm physique envoyé à l'Arduino.

        Convention :
          state.z   = Z logiciel  (0 = sommet après HOME, négatif = descente)
          offset_z  = offset Set Z=0 (négatif si défini en position basse)
          zmax_mm   = position physique Arduino en mm (depuis butoir bas = 0)

        Formule :  physique = zmax_mm + logiciel + offset_z
        Exemples (zmax_mm = 60, offset_z = 0) :
          logiciel = 0     → physique = 60 mm  (sommet, stylo levé)  ✓
          logiciel = -45   → physique = 15 mm  (45mm sous le sommet) ✓
        Après Set Z=0 au contact papier (offset_z = -45) :
          logiciel = 0     → physique = 60 - 45 = 15 mm (papier)     ✓
          logiciel = 5     → physique = 60 - 45 + 5 = 20 mm (5mm au-dessus papier) ✓
        """
        if self.zmax_mm <= 0.0:
            # Pas encore homé ou homing sans Arduino : comportement direct
            return logical_z + self.offset_z
        phys = self.zmax_mm + logical_z + self.offset_z
        # Autoriser à descendre librement (pas de limite basse), mais limiter en haut au capteur
        return min(self.zmax_mm, phys)

    def to_dict(self):
        return {
            "x": round(self.x, 3), "y": round(self.y, 3), "z": round(self.z, 3),
            "zmax_mm": round(self.zmax_mm, 1),
            "speed": self.speed, "status": self.status,
            "connected": self.connected, "port": self.port, "baud": self.baud,
            "gcode_total": len(self.gcode_queue), "gcode_index": self.gcode_index,
            "progress": round(self.gcode_index / max(len(self.gcode_queue), 1) * 100, 1),
        }

    def add_log(self, msg: str):
        entry = {"t": time.strftime("%H:%M:%S"), "msg": msg}
        self.logs.append(entry)
        if len(self.logs) > 200:
            self.logs = self.logs[-200:]
        try:
            print(f"[LOG] {msg}")
        except UnicodeEncodeError:
            print(f"[LOG] {msg.encode('ascii', 'replace').decode('ascii')}")

    async def broadcast(self, data: dict):
        dead = []
        for ws in self._ws_clients:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._ws_clients.remove(ws)

state = MachineState()

# ══════════════════════════════════════════════════
#  COMMUNICATION SÉRIE
# ══════════════════════════════════════════════════
def list_serial_ports() -> list:
    if not HAS_SERIAL:
        return []
    return [{"port": p.device, "desc": p.description} for p in serial.tools.list_ports.comports()]

async def connect_serial(port: str, baud: int = 115200, auto_home: bool = True) -> bool:
    if not HAS_SERIAL:
        state.add_log("pyserial non installé — mode simulation")
        return False
    try:
        if state.serial_conn and state.serial_conn.is_open:
            state.serial_conn.close()

        ser = serial.Serial()
        ser.port = port
        ser.baudrate = baud
        ser.timeout = 2
        ser.dtr = False
        ser.open()
        state.serial_conn = ser

        await asyncio.sleep(1.5)  # Attendre stabilisation Arduino

        # Vider buffer entrant
        await asyncio.sleep(0.3)
        while state.serial_conn.in_waiting:
            loop = asyncio.get_event_loop()
            raw_line = await loop.run_in_executor(None, state.serial_conn.readline)
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if line:
                state.add_log(f"← {line}")

        state.connected = True
        state.port = port
        state.baud = baud
        state.add_log(f"Connecté à {port} @ {baud} baud (firmware v2)")

        if auto_home:
            state.status = "HOMING"
            state.add_log("Envoi HOME (homing Z puis XY)...")
            state.serial_conn.write(b"HOME\n")
            deadline = time.time() + 240  # 4 min max
            while time.time() < deadline:
                if state.serial_conn.in_waiting:
                    loop = asyncio.get_event_loop()
                    raw_line = await loop.run_in_executor(None, state.serial_conn.readline)
                    line = raw_line.decode("utf-8", errors="ignore").strip()
                    if line:
                        state.add_log(f"← {line}")
                        # ── Lecture du Zmax physique depuis la sortie Arduino ──
                        # Format attendu : "[Initialisation Z] Zmax physique enregistre = XXXX pas  (YY.YY mm)"
                        if "zmax physique" in line.lower():
                            m = re.search(r'\(([\d.]+)\s*mm\)', line)
                            if m:
                                state.zmax_mm = float(m.group(1))
                                state.add_log(f"[Zmax] {state.zmax_mm:.1f} mm physique détecté depuis Arduino")
                        if line.lower() == "ok" or "systeme en ligne" in line.lower():
                            break
                await asyncio.sleep(0.05)
        else:
            state.add_log("Homing désactivé.")

        # Après homing : réinitialiser coordonnées et offsets logiciels.
        # state.z = 0 = sommet de course (position physique = zmax_mm)
        # offset_z = 0 (pas encore de Set Z=0 défini)
        state.x = 0.0; state.y = 0.0; state.z = 0.0
        state.offset_x = 0.0; state.offset_y = 0.0; state.offset_z = 0.0
        state.add_log(f"[Zero] Après HOME : z_logiciel=0 (sommet), zmax_physique={state.zmax_mm:.1f} mm")

        state.status = "IDLE"
        state.add_log("Système prêt (firmware v2).")
        return True

    except Exception as e:
        state.add_log(f"Erreur connexion: {e}")
        state.connected = False
        state.status = "ERROR"
        return False

def disconnect_serial():
    if state.serial_conn and state.serial_conn.is_open:
        state.serial_conn.close()
    state.connected = False
    state.port = ""
    state.status = "IDLE"
    state.add_log("Déconnecté")

async def send_command(cmd: str, timeout: float = 60.0) -> str:
    """Envoie une commande série et attend 'ok' ou 'ERREUR'."""
    state.add_log(f"→ {cmd}")
    if not state.connected or not state.serial_conn or not state.serial_conn.is_open:
        state.add_log("Non connecté — commande ignorée")
        return "NOT_CONNECTED"
    try:
        state.serial_conn.write((cmd + "\n").encode())
        response = ""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if state.serial_conn.in_waiting:
                loop = asyncio.get_event_loop()
                raw_line = await loop.run_in_executor(None, state.serial_conn.readline)
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if line:
                    state.add_log(f"← {line}")
                    response += line + "\n"
                    # Fin de commande : "ok" seul sur sa ligne, ou mot ERREUR/inconnu
                    if line.lower() == "ok" or "ERREUR" in line or "inconnu" in line.lower():
                        return response.strip()
            else:
                await asyncio.sleep(0.005)
        state.add_log(f"TIMEOUT commande: {cmd}")
        return response.strip() or "TIMEOUT"
    except Exception as e:
        state.add_log(f"Erreur série: {e}")
        return f"ERROR: {e}"

# ══════════════════════════════════════════════════
#  FASTAPI APP
# ══════════════════════════════════════════════════
@asynccontextmanager
async def lifespan(app: FastAPI):
    state.add_log("Serveur démarré")
    yield
    disconnect_serial()
    state.add_log("Serveur arrêté")

app = FastAPI(title="Traceur 3 Axes API", version="2.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Frontend")

# ── Modèles Pydantic ──
class ConnectReq(BaseModel):
    port: str
    baud: int = 115200
    auto_home: bool = True

class CommandReq(BaseModel):
    command: str

class MoveXYReq(BaseModel):
    x: float
    y: float
    speed: float = 40.0

class MoveZReq(BaseModel):
    z_mm: float
    speed: float = 10.0  # mm/s (max Z = 15 mm/s)

class JogReq(BaseModel):
    axis: str       # "X", "Y", or "Z"
    dist: float     # distance relative (mm)
    speed: float = 40.0

class GcodeReq(BaseModel):
    lines: List[str]
    name: str = "Sans titre"

class AIDrawReq(BaseModel):
    prompt: str

class SpeedReq(BaseModel):
    speed: float

# ══════════════════════════════════════════════════
#  ROUTES API
# ══════════════════════════════════════════════════

# ── Pages HTML ──
@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(frontend_dir, "index.html"))

@app.get("/{page}.html")
async def serve_page(page: str):
    path = os.path.join(frontend_dir, f"{page}.html")
    if os.path.isfile(path):
        return FileResponse(path)
    raise HTTPException(404, f"Page {page}.html introuvable")

# ── Ports série ──
@app.get("/api/ports")
async def get_ports():
    return {"ports": list_serial_ports()}

# ── Connexion ──
@app.post("/api/connect")
async def api_connect(req: ConnectReq):
    ok = await connect_serial(req.port, req.baud, req.auto_home)
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"success": ok, "state": state.to_dict()}

@app.post("/api/disconnect")
async def api_disconnect():
    disconnect_serial()
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"success": True}

# ── État ──
@app.get("/api/state")
async def get_state():
    return state.to_dict()

@app.post("/api/speed")
async def set_speed(req: SpeedReq):
    if req.speed < 0:
        raise HTTPException(400, "Vitesse hors limites (doit être >= 0 RPM)")
    state.speed = req.speed
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"speed": state.speed}

@app.get("/api/logs")
async def get_logs():
    return {"logs": state.logs[-50:]}

# ── Commande directe ──
@app.post("/api/command")
async def api_command(req: CommandReq):
    cmd_lower = req.command.strip().lower()
    # Intercepter la commande 'z' pour gérer le Zero Z côté serveur (WCS) et ne pas désynchroniser l'Arduino
    if cmd_lower == "z":
        res = await z_set_zero()
        return {"response": res["status"]}

    resp = await send_command(req.command, timeout=60.0)
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"response": resp}

# ── Mouvements XY ──
@app.post("/api/move/xy")
async def move_xy(req: MoveXYReq):
    mach_x = req.x + state.offset_x
    mach_y = req.y + state.offset_y
    if mach_x < -0.1 or mach_x > 300.1 or mach_y < -0.1 or mach_y > 300.1:
        raise HTTPException(400, f"Coordonnées hors limites (X={mach_x:.1f}, Y={mach_y:.1f})")
    if req.speed < 0:
        raise HTTPException(400, "Vitesse hors limites (doit être >= 0 RPM)")
    cmd = f"v{req.speed:.1f}x{mach_x:.3f}y{mach_y:.3f}"
    resp = await send_command(cmd, timeout=30.0)   # joystick = timeout court
    if "ERREUR" not in resp and "TIMEOUT" not in resp and "NOT_CONNECTED" not in resp:
        state.x = req.x
        state.y = req.y
        state.speed = req.speed
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"response": resp, "position": {"x": state.x, "y": state.y}}

# ── Route jog direct (sans vérification offset, pour joystick) ──
@app.post("/api/jog")
async def api_jog(req: JogReq):
    axis = req.axis.upper()
    dist = req.dist
    if axis == "X":
        target = state.x + dist
        # Limite uniquement basée sur les coordonnées MACHINE réelles
        target = max(-state.offset_x, min(300.0 - state.offset_x, target))
        
        if target == state.x and dist != 0:
            raise HTTPException(400, "Limite physique atteinte sur l'axe X")
            
        mach_x = target + state.offset_x
        mach_y = state.y + state.offset_y
        cmd = f"v{req.speed:.1f}x{mach_x:.3f}y{mach_y:.3f}"
        resp = await send_command(cmd, timeout=5.0)   # jog = timeout court
        # Mettre à jour la position même en mode simulation (NOT_CONNECTED)
        if "ERREUR" not in resp and "TIMEOUT" not in resp:
            state.x = target
    elif axis == "Y":
        target = state.y + dist
        target = max(-state.offset_y, min(300.0 - state.offset_y, target))
        
        if target == state.y and dist != 0:
            raise HTTPException(400, "Limite physique atteinte sur l'axe Y")
            
        mach_x = state.x + state.offset_x
        mach_y = target + state.offset_y
        cmd = f"v{req.speed:.1f}x{mach_x:.3f}y{mach_y:.3f}"
        resp = await send_command(cmd, timeout=5.0)
        if "ERREUR" not in resp and "TIMEOUT" not in resp:
            state.y = target
    elif axis == "Z":
        sp_z = req.speed
        # offset_z est géré par state.z_to_physical().
        # state.z = position Z logique courante (0 = Z max en haut, ou = papier si set_zero).
        # On limite de -200 à +100 pour permettre de descendre (négatif) très bas.
        target_z = max(-200.0, min(100.0, state.z + dist))

        # Envoyer la position physique correspondante
        mach_z = state.z_to_physical(target_z)
        cmd = f"m{mach_z:.3f}v{sp_z:.1f}"
        
        # Mettre à jour state.z AVANT l'envoi pour éviter le mouvement continu en cas de timeout
        state.z = target_z
        timeout = abs(dist) / sp_z * 1.5 + 2.0
        await send_command(cmd, timeout=max(5.0, timeout))
    else:
        raise HTTPException(400, "Axe invalide")
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"ok": True, "x": state.x, "y": state.y, "z": state.z}

# ── Mouvement Z ──
@app.post("/api/move/z")
async def move_z(req: MoveZReq):
    # Z logique
    target_z = max(-200.0, min(100.0, req.z_mm))
    mach_z = state.z_to_physical(target_z)
    cmd = f"m{mach_z:.3f}v{req.speed:.1f}"
    resp = await send_command(cmd, timeout=60.0)
    if "ERREUR" not in resp:
        state.z = target_z
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"response": resp, "z": state.z}

@app.post("/api/move/z/home")
async def z_home():
    # Stylo LEVÉ = position logique PEN_UP
    mach_z = state.z_to_physical(PEN_UP_MM)
    resp = await send_command(f"m{mach_z:.3f}v10.0", timeout=60.0)
    state.z = PEN_UP_MM
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"response": resp}

@app.post("/api/move/z/max")
async def z_max():
    # Stylo POSÉ = position logique PEN_DOWN
    mach_z = state.z_to_physical(PEN_DOWN_MM)
    resp = await send_command(f"m{mach_z:.3f}v10.0", timeout=60.0)
    state.z = PEN_DOWN_MM
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"response": resp}

@app.post("/api/move/xy/set_zero")
async def xy_set_zero():
    state.offset_x += state.x
    state.offset_y += state.y
    state.x = 0.0
    state.y = 0.0
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"status": "zeroed"}

@app.post("/api/move/z/set_zero")
async def z_set_zero():
    """
    Définit la position Z actuelle comme Z=0 logiciel (papier).
    On cumule simplement le offset_z.
    On ne redéfinit PAS le repère absolu sur l'Arduino.
    """
    state.offset_z += state.z
    state.z = 0.0
    state.add_log(f"[Zero Piece Z] Z logique remis à 0. offset_z = {state.offset_z:.1f}")
    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"response": "ok", "status": "Z zero piece defini localement"}

@app.post("/api/move/origin")
async def move_to_origin():
    """
    Retourne à l'origine logicielle (0,0,0) définie par l'utilisateur via Set Zero.
    Ne déclenche PAS le homing matériel (pas de recherche de capteurs).
    """
    speed = state.speed if state.speed > 0 else 40.0

    # 1. Lever le stylo (position machine absolue PEN_UP, sans offset)
    await send_command(f"m{PEN_UP_MM:.3f}v10.0", timeout=30.0)
    state.z = PEN_UP_MM

    # 2. Aller en (X=0, Y=0) logiciel = (offset_x, offset_y) machine
    mach_x = max(0.0, min(300.0, state.offset_x))
    mach_y = max(0.0, min(300.0, state.offset_y))
    resp = await send_command(f"v{speed:.1f}x{mach_x:.3f}y{mach_y:.3f}", timeout=120.0)
    state.x = 0.0
    state.y = 0.0

    await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
    return {"ok": True, "response": resp, "x": state.x, "y": state.y, "z": state.z}

@app.post("/api/home")
async def home_xy():
    resp = await send_command("HOME", timeout=240.0)
    # Réinitialiser TOUTES les coordonnées et offsets après homing
    # L'Arduino repart de (0,0,0) physique — le serveur doit être synchronisé
    state.x = 0.0; state.y = 0.0; state.z = 0.0
    state.offset_x = 0.0; state.offset_y = 0.0; state.offset_z = 0.0
    state.status = "IDLE"
    state.add_log("[Zero] Coordonnées et offsets réinitialisés après homing.")
    await state.broadcast({"type": "state", "data": state.to_dict()})
    await state.broadcast({"type": "position", "data": {"x": 0.0, "y": 0.0, "z": 0.0}})
    return {"response": resp}

# ── G-code ──
@app.post("/api/gcode/load")
async def load_gcode(req: GcodeReq):
    raw = [l.strip() for l in req.lines if l.strip()]
    if HAS_PLANNER:
        try:
            # Bug M1 FIX : process_gcode reçoit la position logicielle
            processed = process_gcode(raw, state.x, state.y, state.z)
            state.add_log(f"Planner: {len(raw)} → {len(processed)} lignes (arcs+look-ahead)")
            state.gcode_queue = processed
        except Exception as e:
            state.add_log(f"Planner erreur: {e} — G-code brut utilisé")
            state.gcode_queue = raw
    else:
        state.gcode_queue = raw
    state.gcode_index = 0
    state.add_log(f"G-code prêt: {len(state.gcode_queue)} lignes — {req.name}")
    return {"loaded": len(state.gcode_queue), "lines": state.gcode_queue}

@app.post("/api/gcode/start")
async def start_gcode():
    if not state.gcode_queue:
        raise HTTPException(400, "Aucun G-code chargé")
    state.running = True
    state.paused = False
    state.status = "RUNNING"
    state.gcode_index = 0
    start_time = time.time()
    state.add_log("Exécution G-code démarrée")
    await state.broadcast({"type": "state", "data": state.to_dict()})
    asyncio.create_task(_execute_gcode(start_time))
    return {"status": "started", "total": len(state.gcode_queue)}

async def _execute_gcode(start_time: float):
    total = len(state.gcode_queue)
    for i, line in enumerate(state.gcode_queue):
        if not state.running:
            break
        while state.paused:
            await asyncio.sleep(0.02)
            if not state.running:
                break
        if not state.running:
            break
        state.gcode_index = i + 1
        await _parse_and_send(line)
        # Broadcast position apres chaque commande de mouvement pour un suivi en temps reel
        if "X" in line.upper() or "Y" in line.upper() or "Z" in line.upper() or i == total - 1:
            await state.broadcast({
                "type": "progress",
                "data": {"index": i + 1, "total": total,
                         "line": line, "x": state.x, "y": state.y, "z": state.z,
                         "progress": round((i + 1) / total * 100, 1)}
            })

    elapsed = time.time() - start_time
    result = "Complété" if state.running else "Arrêté"
    state.running = False
    state.paused = False
    state.status = "IDLE"
    state.add_log(f"G-code terminé — {result} en {elapsed:.1f}s")
    state.history.append({
        "name": "Projet", "type": "gcode",
        "lines": len(state.gcode_queue),
        "date": time.strftime("%d/%m/%Y"),
        "duration": f"{int(elapsed//60)}m {int(elapsed%60)}s",
        "status": result
    })
    await state.broadcast({"type": "state", "data": state.to_dict()})

async def _parse_and_send(line: str):
    """Traduit une ligne G-code en commande Arduino (v[f]x[X]y[Y] et m[Z]v[f])."""
    line = line.strip()
    if not line or line.startswith(";"):
        return

    lu = line.upper()

    # Appliquer les offsets sur X/Y/Z avant envoi
    params = {}
    for m in re.finditer(r'([A-Z])([-+]?\d*\.?\d+)', lu):
        params[m.group(1)] = float(m.group(2))

    if lu.startswith('G0') or lu.startswith('G1'):
        f_rpm = params.get('F', state.speed)

        has_z = 'Z' in params
        has_xy = 'X' in params or 'Y' in params

        if has_z and abs(params['Z'] - state.z) > 0.001:
            z_gcode = params['Z']
            z_mach = state.z_to_physical(z_gcode)
            
            # Conversion RPM vers mm/s pour l'axe Z (pas = 8mm/tour)
            f_mms = f_rpm * 8.0 / 60.0
            
            state.add_log(f"[Z] Valeur G-Code: Z={z_gcode:.3f}mm -> Machine: {z_mach:.3f}mm")

            cmd_z = f"m{z_mach:.3f}v{f_mms:.1f}"
            await send_command(cmd_z, timeout=120.0)
            state.z = z_gcode

        if has_xy:
            x = params.get('X', state.x) + state.offset_x
            y = params.get('Y', state.y) + state.offset_y
            x = max(0.0, min(300.0, x))
            y = max(0.0, min(300.0, y))

            # The speed f_rpm is correctly parsed from the planned G-code. Do not override it.
            cmd_xy = f"v{f_rpm:.1f}x{x:.3f}y{y:.3f}"
            await send_command(cmd_xy, timeout=120.0)
            state.x = params.get('X', state.x)
            state.y = params.get('Y', state.y)

    elif lu.startswith('G28') or lu == 'HOME':
        await send_command("HOME", timeout=240.0)
        state.x, state.y, state.z = 0.0, 0.0, 0.0

    elif lu.startswith('M3'):
        # M3 = stylo posé
        mach_z = state.z_to_physical(PEN_DOWN_MM)
        await send_command(f"m{mach_z:.3f}v10.0", timeout=30.0)
        state.z = PEN_DOWN_MM

    elif lu.startswith('M5'):
        # M5 = stylo levé
        mach_z = state.z_to_physical(PEN_UP_MM)
        await send_command(f"m{mach_z:.3f}v10.0", timeout=30.0)
        state.z = PEN_UP_MM

    elif lu.startswith('M30'):
        await send_command("WAIT", timeout=60.0)
        state.add_log("Fin de programme")

    else:
        state.add_log(f"Commande ignorée ou non supportée v2: {line}")

@app.post("/api/gcode/pause")
async def pause_gcode():
    state.paused = True
    state.status = "PAUSED"
    state.add_log("G-code en pause")
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"status": "paused"}

@app.post("/api/gcode/resume")
async def resume_gcode():
    state.paused = False
    state.status = "RUNNING"
    state.add_log("G-code repris")
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"status": "resumed"}

@app.post("/api/gcode/stop")
async def stop_gcode():
    state.running = False
    state.paused = False
    state.status = "IDLE"
    state.add_log("G-code arrêté")
    await state.broadcast({"type": "state", "data": state.to_dict()})
    return {"status": "stopped"}

# ── Historique ──
@app.get("/api/history")
async def get_history():
    return {"history": state.history}

@app.delete("/api/history/{index}")
async def delete_history(index: int):
    if 0 <= index < len(state.history):
        state.history.pop(index)
        return {"success": True}
    raise HTTPException(404, "Index invalide")

# ── IA Gemini ──
@app.post("/api/ai-draw")
async def ai_draw(req: AIDrawReq):
    if not HAS_GENAI:
        raise HTTPException(500, "Module 'google-generativeai' non installé.")
    gemini_key = ""
    try:
        key_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemini_key.txt")
        with open(key_path, "r") as f:
            gemini_key = f.read().strip()
    except Exception:
        pass
    if not gemini_key:
        raise HTTPException(500, "Clé API Gemini introuvable dans gemini_key.txt.")
    genai.configure(api_key=gemini_key)
    system_prompt = """Tu es un générateur de SVG pour traceur CNC.
Règles strictes :
- Retourne UNIQUEMENT du SVG valide, rien d'autre.
- Utilise seulement <path>, <line>, <circle>, <rect>, <polyline>.
- Viewbox : 0 0 300 300.
- Pas de fill, uniquement stroke (stroke="black" stroke-width="2").
- Traits simples, adaptés à un traceur à stylo.
- Maximum 20 éléments."""
    try:
        model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=system_prompt)
        response = model.generate_content(req.prompt)
        svg_content = response.text.strip()
        if svg_content.startswith("```"):
            lines = svg_content.split("\n")
            lines = lines[1:] if lines[0].startswith("```") else lines
            lines = lines[:-1] if lines and lines[-1].startswith("```") else lines
            svg_content = "\n".join(lines).strip()
        return {"svg": svg_content}
    except Exception as e:
        state.add_log(f"Erreur Gemini: {e}")
        raise HTTPException(500, str(e))

# ══════════════════════════════════════════════════
#  WEBSOCKET
# ══════════════════════════════════════════════════
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    state._ws_clients.append(ws)
    state.add_log(f"WebSocket connecté ({len(state._ws_clients)} actifs)")
    await ws.send_json({"type": "state", "data": state.to_dict()})
    try:
        while True:
            data = await ws.receive_json()
            cmd_type = data.get("type", "")
            if cmd_type == "ping":
                await ws.send_json({"type": "pong"})
            elif cmd_type == "move_xy":
                x = data.get("x", state.x)
                y = data.get("y", state.y)
                sp = data.get("speed", state.speed)
                mach_x = max(0.0, min(300.0, x + state.offset_x))  # Clamp machine [0, 300]
                mach_y = max(0.0, min(300.0, y + state.offset_y))
                await send_command(f"v{sp:.1f}x{mach_x:.3f}y{mach_y:.3f}")
                state.x, state.y = x, y
                await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
            elif cmd_type == "move_z":
                z = data.get("z", 0)
                v_mms = data.get("speed", 10.0)
                # Z absolu machine — PAS d'offset, comme les routes REST
                mach_z = max(PEN_DOWN_MM, min(100.0, z))
                await send_command(f"m{mach_z:.3f}v{min(v_mms, 15.0):.1f}")
                state.z = mach_z
                await state.broadcast({"type": "position", "data": {"x": state.x, "y": state.y, "z": state.z}})
            elif cmd_type == "command":
                resp = await send_command(data.get("cmd", ""), timeout=60.0)
                await ws.send_json({"type": "response", "data": resp})
            elif cmd_type == "get_state":
                await ws.send_json({"type": "state", "data": state.to_dict()})
            elif cmd_type == "set_speed":
                sp = float(data.get("speed", 40.0))
                if 0 <= sp <= 500:
                    state.speed = sp
                    await state.broadcast({"type": "state", "data": state.to_dict()})
    except WebSocketDisconnect:
        pass
    finally:
        if ws in state._ws_clients:
            state._ws_clients.remove(ws)
        state.add_log(f"WebSocket déconnecté ({len(state._ws_clients)} actifs)")

# ══════════════════════════════════════════════════
#  FICHIERS STATIQUES
# ══════════════════════════════════════════════════
if os.path.isdir(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=False), name="frontend_assets")

# ══════════════════════════════════════════════════
#  LANCEMENT
# ══════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    print("=" * 46)
    print("    TRACEUR 3 AXES - Serveur FastAPI v2.1")
    print("    http://localhost:8000")
    print("    API docs: http://localhost:8000/docs")
    print("=" * 46)
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
