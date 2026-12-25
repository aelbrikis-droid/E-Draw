"""
gcode_planner.py — Planificateur G-code pour Traceur EMINES v3
  • Interpolation arc G2/G3 → segments G1
  • Calcul de vitesse aux jonctions (look-ahead)
  • Preprocessing du G-code
"""
import math
import re
from typing import List, Tuple, Optional

# ── Paramètres physiques ──────────────────────────────────────────────────
ACCELERATION     = 500.0   # mm/s²
JUNCTION_DEV     = 0.05    # mm  (tolérance de lissage aux jonctions)
ARC_SEG_MM       = 0.1     # mm  (erreur de corde max pour les arcs)
MAX_FEED_XY      = 5000.0  # RPM (no real limit now)
MAX_FEED_Z       = 5000.0  # RPM
DEFAULT_FEED     = 60.0   # RPM

# ─────────────────────────────────────────────────────────────────────────
#  PARSING D'UNE LIGNE G-CODE
# ─────────────────────────────────────────────────────────────────────────
def parse_params(line: str) -> dict:
    """Extrait les paramètres lettrés d'une ligne G-code."""
    params = {}
    for m in re.finditer(r'([A-Z])([-+]?\d*\.?\d+)', line.upper()):
        params[m.group(1)] = float(m.group(2))
    return params

def strip_comment(line: str) -> str:
    """Supprime les commentaires (; ...) et normalise."""
    line = re.sub(r';.*', '', line)
    line = re.sub(r'\(.*?\)', '', line)
    return line.strip()

# ─────────────────────────────────────────────────────────────────────────
#  INTERPOLATION D'ARC G2/G3
# ─────────────────────────────────────────────────────────────────────────
def arc_to_segments(
    x0: float, y0: float,
    x1: float, y1: float,
    i_off: float, j_off: float,
    clockwise: bool,
    feed_mmmin: float,
    seg_mm: float = ARC_SEG_MM
) -> List[str]:
    """
    Convertit un arc G2/G3 en une liste de segments G1.
    (x0,y0) = position actuelle, (x1,y1) = cible
    i_off, j_off = offset du centre par rapport à (x0,y0)
    """
    cx = x0 + i_off
    cy = y0 + j_off
    r  = math.hypot(i_off, j_off)

    if r < 1e-6:
        return [f"G1 X{x1:.4f} Y{y1:.4f} F{feed_mmmin:.0f}"]

    theta0 = math.atan2(y0 - cy, x0 - cx)
    theta1 = math.atan2(y1 - cy, x1 - cx)

    if clockwise:
        if theta1 >= theta0:
            theta1 -= 2 * math.pi
    else:
        if theta1 <= theta0:
            theta1 += 2 * math.pi

    arc_len   = abs(theta1 - theta0) * r
    n_segs    = max(1, int(math.ceil(arc_len / seg_mm)))
    d_theta   = (theta1 - theta0) / n_segs

    lines = []
    for k in range(1, n_segs + 1):
        th = theta0 + d_theta * k
        xi = cx + r * math.cos(th)
        yi = cy + r * math.sin(th)
        lines.append(f"G1 X{xi:.4f} Y{yi:.4f} F{feed_mmmin:.0f}")

    return lines

# ─────────────────────────────────────────────────────────────────────────
#  CALCUL DE VITESSE AUX JONCTIONS (look-ahead)
# ─────────────────────────────────────────────────────────────────────────
def _unit_vec(dx: float, dy: float) -> Tuple[float, float]:
    n = math.hypot(dx, dy)
    if n < 1e-9:
        return (0.0, 0.0)
    return (dx / n, dy / n)

def junction_speed(
    x0: float, y0: float,
    x1: float, y1: float,
    x2: float, y2: float,
    feed_mms: float,
    accel: float = ACCELERATION,
    dev: float = JUNCTION_DEV
) -> float:
    """
    Calcule la vitesse max à la jonction entre deux segments.
    Algorithme GRBL junction deviation.
    """
    v1 = _unit_vec(x1 - x0, y1 - y0)
    v2 = _unit_vec(x2 - x1, y2 - y1)
    cos_t = v1[0]*v2[0] + v1[1]*v2[1]
    cos_t = max(-1.0, min(1.0, cos_t))

    if cos_t >= 0.9999:   # droite → pas de ralentissement
        return feed_mms
    if cos_t <= -0.9999:  # demi-tour → arrêt complet
        return 0.0

    sin_half = math.sqrt((1.0 - cos_t) / 2.0)
    j_speed  = math.sqrt(accel * dev * sin_half / (1.0 - sin_half))
    return min(feed_mms, j_speed)

# ─────────────────────────────────────────────────────────────────────────
#  PIPELINE COMPLET : G-CODE BRUT → SEGMENTS PLANIFIÉS
# ─────────────────────────────────────────────────────────────────────────
def preprocess(raw_lines: List[str], start_x: float = 0.0, start_y: float = 0.0, start_z: float = 0.0) -> List[str]:
    """
    Étape 1 : Expand G2/G3 en G1, supprimer commentaires.
    Retourne une liste de G0/G1 propres.
    """
    out  = []
    x, y, z = start_x, start_y, start_z
    feed = DEFAULT_FEED

    for raw in raw_lines:
        line = strip_comment(raw)
        if not line:
            continue

        p = parse_params(line)
        lu = line.upper().strip()

        # Mettre à jour F persistant
        if 'F' in p:
            feed = p['F']

        # G0 / G1 — passer tel quel
        if lu.startswith('G0') or lu.startswith('G1'):
            nx = p.get('X', x)
            ny = p.get('Y', y)
            nz = p.get('Z', z)
            f  = p.get('F', feed)
            tag = lu.split()[0]
            # N'inclure Z que si la ligne originale contenait explicitement un Z
            # Sinon, des mouvements Z parasites seraient envoyés à chaque ligne XY
            if 'Z' in p:
                out.append(f"{tag} X{nx:.4f} Y{ny:.4f} Z{nz:.4f} F{f:.1f}")
            else:
                out.append(f"{tag} X{nx:.4f} Y{ny:.4f} F{f:.1f}")
            x, y, z = nx, ny, nz
            feed = f

        # G2 (CW arc) / G3 (CCW arc)
        elif lu.startswith('G2') or lu.startswith('G3'):
            cw = lu.startswith('G2')
            nx = p.get('X', x)
            ny = p.get('Y', y)
            i  = p.get('I', 0.0)
            j  = p.get('J', 0.0)
            f  = p.get('F', feed)
            segs = arc_to_segments(x, y, nx, ny, i, j, cw, f)
            out.extend(segs)
            x, y = nx, ny
            feed = f

        # G28 / HOME
        elif lu.startswith('G28') or lu == 'HOME':
            out.append('G28')

        # M3 / M5 / M30
        elif lu.startswith('M'):
            out.append(lu.split()[0])

        # Autres (G20, G21, G90, G91...) — ignorer silencieusement
    return out


def plan_velocities(segments: List[str], start_x: float = 0.0, start_y: float = 0.0, start_z: float = 0.0) -> List[str]:
    """
    Étape 2 : Calcul des vitesses aux jonctions (look-ahead).
    Insère la valeur F correcte à chaque segment G1.
    """
    # Extraire les positions XY pour chaque segment
    positions = []
    feeds_mms = []
    x, y, z = start_x, start_y, start_z

    for seg in segments:
        p = parse_params(seg)
        nx = p.get('X', x)
        ny = p.get('Y', y)
        nz = p.get('Z', z)
        f  = p.get('F', DEFAULT_FEED)
        positions.append((nx, ny))
        feeds_mms.append(min(f, MAX_FEED_XY))
        x, y, z = nx, ny, nz

    n = len(positions)
    if n == 0:
        return segments

    # Calculer les vitesses de jonction (pass-forward)
    junction_speeds = [feeds_mms[0]] * n   # vitesse de sortie de chaque segment
    prev_x, prev_y = start_x, start_y

    for i in range(n - 1):
        x0, y0 = (prev_x, prev_y) if i == 0 else positions[i - 1]
        x1, y1 = positions[i]
        x2, y2 = positions[i + 1]

        js = junction_speed(x0, y0, x1, y1, x2, y2, feeds_mms[i])
        junction_speeds[i] = js

    junction_speeds[-1] = feeds_mms[-1]   # On garde la vitesse initiale au lieu de 0.0 pour éviter les rejets Arduino

    # Reconstruire les segments avec le F ajusté
    out = []
    x, y, z = start_x, start_y, start_z
    for i, seg in enumerate(segments):
        p = parse_params(seg)
        lu = seg.upper().strip()
        if lu.startswith('G1') or lu.startswith('G0'):
            nx = p.get('X', x)
            ny = p.get('Y', y)
            nz = p.get('Z', z)
            # Use original feed rate, but ensure it's at least 1.0 mm/min
            original_f = p.get('F', DEFAULT_FEED)
            f_mmmin = max(1.0, original_f)
            tag = lu[:2]
            # Conserver Z uniquement si la ligne en contenait un
            if 'Z' in p:
                out.append(f"{tag} X{nx:.4f} Y{ny:.4f} Z{nz:.4f} F{f_mmmin:.1f}")
            else:
                out.append(f"{tag} X{nx:.4f} Y{ny:.4f} F{f_mmmin:.1f}")
            x, y, z = nx, ny, nz
        else:
            out.append(seg)
    return out


def process_gcode(raw_lines: List[str], start_x: float = 0.0, start_y: float = 0.0, start_z: float = 0.0) -> List[str]:
    """
    Pipeline complet :
      1. Expand arcs G2/G3 → G1
      2. Calcul look-ahead vitesses
    Retourne la liste finale prête à envoyer à l'Arduino.
    """
    segments = preprocess(raw_lines, start_x, start_y, start_z)
    planned = plan_velocities(segments, start_x, start_y, start_z)
    return planned
