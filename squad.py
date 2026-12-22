# squad.py — KI-Teammitglied für "Projekt Zugriff" (Nordwacht)

from ursina import Entity, color, raycast, lerp, lerp_angle, Vec3, distance, invoke
import math
import random
import config


def room_at(pos):
    for name, (x0, x1, z0, z1) in config.ROOMS.items():
        if x0 <= pos.x < x1 and z0 <= pos.z < z1:
            return name
    return None


class SquadMate(Entity):
    ORDERS = {
        "follow": "FOLGEN",
        "clear": "RAUM SICHERN",
        "arrest": "FESTNEHMEN",
    }

    def __init__(self, position=(-1.2, 0, -4.5), name="Nordwacht-02", **kwargs):
        super().__init__(position=position, **kwargs)
        self.mate_name = name
        self.order = "follow"
        self.doors = []           # setzt level.py
        self.cover_points = []    # setzt level.py
        self.crouched = False
        self.current_height = 1.65    # Augenhöhe, liest SuspectAI
        self.threat = None
        self.cover = None
        self.combat_memory = 0.0
        self.peeking = False
        self.phase_timer = 0.0
        self.fire_cooldown = 0.0
        self.clear_room = None
        self.waiting_at_door = False
        self.yell_cooldown = 0.0
        self.last_action = "Bereit"

        self.max_hp = config.SQUAD_MAX_HP
        self.hp = config.SQUAD_MAX_HP
        self.is_downed = False

        self.body = Entity(
            parent=self,
            model='cube',
            scale=(0.56, 1.18, 0.34),
            position=(0, 1.18, 0),
            color=color.rgb32(55, 115, 175),
            collider='box'
        )
        self.head = Entity(
            parent=self,
            model='sphere',
            scale=(0.30, 0.34, 0.30),
            position=(0, 1.96, 0),
            color=color.rgb32(190, 205, 220)
        )
        self.visor = Entity(
            parent=self,
            model='cube',
            scale=(0.32, 0.10, 0.12),
            position=(0, 1.98, 0.14),
            color=color.rgb32(95, 215, 255)
        )
        self.gun = Entity(
            parent=self,
            model='cube',
            scale=(0.07, 0.11, 0.44),
            position=(0.34, 1.32, 0.3),
            color=color.rgb32(34, 36, 40)
        )
        self.flash = Entity(
            parent=self,
            model='sphere',
            scale=0.12,
            position=(0.34, 1.34, 0.58),
            color=color.rgb32(90, 210, 255),
            enabled=False
        )

    def take_damage(self, amount: float):
        if self.is_downed:
            return
        self.hp = max(0.0, self.hp - max(0.0, amount))
        self.body.color = color.rgb32(225, 120, 120)
        if self.hp <= 0.0:
            self.is_downed = True
            self.last_action = "AUSSER GEFECHT"
            self.body.color = color.rgb32(75, 80, 88)
            self.body.y, self.body.scale_y = 0.25, 0.4   # liegt am Boden
            self.head.y = self.visor.y = self.gun.y = 0.55
            self.flash.enabled = False

    def _first_door(self, start, goal, open_only):
        queue, seen = [(start, None)], {start}
        for room, first in queue:
            for a, b, door, pa, pb in self.doors:
                for here, there, near, far in ((a, b, pa, pb), (b, a, pb, pa)):
                    if here != room or there in seen or door.locked or (open_only and door.state != "open"):
                        continue
                    step = first or (door, near, far)
                    if there == goal:
                        return step
                    seen.add(there)
                    queue.append((there, step))
        return None

    def _go_to(self, target: Vec3, dt: float, stop_dist: float):
        """Wie _move_toward, aber durch offene Türen statt gegen Wände."""
        self.waiting_at_door = False
        here, goal = room_at(self.world_position), room_at(target)
        if here == goal:
            return self._move_toward(target, dt, stop_dist)
        step = self._first_door(here, goal, True) or self._first_door(here, goal, False)
        if step is None:
            return False
        door, near, far = step
        near, far = Vec3(near[0], 0, near[1]), Vec3(far[0], 0, far[1])
        if door.state != "open":
            moved = self._move_toward(near, dt, 0.15)
            self.waiting_at_door = not moved
            return moved
        lane = far - near
        rel = self.world_position - near
        rel.y = 0
        t = rel.dot(lane) / lane.dot(lane)
        in_lane = t > -0.1 and (rel - lane * t).length() < 0.25
        return self._move_toward(far if in_lane else near, dt, 0.1)

    def issue_order(self, order_key: str, clear_room=None):
        if self.is_downed:
            return f"{self.mate_name} ist außer Gefecht."
        if order_key in self.ORDERS:
            self.order = order_key
            self.clear_room = clear_room or room_at(self.world_position)
            self.last_action = f"Befehl: {self.ORDERS[order_key]}"
            return self.last_action
        return "Unbekannter Befehl"

    def _move_toward(self, target_pos: Vec3, dt: float, stop_dist: float = 0.4):
        delta = target_pos - self.world_position
        delta.y = 0
        dist = delta.length()
        if dist <= stop_dist:
            return False

        direction = delta.normalized()
        target_yaw = math.degrees(math.atan2(direction.x, direction.z))
        self.rotation_y = lerp(self.rotation_y, target_yaw, min(1.0, dt * 8.0))

        step = min(dist - stop_dist, config.SQUAD_MOVE_SPEED * dt)
        if step <= 1e-4:
            return False

        origin = self.world_position + Vec3(0, 0.85, 0)
        for angle in (0, 35, -35, 70, -70, 95, -95):   # Deckung umgehen
            c, n = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            d = Vec3(direction.x * c + direction.z * n, 0, direction.z * c - direction.x * n)
            hit = raycast(
                origin,
                d,
                distance=step + config.PLAYER_RADIUS + config.SKIN_WIDTH,
                ignore=(self, self.body, self.head, self.visor),
                debug=False
            )
            if not hit.hit:
                self.position += d * step
                return True
        return False

    def _find_nearest_surrendered(self, suspects):
        candidates = [s for s in suspects if s.state == "surrendered"]
        if not candidates:
            return None
        return min(candidates, key=lambda s: distance(self.world_position, s.world_position))

    def _find_threat(self, suspects):
        threats = [s for s in suspects if s.state in ("alerted", "idle")]
        if not threats:
            return None
        return min(threats, key=lambda s: distance(self.world_position, s.world_position))

    def _ray(self, origin, end):
        delta = end - origin
        return raycast(origin, delta.normalized(), distance=delta.length(),
                       ignore=(self, self.body), debug=False)

    def _can_see(self, s):
        """Sicht aus stehender Augenhöhe."""
        if distance(self.world_position, s.world_position) > config.SUSPECT_VISION_RANGE:
            return False
        hit = self._ray(self.world_position + Vec3(0, 1.65, 0), s.body.world_position)
        return not hit.hit or getattr(hit.entity, "suspect_owner", None) is s

    def _pick_cover(self, threat):
        """Nächster Punkt im Raum, an dem er geduckt nicht zu sehen ist."""
        room = room_at(self.world_position)
        x0, x1, z0, z1 = config.ROOMS[room]
        eye = threat.world_position + Vec3(0, 1.65, 0)
        best, best_walk = None, 5.0
        for p in self.cover_points:
            if not (x0 + 0.45 <= p.x <= x1 - 0.45 and z0 + 0.45 <= p.z <= z1 - 0.45):
                continue
            walk = distance(self.world_position, p)
            if walk > best_walk or distance(p, threat.world_position) < 1.5:
                continue
            if not self._ray(eye, p + Vec3(0, 0.85, 0)).hit:
                continue
            peek = self._ray(p + Vec3(0, 1.65, 0), threat.body.world_position)
            if not peek.hit or getattr(peek.entity, "suspect_owner", None) is threat:
                best, best_walk = p, walk   # ohne Schussfeld ist die Deckung wertlos
        return best

    def _shoot(self, s, player):
        if self.fire_cooldown > 0:
            return
        origin = self.world_position + Vec3(0, 1.5, 0)
        line = s.body.world_position - origin
        rel = player.world_position + Vec3(0, player.current_height * 0.7, 0) - origin
        t = rel.dot(line) / line.dot(line)
        if 0 < t < 1 and (rel - line * t).length() < 0.45:
            self.last_action = "Du stehst in der Schusslinie"
            return
        hit = self._ray(origin, s.body.world_position)
        if hit.hit and getattr(hit.entity, "suspect_owner", None) is not s:
            return   # Zivilist oder Deckung im Weg
        self.fire_cooldown = config.SQUAD_FIRE_INTERVAL
        self.flash.enabled = True
        invoke(setattr, self.flash, "enabled", False, delay=0.06)
        self.last_action = f"Feuert auf {s.suspect_name}"
        if random.random() <= config.SQUAD_HIT_CHANCE:
            s.apply_stun(config.SQUAD_STUN_DAMAGE)

    def _fight(self, player, suspects, dt):
        """Peek & Shoot. True, solange der Kampf die Befehle übersteuert."""
        self.fire_cooldown = max(0.0, self.fire_cooldown - dt)
        # "Folgen" zieht ihn aus dem Gefecht, sobald du den Raum verlässt
        retreat = self.order == "follow" and room_at(player.world_position) != room_at(self.world_position)
        seen = [] if retreat else [
            s for s in suspects
            if s.state == "alerted" and s.has_weapon and not s.weapon_dropped and self._can_see(s)
        ]
        self.combat_memory = 3.0 if seen else self.combat_memory - dt
        if seen and self.threat not in seen:
            self.threat = min(seen, key=lambda s: distance(self.world_position, s.world_position))
            self.cover = None
            self.phase_timer = 0.0
        if retreat or self.combat_memory <= 0 or self.threat is None or self.threat.state != "alerted":
            self.threat = self.cover = None
            self.crouched = self.peeking = False
            self.phase_timer = 0.0
            return False

        self.waiting_at_door = False
        self.phase_timer -= dt
        if self.phase_timer <= 0:
            self.peeking = not self.peeking
            self.phase_timer = config.SQUAD_PEEK_TIME if self.peeking else config.SQUAD_HIDE_TIME
            if not self.peeking and not seen:
                self.cover = None    # von hier keine Sicht: neue Deckung suchen
            if self.cover is None:   # ohne passende Deckung duckt er sich an Ort und Stelle
                self.cover = self._pick_cover(self.threat)
        moving = self.cover is not None and self._move_toward(self.cover, dt, 0.2)
        self.crouched = not moving and not self.peeking

        delta = self.threat.world_position - self.world_position
        self.rotation_y = lerp_angle(self.rotation_y, math.degrees(math.atan2(delta.x, delta.z)), min(1.0, dt * 10.0))
        if self.peeking and self.threat in seen:
            self._shoot(self.threat, player)
        elif not self.peeking:
            self.last_action = "Geht in Deckung" if moving else "In Deckung"
        return True

    def _pose(self, dt):
        low, t = self.crouched, min(1.0, dt * 12.0)
        self.current_height = 0.85 if low else 1.65
        self.body.scale_y = lerp(self.body.scale_y, 0.7 if low else 1.18, t)
        self.body.y = lerp(self.body.y, 0.6 if low else 1.18, t)
        self.head.y = lerp(self.head.y, 1.05 if low else 1.96, t)
        self.visor.y = lerp(self.visor.y, 1.07 if low else 1.98, t)
        self.gun.y = lerp(self.gun.y, 0.8 if low else 1.32, t)
        self.flash.y = self.gun.y + 0.02

    def update_squad(self, player, suspects, dt: float):
        if self.is_downed:
            return

        self.body.color = lerp(self.body.color, color.rgb32(55, 115, 175), min(1.0, dt * 3.0))

        if self.yell_cooldown > 0:
            self.yell_cooldown = max(0.0, self.yell_cooldown - dt)

        fighting = self._fight(player, suspects, dt)
        self._pose(dt)
        if fighting:
            return

        if self.order == "follow":
            anchor = player.world_position - player.forward * config.SQUAD_FOLLOW_DISTANCE - player.right * 0.85
            stop = 0.55
            if room_at(anchor) != room_at(player.world_position):
                anchor, stop = player.world_position, 1.3   # Anker läge hinter einer Wand
            moved = self._go_to(anchor, dt, stop)
            if self.waiting_at_door:
                self.last_action = "Wartet an Tür"
            elif not moved:
                delta = player.forward
                yaw = math.degrees(math.atan2(delta.x, delta.z))
                self.rotation_y = lerp(self.rotation_y, yaw, min(1.0, dt * 5.0))
                self.last_action = "Deckung (Folgen)"
            else:
                self.last_action = "Rückt nach"

        elif self.order == "clear":
            target = Vec3(*config.SQUAD_CLEAR_POINTS[self.clear_room])
            moved = self._go_to(target, dt, 0.6)
            here = room_at(self.world_position)
            threat = self._find_threat([s for s in suspects if room_at(s.world_position) == here])
            if threat is not None:
                delta = threat.world_position - self.world_position
                yaw = math.degrees(math.atan2(delta.x, delta.z))
                self.rotation_y = lerp(self.rotation_y, yaw, min(1.0, dt * 8.0))
                if self.yell_cooldown <= 0 and distance(self.world_position, threat.world_position) <= config.SUSPECT_VISION_RANGE:
                    threat.yell_compliance()
                    self.yell_cooldown = config.SQUAD_YELL_COOLDOWN
                    self.last_action = f"Ruf an {threat.suspect_name}"
            elif self.waiting_at_door:
                self.last_action = "Wartet an Tür"
            elif not moved and here == self.clear_room:
                self.last_action = "Raum gesichert"

        elif self.order == "arrest":
            target_suspect = self._find_nearest_surrendered(suspects)
            if target_suspect is None:
                self.last_action = "Kein Ziel zum Festnehmen"
                anchor = player.world_position - player.forward * config.SQUAD_FOLLOW_DISTANCE
                if room_at(anchor) != room_at(player.world_position):
                    anchor = player.world_position
                self._go_to(anchor, dt, 0.6)
                return

            dist = distance(self.world_position, target_suspect.world_position)
            same_room = room_at(self.world_position) == room_at(target_suspect.world_position)
            if dist > config.SQUAD_ARREST_RANGE * 0.85 or not same_room:
                self._go_to(target_suspect.world_position, dt, config.SQUAD_ARREST_RANGE * 0.75)
                self.last_action = "Wartet an Tür" if self.waiting_at_door else f"Geht zu {target_suspect.suspect_name}"
            else:
                if target_suspect.restrain():
                    self.last_action = f"Festgenommen: {target_suspect.suspect_name}"