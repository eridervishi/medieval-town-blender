"""Shared dimensions for Bellford. Metres, Z up, river water at z = 0.

The camera looks roughly +Y (downstream). The left bank is -X, the right bank +X.
"""
import math

FPS = 24
FRAMES = 288

# --- river -----------------------------------------------------------------
FLOW_SPEED = 1.0          # m/s toward +Y, used by water, foam, leaves and audio
WATER_Z = 0.0
BED_Z = -1.7


def left_edge(y):
    """x of the left (west) river edge."""
    if y > 48:
        return -5.0 - min(14.0, (y - 48) * 0.22)
    return -5.0


def right_edge(y):
    """x of the right (east) river edge; the river bends away left past the bridge."""
    if y < 34:
        return 15.0
    if y < 74:
        t = (y - 34) / 40.0
        s = t * t * (3 - 2 * t)
        return 15.0 - 12.0 * s
    return 3.0 - min(14.0, (y - 74) * 0.2)


# --- watermill -------------------------------------------------------------
MILL_X0, MILL_X1 = -11.0, -4.8       # back wall, river wall
MILL_Y0, MILL_Y1 = -0.4, 9.2
MILL_FLOOR = 1.0                     # same as the quay deck
MILL_STONE_TOP = 3.35
MILL_EAVE = 5.7
MILL_PITCH = math.radians(53)

WHEEL_C = (-4.0, 3.0, 1.9)           # axle centre
WHEEL_R = 2.4                        # to paddle tips
WHEEL_W = 1.0                        # along the axle (x)
WHEEL_RPM = 7.5                      # 45 deg/s; the bottom moves downstream (+Y)
WHEEL_PADDLES = 24
WHEEL_SPOKES = 8

FLUME_Z_END = 4.38                   # underside of the water at the lip
FLUME_Y_END = 0.85
FLUME_X = -4.0
FLUME_W = 0.8


def flume_path(s):
    """Centre line of the launder, s metres upstream of the lip: ((x, y), unit tangent pointing downstream)."""
    straight, radius = FLUME_Y_END + 1.2, 1.4
    if s <= straight:
        return (FLUME_X, FLUME_Y_END - s), (0.0, 1.0)
    arc = radius * math.pi / 2
    if s <= straight + arc:
        a = (s - straight) / radius
        cx, cy = FLUME_X - radius, -1.2
        return (cx + radius * math.cos(a), cy - radius * math.sin(a)), (math.sin(a), math.cos(a))
    return (FLUME_X - radius - (s - straight - arc), -1.2 - radius), (1.0, 0.0)


FLUME_LEN = 11.4

# --- quay and boat ---------------------------------------------------------
QUAY_X0, QUAY_X1 = -4.8, 0.15
QUAY_Y0, QUAY_Y1 = 5.75, 12.6
QUAY_Z = 1.0

DOOR_Y0, DOOR_Y1 = 7.25, 8.55

BOAT_POS = (1.35, 5.9, 0.0)
BOAT_LEN = 5.6
BOAT_BEAM = 1.75

# --- bridge ----------------------------------------------------------------
BRIDGE_A = (-6.2, 31.5)              # left abutment
BRIDGE_B = (17.4, 25.2)              # right abutment
BRIDGE_W = 3.8
BRIDGE_END_Z = 2.6
BRIDGE_CROWN_Z = 4.1
BRIDGE_PIERS = (0.33, 0.66)          # fraction along the span

# --- market street and castle ----------------------------------------------
# market square at the foot of the bridge, then the street climbing to the gate
SQUARE = (16.4, 27.4, 23.5, 33.5, 2.6)   # x0, x1, y0, y1, z
STREET = [
    (18.6, 26.0, 2.6),
    (22.0, 31.0, 2.9),
    (26.4, 37.0, 4.4),
    (29.6, 44.0, 6.7),
    (31.6, 51.0, 9.0),
    (33.8, 57.6, 11.2),
]
STREET_W = 4.8
PLATEAU_Z = 11.2
GATE_POS = (34.6, 59.8, PLATEAU_Z)
KEEP_CENTRE = (41.5, 71.0)

# --- sun and wind ----------------------------------------------------------
SUN_DIR = (0.80, -0.52, 0.45)        # toward the sun: low, east-south-east
WIND_DIR = (0.80, 0.60, 0.0)
# (start, peak, end, strength) in seconds, felt first at the quay
GUSTS = [(3.7, 4.6, 6.1, 0.70), (6.8, 7.7, 10.1, 1.00)]
GUST_DELAY = {"quay": 0.0, "smoke": 0.55, "market": 0.95, "pennant": 1.15, "foliage": 1.05}


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def gust(t, delay=0.0):
    """Envelope 0..1 of the uneven gusts at time t (seconds)."""
    t = t - delay
    v = 0.0
    for t0, tp, t1, amp in GUSTS:
        v += amp * (smooth(t0, tp, t) - smooth(tp, t1, t))
    if v > 0:
        v *= 1.0 + 0.18 * math.sin(t * 7.1) * math.sin(t * 2.3)
    return v


def street_point(s):
    """Point and tangent on the street at fraction s of its length."""
    pts = STREET
    seg = [math.dist(pts[i][:2], pts[i + 1][:2]) for i in range(len(pts) - 1)]
    total = sum(seg)
    d = max(0.0, min(1.0, s)) * total
    for i, l in enumerate(seg):
        if d <= l or i == len(seg) - 1:
            f = d / l if l else 0
            a, b = pts[i], pts[i + 1]
            p = tuple(a[k] + (b[k] - a[k]) * f for k in range(3))
            tx, ty = (b[0] - a[0]) / l, (b[1] - a[1]) / l
            return p, (tx, ty)
        d -= l
    return pts[-1], (0, 1)


# --- camera ----------------------------------------------------------------
CAM_LENS = 30.0
CAM_PATH = [  # position control points of one continuous move
    (3.2, -5.45, 0.88),
    (4.2, -9.0, 1.15),
    (9.8, -21.0, 6.6),
    (13.0, -33.0, 12.4),
]
CAM_AIM_START = (-3.5, 4.1, 2.58)
CAM_AIM_END = (0.8, 66.2, 9.6)
