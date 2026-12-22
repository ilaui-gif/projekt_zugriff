# main.py — Startpunkt für "Projekt Zugriff" (Einheit Nordwacht)

from ursina import (
    Ursina, window, mouse, camera, color, Text, Entity, Button,
    AmbientLight, DirectionalLight, Vec3, time, destroy, scene, distance, raycast, application
)
import config
from level import build_test_level
from player import TacticalPlayer
from squad import room_at
from scoring import MissionEvaluator


app = Ursina(
    title=config.WINDOW_TITLE,
    fullscreen=config.WINDOW_FULLSCREEN,
    vsync=config.WINDOW_VSYNC,
    borderless=False
)

window.color = color.rgb32(20, 22, 26)
window.exit_button.visible = False
window.fps_counter.enabled = True

AmbientLight(color=color.rgba32(165, 170, 180, 255))
sun = DirectionalLight(shadows=False)
sun.look_at(Vec3(1, -2, -1))

# HUD-Elemente (alle sauber auf camera.ui mit getrennten z-Ebenen)
status_text = Text(text='', position=(-0.86, 0.46), scale=0.88, color=color.rgb32(220, 225, 230))
hp_label = Text(text='HP 100', position=(-0.86, 0.39), scale=0.85, color=color.rgb32(110, 235, 155))

hp_bar_bg = Entity(
    parent=camera.ui,
    model='quad',
    origin=(-0.5, 0),
    position=(-0.76, 0.375),
    scale=(0.30, 0.03),
    color=color.rgba32(25, 28, 34, 220),
    z=-0.01
)
hp_bar_fill = Entity(
    parent=camera.ui,
    model='quad',
    origin=(-0.5, 0),
    position=(-0.76, 0.375),
    scale=(0.30, 0.022),
    color=color.rgb32(85, 220, 135),
    z=-0.02
)

squad_text = Text(text='', position=(-0.86, 0.31), scale=0.82, color=color.rgb32(125, 195, 255))
ammo_text = Text(text='', position=(0.44, -0.42), scale=1.05, color=color.rgb32(150, 225, 255))
prompt_text = Text(text='', origin=(0, 0), position=(0, -0.18), scale=1.0, color=color.rgb32(245, 220, 130))
hit_text = Text(text='', origin=(0, 0), position=(0, 0.08), scale=0.9, color=color.rgb32(120, 235, 255))
callout_text = Text(text='', origin=(0, 0), position=(0, 0.24), scale=0.95, color=color.rgb32(255, 235, 150))
crosshair = Text(text='+', origin=(0, 0), position=(0, 0), scale=1.1, color=color.rgba32(255, 255, 255, 170))

damage_overlay = Entity(
    parent=camera.ui,
    model='quad',
    scale=(2.2, 1.4),
    color=color.rgba32(220, 35, 35, 0),
    enabled=False,
    z=-0.05
)

report_panel = Entity(
    parent=camera.ui,
    model='quad',
    scale=(1.15, 0.72),
    color=color.rgba32(14, 18, 24, 232),
    enabled=False,
    z=-0.12
)
report_text = Text(
    parent=report_panel,
    text='',
    origin=(0, 0),
    position=(0, 0.03),
    scale=0.92,
    color=color.rgb32(235, 240, 245),
    z=-0.02
)

level_entities = []
suspects = []
squad = []
civilians = []
player = None
evaluator = None
callout_timer = 0.0
report_shown = False
looked_civilian = None
looked_civilian_dist = 999.0


def show_callout(msg: str, duration: float = 2.0):
    global callout_timer
    callout_text.text = msg
    callout_timer = duration


def _destroy_tree(ent):
    # destroy() lässt in Ursina 8.3 Kind-Entities (samt Collider) zurück
    for child in list(ent.children):
        _destroy_tree(child)
    destroy(ent)


def _clear_world():
    global player
    # Offene invoke()-Timer (Mündungsfeuer, Marker) träfen sonst gelöschte Entities
    for seq in list(application.sequences):
        seq.kill()
    for s in suspects:
        if s.weapon_dropped:     # gedroppte Waffe hängt nicht mehr am Verdächtigen
            _destroy_tree(s.weapon_pivot)

    for ent in level_entities:
        _destroy_tree(ent)
    level_entities.clear()
    suspects.clear()
    squad.clear()
    civilians.clear()

    if player is not None:
        try:
            camera.parent = scene
            camera.position = Vec3(0, 0, -10)
            camera.rotation = Vec3(0, 0, 0)
        except Exception:
            pass
        if hasattr(player, "weapon") and player.weapon is not None:
            try:
                _destroy_tree(player.weapon)
            except Exception:
                pass
        try:
            _destroy_tree(player)
        except Exception:
            pass
        player = None

    for ent in list(scene.entities):
        if ent.parent == scene and ent.model and ent.model.name == 'sphere':  # Einschussmarker
            try:
                destroy(ent)
            except Exception:
                pass


def _on_restart_clicked():
    start_mission()


def _on_civilian_shot(civ):
    if evaluator is None or evaluator.status != "ACTIVE":
        return
    show_callout(
        f"REGELVERSTOSS: {civ.civilian_name} getroffen! (-{config.PENALTY_CIVILIAN_SHOT} Pkt)",
        duration=2.4
    )
    if evaluator.civilian_shots >= config.MAX_CIVILIAN_SHOTS_BEFORE_FAIL:
        evaluator.fail_mission("Zu viele Regelverstöße gegen Zivilisten")
        _open_end_screen(is_death=False)


def _build_analysis_lines(rep) -> str:
    notes = []
    if rep.civilian_shots == 0:
        notes.append("Keine Zivilisten verletzt")
    else:
        notes.append(f"REGELVERSTOSS: {rep.civilian_shots}x Zivilist getroffen")

    if rep.accuracy >= 75.0:
        notes.append("Präziser Waffeneinsatz")
    elif rep.accuracy >= 45.0:
        notes.append("Solide Trefferquote")
    else:
        notes.append("Hoher Munitionsverbrauch")

    if rep.elapsed_seconds <= config.MISSION_PAR_TIME:
        notes.append("Unter Richtzeit")

    mate_hp = int(squad[0].hp) if squad else 0
    mate_max = int(squad[0].max_hp) if squad else 100
    player_hp = int(player.hp) if player else 0
    player_max = int(player.max_hp) if player else 100

    return (
        f"Festnahmen: {rep.restrained}/{rep.total_suspects}   |   "
        f"Zivilisten sicher: {rep.civilians_safe}/{rep.total_civilians}   |   "
        f"Zivilisten-Treffer: {rep.civilian_shots}\n"
        f"Schüsse/Treffer: {rep.shots_fired}/{rep.shots_hit} ({rep.accuracy:.1f}%)   |   "
        f"Zeit: {rep.elapsed_seconds:.1f}s   |   Punkte: {rep.score}\n"
        f"Operator HP: {player_hp}/{player_max}   |   Nordwacht-02 HP: {mate_hp}/{mate_max}\n"
        f"Analyse: " + " • ".join(notes)
    )


death_screen = Entity(
    parent=camera.ui,
    model='quad',
    scale=(2.0, 1.2),
    color=color.rgba32(28, 8, 10, 240),
    enabled=False,
    z=-0.16
)
death_title = Text(
    parent=death_screen,
    text='OPERATOR AUSGESCHALTET',
    origin=(0, 0),
    position=(0, 0.22),
    scale=1.35,
    color=color.rgb32(245, 75, 85),
    z=-0.02
)
death_stats = Text(
    parent=death_screen,
    text='',
    origin=(0, 0),
    position=(0, 0.02),
    scale=0.92,
    color=color.rgb32(235, 225, 225),
    z=-0.02
)
death_restart_button = Button(
    parent=death_screen,
    text='NEU STARTEN',
    scale=(0.26, 0.08),
    position=(0, -0.24),
    z=-0.03,
    color=color.rgb32(185, 45, 55),
    highlight_color=color.rgb32(220, 65, 75),
    pressed_color=color.rgb32(130, 30, 38),
    text_color=color.white,
    on_click=_on_restart_clicked
)

win_screen = Entity(
    parent=camera.ui,
    model='quad',
    scale=(2.0, 1.2),
    color=color.rgba32(10, 24, 22, 242),
    enabled=False,
    z=-0.16
)
win_header = Entity(
    parent=win_screen,
    model='quad',
    scale=(1.25, 0.14),
    position=(0, 0.31),
    color=color.rgba32(24, 62, 54, 235),
    z=-0.02
)
win_title = Text(
    parent=win_screen,
    text='EINSATZ ERFOLGREICH — NORDWACHT GESICHERT',
    origin=(0, 0),
    position=(0, 0.31),
    scale=1.12,
    color=color.rgb32(115, 245, 190),
    z=-0.03
)
win_grade = Text(
    parent=win_screen,
    text='WERTUNG: S',
    origin=(0, 0),
    position=(0, 0.17),
    scale=1.45,
    color=color.rgb32(90, 240, 175),
    z=-0.03
)
win_analysis = Text(
    parent=win_screen,
    text='',
    origin=(0, 0),
    position=(0, -0.04),
    scale=0.88,
    color=color.rgb32(225, 238, 235),
    z=-0.03
)
win_restart_button = Button(
    parent=win_screen,
    text='NEU STARTEN',
    scale=(0.28, 0.082),
    position=(0, -0.31),
    z=-0.03,
    color=color.rgb32(38, 138, 108),
    highlight_color=color.rgb32(55, 175, 138),
    pressed_color=color.rgb32(26, 98, 76),
    text_color=color.white,
    on_click=_on_restart_clicked
)


def _handle_player_hit(suspect, damage: float):
    if evaluator is None or evaluator.status != "ACTIVE" or player is None:
        return
    player.take_damage(damage, source_name=suspect.suspect_name)
    show_callout(f"TREFFER ({suspect.suspect_name}): -{int(damage)} HP", duration=1.2)
    if player.is_downed:
        evaluator.fail_mission(f"Ausgeschaltet durch {suspect.suspect_name} (Kein Respawn)")
        _open_end_screen(is_death=True)


def _on_player_downed(source_name: str):
    if evaluator is not None and evaluator.status == "ACTIVE":
        evaluator.fail_mission(f"Ausgeschaltet durch {source_name} (Kein Respawn)")
    _open_end_screen(is_death=True)


def _open_end_screen(is_death: bool = False):
    global report_shown
    if report_shown:
        return
    report_shown = True
    mouse.locked = False
    damage_overlay.enabled = False
    if player is not None and hasattr(player, "weapon"):
        player.weapon.set_aiming(False)
    crosshair.enabled = False

    rep = evaluator.build_report(suspects, civilians)

    if is_death or (player is not None and player.is_downed):
        death_stats.text = (
            f"Ursache: {rep.reason}   |   Wertung: {rep.grade}\n"
            f"Festnahmen: {rep.restrained}/{rep.total_suspects}   |   "
            f"Zivilisten-Treffer: {rep.civilian_shots}   |   Zeit: {rep.elapsed_seconds:.1f}s"
        )
        death_screen.enabled = True
        return

    grade_colors = {
        "S": color.rgb32(90, 240, 175),
        "A": color.rgb32(120, 215, 255),
        "B": color.rgb32(235, 220, 110),
        "C": color.rgb32(240, 175, 95),
        "D": color.rgb32(235, 115, 95),
        "F": color.rgb32(235, 65, 75),
    }

    if rep.status == "COMPLETED":
        grade_col = grade_colors.get(rep.grade, color.rgb32(115, 245, 190))
        win_grade.color = grade_col
        win_grade.text = f"WERTUNG: {rep.grade}"
        win_analysis.text = _build_analysis_lines(rep)
        win_screen.enabled = True
        return

    report_text.color = grade_colors.get(rep.grade, color.white)
    report_text.text = (
        f"PROJEKT ZUGRIFF // NORDWACHT — EINSATZBERICHT\n"
        f"Status: {rep.status} ({rep.reason})\n"
        f"WERTUNG: {rep.grade}   |   Punkte: {rep.score}\n\n"
        f"Festnahmen: {rep.restrained}/{rep.total_suspects}\n"
        f"Zivilisten sicher: {rep.civilians_safe}/{rep.total_civilians} (Treffer: {rep.civilian_shots})\n"
        f"Schüsse / Treffer: {rep.shots_fired} / {rep.shots_hit} ({rep.accuracy:.1f}%)\n"
        f"Einsatzzeit: {rep.elapsed_seconds:.1f}s\n\n"
        f"[ENTER] Neuer Einsatz (kein Respawn)"
    )
    report_panel.enabled = True


def start_mission():
    global player, evaluator, callout_timer, report_shown, looked_civilian, looked_civilian_dist
    _clear_world()

    entities, loaded_suspects, loaded_squad, loaded_civilians = build_test_level()
    for s in loaded_suspects:
        s.on_player_hit = _handle_player_hit
    for c in loaded_civilians:
        c.on_shot = _on_civilian_shot

    level_entities.extend(entities)
    suspects.extend(loaded_suspects)
    squad.extend(loaded_squad)
    civilians.extend(loaded_civilians)

    player = TacticalPlayer(position=config.PLAYER_SPAWN, on_downed=_on_player_downed)
    evaluator = MissionEvaluator(total_suspects=len(suspects), total_civilians=len(civilians))
    callout_timer = 0.0
    report_shown = False
    looked_civilian = None
    looked_civilian_dist = 999.0
    report_panel.enabled = False
    death_screen.enabled = False
    win_screen.enabled = False
    damage_overlay.enabled = False
    callout_text.text = ''
    hit_text.text = ''
    prompt_text.text = ''
    show_callout("EINSATZ GESTARTET — Festnehmen, Zivilisten schonen")


def _update_looked_civilian():
    global looked_civilian, looked_civilian_dist
    looked_civilian = None
    looked_civilian_dist = 999.0

    cam_pos = camera.world_position
    cam_fwd = camera.forward
    best_civ = None
    best_dist = config.SUSPECT_VISION_RANGE

    for civ in civilians:
        target = civ.world_position + Vec3(0, 1.35, 0)
        delta = target - cam_pos
        dist = delta.length()
        if dist <= 0.01 or dist > best_dist:
            continue
        if cam_fwd.dot(delta / dist) > 0.96:
            # Sichtprüfung: nicht durch Wände oder Türen interagieren
            to_body = civ.body.world_position - cam_pos
            hit = raycast(cam_pos, to_body.normalized(), distance=to_body.length(), ignore=(player,), debug=False)
            if hit.hit and getattr(hit.entity, "civilian_owner", None) is not civ:
                continue
            best_dist = dist
            best_civ = civ

    if best_civ is not None:
        looked_civilian = best_civ
        looked_civilian_dist = distance(player.world_position, best_civ.world_position)


def input(key):
    if evaluator is None:
        return

    if evaluator.status != "ACTIVE":
        if key == 'enter':
            start_mission()
        return

    if key == 'escape':
        mouse.locked = not mouse.locked
    elif key == 'k':
        evaluator.fail_mission("Manueller Abbruch")
        _open_end_screen(is_death=False)
    elif not mouse.locked:
        return

    if key == '1':
        show_callout(squad[0].issue_order("follow"))
    elif key == '2':
        # Ziel: Raum hinter der angeschauten Tür, sonst der eigene
        room = room_at(player.world_position)
        for a, b, door, _, _ in squad[0].doors:
            if door is player.looked_door:
                room = b if room == a else a
        show_callout(squad[0].issue_order("clear", room))
    elif key == '3':
        show_callout(squad[0].issue_order("arrest"))
    elif key == 'f':
        if looked_civilian is not None and looked_civilian_dist <= config.CIVILIAN_SAFE_DISTANCE:
            if looked_civilian.secure():
                show_callout(f"{looked_civilian.civilian_name} GESICHERT")
        elif player.looked_suspect is not None and player.looked_suspect.state == "surrendered":
            if player.looked_suspect_dist <= config.SUSPECT_ARREST_DISTANCE:
                if player.looked_suspect.restrain():
                    show_callout(f"{player.looked_suspect.suspect_name} FESTGENOMMEN")
            else:
                show_callout("Zu weit entfernt zum Festnehmen")
        elif player.looked_door is not None:
            player.looked_door.interact_primary()
    elif key == 'g' and player.looked_door is not None:
        player.looked_door.interact_peek()
    elif key == 'v':
        if looked_civilian is not None:
            show_callout(looked_civilian.calm_down())
        elif player.looked_suspect is not None:
            show_callout(player.looked_suspect.yell_compliance())
        else:
            show_callout("Nordwacht: Hände hoch!")
    elif key == 'r':
        player.weapon.reload()
    elif key == 'left mouse down':
        hit = player.weapon.try_fire()
        evaluator.record_shot(hit.entity if hit is not None else None)
    elif key == 'right mouse down':
        player.weapon.set_aiming(True)
    elif key == 'right mouse up':
        player.weapon.set_aiming(False)


def update():
    global callout_timer
    if player is None or evaluator is None:
        return

    dt = time.dt

    if evaluator.status == "ACTIVE":
        for s in suspects:
            s.update_ai(player, dt, squad)
        for c in civilians:
            c.update_civ(dt)
        for mate in squad:
            mate.update_squad(player, suspects, dt)

        _update_looked_civilian()

        evaluator.tick(dt, suspects)
        if evaluator.status != "ACTIVE":
            _open_end_screen(is_death=player.is_downed)

    hp_ratio = max(0.0, min(1.0, player.hp / player.max_hp))
    hp_bar_fill.scale_x = 0.30 * hp_ratio
    hp_label.text = f"HP {int(player.hp)}/{int(player.max_hp)}"
    hp_bar_fill.color = color.rgb32(85, 220, 135) if hp_ratio > 0.5 else (
        color.rgb32(235, 185, 70) if hp_ratio > 0.25 else color.rgb32(230, 70, 70)
    )

    if player.damage_flash > 0:
        damage_overlay.enabled = True
        damage_overlay.color = color.rgba32(220, 35, 35, int(player.damage_flash * 95))
    else:
        damage_overlay.enabled = False

    restrained_count = sum(1 for s in suspects if s.state == "restrained")
    civ_safe_count = sum(
        1 for c in civilians
        if c.state == "secured" or (c.state != "injured" and c.shots_taken == 0)
    )
    stance = "DUCKEN" if player.is_crouching else ("LEISE" if player.is_quiet else "GEHEN")
    lean = "LINKS" if player.current_lean < -0.05 else ("RECHTS" if player.current_lean > 0.05 else "MITTE")
    aim = "ZIELEN" if player.weapon.is_aiming else "HÜFTE"
    status_text.text = (
        f"Nordwacht | {stance} | Lehnen: {lean} | {aim} | "
        f"Festnahmen: {restrained_count}/{len(suspects)} | Ziv: {civ_safe_count}/{len(civilians)} | "
        f"{evaluator.elapsed_seconds:.1f}s | ESC"
    )

    mate = squad[0]
    squad_text.text = (
        f"{mate.mate_name} [HP {int(mate.hp)}/{int(mate.max_hp)}] [{mate.ORDERS[mate.order]}]: {mate.last_action}  "
        f"(1: Folgen | 2: Raum sichern | 3: Festnehmen)"
    )

    w = player.weapon
    if w.is_reloading:
        ammo_text.text = f"{config.WEAPON_NAME}\nNACHLADEN..."
    else:
        ammo_text.text = f"{config.WEAPON_NAME}\n{w.ammo} / {w.reserve_ammo}"

    if evaluator.status == "ACTIVE":
        if looked_civilian is not None:
            prompt_text.text = looked_civilian.get_prompt(looked_civilian_dist)
        elif player.looked_suspect is not None:
            prompt_text.text = player.looked_suspect.get_prompt(player.looked_suspect_dist)
        elif player.looked_door is not None:
            prompt_text.text = player.looked_door.get_prompt()
        else:
            prompt_text.text = ''
    else:
        prompt_text.text = ''

    hit_text.text = w.last_hit_label
    crosshair.enabled = (evaluator.status == "ACTIVE") and (not w.is_aiming)

    if callout_timer > 0:
        callout_timer = max(0.0, callout_timer - dt)
        if callout_timer == 0:
            callout_text.text = ''


start_mission()
app.run()