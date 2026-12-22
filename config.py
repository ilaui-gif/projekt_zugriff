# config.py — Zentrale Konfiguration für "Projekt Zugriff" (Nordwacht)

# Fenster & Engine
WINDOW_TITLE = "Projekt Zugriff // Nordwacht"
WINDOW_FULLSCREEN = False
WINDOW_VSYNC = True
TARGET_FOV = 82
ADS_FOV = 64                 # Engeres Sichtfeld beim Zielen (Rechtsklick)

# Spieler-Dimensionen & Kamerahöhen (in Metern / Ursina-Einheiten)
PLAYER_RADIUS = 0.35
PLAYER_HEIGHT_STAND = 1.80
PLAYER_HEIGHT_CROUCH = 1.15
EYE_HEIGHT_STAND = 1.65
EYE_HEIGHT_CROUCH = 0.98
PLAYER_MAX_HP = 100.0

# Bewegungsgeschwindigkeiten (m/s)
SPEED_WALK = 3.2
SPEED_QUIET = 1.6     # Leises Gehen (Shift)
SPEED_CROUCH = 1.8    # Geduckt (Strg / C)
SPEED_ADS_FACTOR = 0.65

# Beschleunigung / Dämpfung
MOVE_SMOOTHING = 14.0
CROUCH_SMOOTHING = 12.0

# Maussteuerung
MOUSE_SENSITIVITY_X = 45.0
MOUSE_SENSITIVITY_Y = 45.0
ADS_SENSITIVITY_FACTOR = 0.65
PITCH_LIMIT = 80.0

# Lehnen (Q / E)
LEAN_MAX_OFFSET = 0.48
LEAN_MAX_ROLL = 11.0
LEAN_SPEED = 10.0
LEAN_WALL_MARGIN = 0.14

# Kollision
SKIN_WIDTH = 0.05
GRAVITY = 20.0
GROUND_RAY_EXTRA = 0.15

# Interaktion & Türen
INTERACT_DISTANCE = 2.4
DOOR_OPEN_ANGLE = 95.0       # Grad
DOOR_PEEK_ANGLE = 24.0       # Grad (taktischer Spalt)
DOOR_SWING_SPEED = 7.5       # Öffnungs-/Schließgeschwindigkeit

# Waffe / Nicht-tödliche Ausrüstung (Platzhalter)
WEAPON_NAME = "NW-9X Taser/Beanbag"
WEAPON_MAG_SIZE = 12
WEAPON_FIRE_COOLDOWN = 0.24
WEAPON_RELOAD_TIME = 1.45
WEAPON_RANGE = 35.0
WEAPON_STUN_DAMAGE = 35.0    # Nicht-tödlicher Betäubungswert für spätere KI
WEAPON_HIP_POS = (0.28, -0.24, 0.56)
WEAPON_ADS_POS = (0.0, -0.145, 0.48)
WEAPON_RECOIL_PITCH = 2.6
WEAPON_RECOIL_YAW = 0.9
WEAPON_RECOIL_KICK_Z = -0.07
WEAPON_ADS_SPEED = 14.0
WEAPON_RECOIL_RETURN = 12.0

# Verdächtigen-KI & Festnahme
SUSPECT_MAX_HP = 100.0
SUSPECT_VISION_RANGE = 11.5
SUSPECT_FOV_COS = 0.35           # ~70° Halbwinkel
SUSPECT_STUN_MAX = 100.0
SUSPECT_COMPLIANCE_GAIN = 45.0   # Wie stark ein Zuruf [V] die Aufgabe fördert
SUSPECT_ARREST_DISTANCE = 2.3
SUSPECT_TURN_SPEED = 6.0

# Waffe der Verdächtigen (Platzhalter)
SUSPECT_HAS_WEAPON_DEFAULT = True
SUSPECT_REACTION_DELAY = 0.95    # Sekunden bis zum ersten Schuss nach Sichtkontakt
SUSPECT_FIRE_INTERVAL = 1.15     # Sekunden zwischen Schüssen
SUSPECT_WEAPON_RANGE = 16.0
SUSPECT_HIT_CHANCE = 0.55        # Trefferwahrscheinlichkeit bei freier Sichtlinie
SUSPECT_DAMAGE = 34.0            # Schaden pro Treffer gegen Spieler / KI-Team

# Zivilisten (NICHT abschießen)
CIVILIAN_MAX_HP = 100.0
CIVILIAN_SAFE_DISTANCE = 2.6
CIVILIAN_SHOT_HP_LOSS = 50.0

# KI-Team (Nordwacht)
SQUAD_MAX_HP = 100.0
SQUAD_MOVE_SPEED = 3.1
SQUAD_FOLLOW_DISTANCE = 2.1
SQUAD_YELL_COOLDOWN = 2.6
SQUAD_ARREST_RANGE = 2.2
SQUAD_STUN_DAMAGE = 35.0         # nicht-tödlich, wie beim Spieler
SQUAD_HIT_CHANCE = 0.7
SQUAD_FIRE_INTERVAL = 0.6
SQUAD_HIDE_TIME = 1.3            # Sekunden geduckt
SQUAD_PEEK_TIME = 0.9            # Sekunden aufgerichtet zum Schießen
SQUAD_CROUCH_HIT_FACTOR = 0.5    # Trefferchance gegen ihn, wenn geduckt

# Gebäude: Räume als (x_min, x_max, z_min, z_max) und Sicherungspunkt je Raum
PLAYER_SPAWN = (0.0, 0.0, -10.5)
ROOMS = {
    "eingang": (-10, 10, -13, -8),
    "buero": (-10, -2, -8, 2),
    "korridor": (-2, 2, -8, 2),
    "lager": (2, 10, -8, 2),
    "halle": (-10, 10, 2, 12),
}
SQUAD_CLEAR_POINTS = {
    "eingang": (0.0, 0.0, -10.0),
    "buero": (-4.5, 0.0, -2.0),
    "korridor": (0.0, 0.0, -2.0),
    "lager": (3.8, 0.0, -2.5),
    "halle": (0.0, 0.0, 3.8),
}

# Einsatz-Wertung (S bis F)
SCORE_PER_ARREST = 350
SCORE_PER_CIVILIAN_SAFE = 120
SCORE_PER_HIT = 25
PENALTY_MISS_SHOT = 10
PENALTY_EXCESS_SHOT_SURRENDERED = 40
PENALTY_CIVILIAN_SHOT = 450
MAX_CIVILIAN_SHOTS_BEFORE_FAIL = 3
MISSION_PAR_TIME = 180.0         # Sekunden für Zeitbonus
SCORE_TIME_BONUS_MAX = 150
GRADE_THRESHOLDS = (
    ("S", 1700),
    ("A", 1430),
    ("B", 1170),
    ("C", 900),
    ("D", 600),
)