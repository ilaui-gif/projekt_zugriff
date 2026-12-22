# level.py — Einsatzgebäude: Eingang, Korridor, Büro, Lager, Halle

from ursina import Entity, color, Vec3
from door import TacticalDoor
from suspect import SuspectAI
from squad import SquadMate
from civilian import CivilianAI
import config

WALL_H, WALL_T = 3.0, 0.25
DOOR_W, DOOR_H, FRAME_T = 1.1, 2.15, 0.08


def _box(entities, pos, scale, col, parent=None):
    e = Entity(model='cube', position=pos, scale=scale, color=col, collider='box')
    if parent is None:
        entities.append(e)
    else:
        e.parent = parent   # Kinder verschwinden beim destroy() des Elternteils
    return e


def _wall(entities, axis, fixed, start, end, gaps=()):
    """Wand entlang 'x' oder 'z' mit Aussparungen für Türen."""
    col = color.rgb32(165, 168, 175)
    edges = [start]
    for g in sorted(gaps):
        edges += [g - DOOR_W / 2, g + DOOR_W / 2]
    edges.append(end)
    for a, b in zip(edges[::2], edges[1::2]):
        mid, length = (a + b) / 2, b - a
        if axis == 'x':
            _box(entities, (mid, WALL_H / 2, fixed), (length, WALL_H, WALL_T), col)
        else:
            _box(entities, (fixed, WALL_H / 2, mid), (WALL_T, WALL_H, length), col)


def _door(entities, x, z, rot, locked=False):
    """Rahmen + Sturz + Tür. Die Tür schwingt in Blickrichtung von rot."""
    # Eigener Pivot, weil TacticalDoor.update() die eigene rotation_y überschreibt
    pivot = Entity(position=(x, 0, z), rotation_y=rot)
    entities.append(pivot)
    lintel = WALL_H - DOOR_H
    frame_col = color.rgb32(55, 58, 64)
    _box(entities, (0, DOOR_H + lintel / 2, 0), (DOOR_W, lintel, WALL_T), color.rgb32(140, 145, 152), pivot)
    for sx in (-1, 1):
        _box(entities, (sx * (DOOR_W - FRAME_T) / 2, DOOR_H / 2, 0), (FRAME_T, DOOR_H, WALL_T + 0.08), frame_col, pivot)
    return TacticalDoor(
        hinge_pos=(-DOOR_W / 2 + FRAME_T, 0, 0),
        width=DOOR_W - 2 * FRAME_T,
        height=DOOR_H - FRAME_T,
        swing_dir=-1,
        locked=locked,
        door_color=color.rgb32(120, 60, 50) if locked else color.rgb32(92, 72, 56),
        parent=pivot,
    )


def build_test_level():
    """Baut das Gebäude mit Verdächtigen, KI-Team und Zivilisten."""
    entities = []
    _box(entities, (0, -0.1, -0.5), (20, 0.2, 25), color.rgb32(70, 74, 78))
    _box(entities, (0, WALL_H + 0.1, -0.5), (20, 0.2, 25), color.rgb32(110, 114, 118))

    # Außenwände
    _wall(entities, 'x', -13, -10, 10)
    _wall(entities, 'x', 12, -10, 10)
    _wall(entities, 'z', -10, -13, 12)
    _wall(entities, 'z', 10, -13, 12)
    # Innenwände
    _wall(entities, 'x', -8, -10, 10, gaps=(0,))
    _wall(entities, 'x', 2, -10, 10, gaps=(-7, 0, 7))
    _wall(entities, 'z', -2, -8, 2, gaps=(-3,))
    _wall(entities, 'z', 2, -8, 2, gaps=(-1,))

    # (Raum A, Raum B, Tür, Wegpunkt in A, Wegpunkt in B)
    doors = [
        ("eingang", "korridor", _door(entities, 0, -8, 0), (0, -9), (0, -7)),
        ("korridor", "buero", _door(entities, -2, -3, -90), (-1.1, -3), (-2.9, -3)),
        ("korridor", "lager", _door(entities, 2, -1, 90), (1.1, -1), (2.9, -1)),
        ("korridor", "halle", _door(entities, 0, 2, 0), (0, 1.1), (0, 2.9)),
        ("buero", "halle", _door(entities, -7, 2, 0), (-7, 1.1), (-7, 2.9)),
        ("lager", "halle", _door(entities, 7, 2, 0, locked=True), (7, 1.1), (7, 2.9)),
    ]

    # Deckung & Sichtblocker: (x, z, Breite, Höhe, Tiefe)
    wood, metal, stone = color.rgb32(110, 95, 80), color.rgb32(95, 105, 95), color.rgb32(120, 100, 100)
    cover = (
        (-1.55, -5.5, 0.6, 1.1, 1.2, metal),   # Korridor: Schrank
        (-6.0, -4.5, 1.8, 1.0, 0.8, wood),     # Büro: Schreibtisch
        (-8.0, -2.5, 0.5, 2.2, 2.0, wood),     # Büro: Aktenregal
        (5.5, -4.5, 0.6, 2.4, 3.0, metal),     # Lager: Regal
        (7.0, -1.0, 1.4, 1.1, 1.4, wood),      # Lager: Kisten
        (0.0, 5.5, 2.4, 2.2, 0.35, wood),      # Halle: Trennwand vor der Haupttür
        (-4.0, 6.5, 1.8, 1.1, 0.6, metal),     # Halle: Deckung links
        (4.0, 5.0, 1.8, 1.1, 0.6, metal),      # Halle: Deckung rechts
        (2.8, 9.5, 0.8, 3.0, 0.8, stone),      # Halle: Säule
        (-3.5, 0.3, 1.0, 1.1, 0.6, wood),      # Büro: Kommode
        (3.6, -5.3, 1.0, 1.1, 0.8, wood),      # Lager: Kiste vorne
    )
    for x, z, w, h, d, col in cover:
        _box(entities, (x, h / 2, z), (w, h, d), col)

    suspects = [
        SuspectAI(position=(-8.8, 0, -1.0), name="Verdächtiger 01", rotation_y=110),
        SuspectAI(position=(7.8, 0, -5.8), name="Verdächtiger 02", rotation_y=-50),
        SuspectAI(position=(-3.5, 0, 9.5), name="Verdächtiger 03", rotation_y=160),
        SuspectAI(position=(6.0, 0, 8.0), name="Verdächtiger 04", rotation_y=-150, start_compliance=35.0),
    ]
    civilians = [
        CivilianAI(position=(-5.0, 0, -6.5), name="Zivilist 01", rotation_y=60),
        CivilianAI(position=(8.5, 0, 0.8), name="Zivilist 02", rotation_y=-90),
        CivilianAI(position=(1.2, 0, 9.0), name="Zivilist 03", rotation_y=180),
    ]
    mate = SquadMate(position=(-1.2, 0, -11.8), name="Nordwacht-02")
    mate.doors = doors
    # Niedrige Deckung: geduckt sicher, stehend darüber schießen
    for x, z, w, h, d, _ in cover:
        if h <= 1.2:
            mate.cover_points += [
                Vec3(x - w / 2 - 0.45, 0, z), Vec3(x + w / 2 + 0.45, 0, z),
                Vec3(x, 0, z - d / 2 - 0.45), Vec3(x, 0, z + d / 2 + 0.45),
            ]

    entities += [d[2] for d in doors] + suspects + civilians + [mate]
    return entities, suspects, [mate], civilians
