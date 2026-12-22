# suspect.py — Verdächtigen-KI mit Waffe, Lebens-/Betäubungsanzeige & Festnahme

from ursina import Entity, color, raycast, lerp, Vec3, invoke, camera
import math
import random
import config


class SuspectAI(Entity):
    def __init__(
        self,
        position=(0, 0, 4.5),
        name="Verdächtiger",
        start_compliance=0.0,
        has_weapon=config.SUSPECT_HAS_WEAPON_DEFAULT,
        on_player_hit=None,
        **kwargs
    ):
        super().__init__(position=position, **kwargs)
        self.suspect_name = name
        self.has_weapon = bool(has_weapon)
        self.weapon_dropped = False
        self.on_player_hit = on_player_hit

        self.max_hp = config.SUSPECT_MAX_HP
        self.hp = config.SUSPECT_MAX_HP

        # Zustände: "idle", "alerted", "surrendered", "restrained", "incapacitated"
        self.state = "idle"
        self.stun = 0.0
        self.compliance = float(start_compliance)
        self.has_los_to_player = False

        self.alert_timer = 0.0
        self.fire_cooldown = 0.0

        # Platzhalter-Körper
        self.body = Entity(
            parent=self,
            model='cube',
            scale=(0.55, 1.15, 0.32),
            position=(0, 1.15, 0),
            color=color.rgb32(175, 110, 55),
            collider='box'
        )
        self.head = Entity(
            parent=self,
            model='sphere',
            scale=(0.30, 0.34, 0.30),
            position=(0, 1.92, 0),
            color=color.rgb32(210, 175, 145),
            collider='box'
        )

        # Status-Würfel + 3D-Lebens-/Betäubungsbalken über dem Kopf
        self.marker = Entity(
            parent=self,
            model='cube',
            scale=(0.18, 0.18, 0.18),
            position=(0, 2.32, 0),
            color=color.rgb32(230, 190, 55)
        )
        self.bar_root = Entity(parent=self, position=(0, 2.62, 0))
        self.hp_bg = Entity(parent=self.bar_root, model='quad', scale=(0.82, 0.11), color=color.rgba32(20, 22, 26, 210))
        self.hp_fill = Entity(
            parent=self.bar_root,
            model='quad',
            origin=(-0.5, 0),
            position=(-0.39, 0.01, -0.01),
            scale=(0.78, 0.075),
            color=color.rgb32(225, 75, 75)
        )
        self.stun_bg = Entity(
            parent=self.bar_root,
            model='quad',
            position=(0, -0.14, 0),
            scale=(0.82, 0.07),
            color=color.rgba32(20, 22, 26, 200)
        )
        self.stun_fill = Entity(
            parent=self.bar_root,
            model='quad',
            origin=(-0.5, 0),
            position=(-0.39, -0.14, -0.01),
            scale=(0.0, 0.045),
            color=color.rgb32(80, 205, 255)
        )

        # Platzhalter-Waffe
        self.weapon_pivot = Entity(
            parent=self,
            position=(0.34, 1.32, 0.16),
            enabled=self.has_weapon
        )
        self.weapon_mesh = Entity(
            parent=self.weapon_pivot,
            model='cube',
            scale=(0.07, 0.11, 0.44),
            position=(0, 0, 0.20),
            color=color.rgb32(34, 36, 40)
        )
        self.muzzle_flash = Entity(
            parent=self.weapon_pivot,
            model='sphere',
            scale=0.14,
            position=(0, 0.02, 0.46),
            color=color.rgb32(255, 165, 55),
            enabled=False
        )

        self.body.suspect_owner = self
        self.head.suspect_owner = self

    def _sync_bars(self):
        hp_ratio = max(0.0, min(1.0, self.hp / self.max_hp)) if self.max_hp > 0 else 0.0
        stun_ratio = max(0.0, min(1.0, self.stun / config.SUSPECT_STUN_MAX)) if config.SUSPECT_STUN_MAX > 0 else 0.0
        self.hp_fill.scale_x = 0.78 * hp_ratio
        self.stun_fill.scale_x = 0.78 * stun_ratio
        self.bar_root.world_rotation_y = camera.world_rotation_y

    def apply_stun(self, amount: float):
        """Nicht-tödlicher Treffer (Taser/Beanbag)."""
        if self.state in ("restrained", "incapacitated"):
            return

        self.stun = min(config.SUSPECT_STUN_MAX, self.stun + amount)
        self.compliance = min(100.0, self.compliance + amount * 0.9)
        self.body.color = color.rgb32(85, 190, 255)

        if self.stun >= config.SUSPECT_STUN_MAX or self.compliance >= 100.0:
            self._enter_surrender()
        elif self.state == "idle":
            self.state = "alerted"

    def yell_compliance(self):
        if self.state == "restrained":
            return "Bereits festgenommen."
        if self.state == "incapacitated":
            return f"{self.suspect_name} ist kampfunfähig."
        if self.state == "surrendered":
            return f"{self.suspect_name} hat bereits aufgegeben — [F] Festnehmen."

        bonus = config.SUSPECT_COMPLIANCE_GAIN if self.has_los_to_player else config.SUSPECT_COMPLIANCE_GAIN * 0.4
        self.compliance = min(100.0, self.compliance + bonus)
        if self.compliance >= 100.0:
            self._enter_surrender()
            return f"{self.suspect_name} gibt auf!"
        return f"{self.suspect_name}: Haltung {int(self.compliance)}%!"

    def restrain(self):
        if self.state != "surrendered":
            return False
        self.state = "restrained"
        self.marker.color = color.rgb32(70, 215, 120)
        self.body.color = color.rgb32(65, 110, 85)
        self._drop_weapon()
        return True

    def _enter_surrender(self):
        self.state = "surrendered"
        self.alert_timer = 0.0
        self.fire_cooldown = 0.0
        self.marker.color = color.rgb32(90, 175, 255)
        self.body.color = color.rgb32(120, 130, 145)
        self._drop_weapon()

    def _drop_weapon(self):
        if not self.has_weapon or self.weapon_dropped:
            return
        self.weapon_dropped = True
        self.weapon_pivot.parent = None
        self.weapon_pivot.position = self.world_position + Vec3(0.45, 0.05, 0.25)
        self.weapon_pivot.rotation = Vec3(0, self.rotation_y + 35, 90)
        self.muzzle_flash.enabled = False

    def _hide_flash(self):
        self.muzzle_flash.enabled = False

    def _check_los(self, player):
        """player = beliebiges Ziel (Spieler oder Teammitglied)."""
        eye_origin = self.world_position + Vec3(0, 1.65, 0)
        player_eye = player.world_position + Vec3(0, player.current_height, 0)
        to_player = player_eye - eye_origin
        dist = to_player.length()

        if dist > config.SUSPECT_VISION_RANGE or dist < 0.01:
            return False

        dir_norm = to_player / dist
        forward_xz = Vec3(math.sin(math.radians(self.rotation_y)), 0, math.cos(math.radians(self.rotation_y)))
        dir_xz = Vec3(dir_norm.x, 0, dir_norm.z)
        if dir_xz.length() > 0:
            dir_xz = dir_xz.normalized()

        if self.state == "idle":
            if forward_xz.dot(dir_xz) < config.SUSPECT_FOV_COS:
                return False

        hit = raycast(
            eye_origin,
            dir_norm,
            distance=dist,
            ignore=self._ignore(player),
            debug=False
        )
        return not hit.hit

    def _ignore(self, target):
        own = (self, self.body, self.head, target)
        # Körper des Teammitglieds hat einen Collider und darf sich nicht selbst verdecken
        return own + ((target.body,) if hasattr(target, "body") else ())

    def _try_shoot_player(self, player):
        if not self.has_weapon or self.weapon_dropped:
            return
        if self.fire_cooldown > 0:
            return

        self.fire_cooldown = config.SUSPECT_FIRE_INTERVAL
        self.muzzle_flash.enabled = True
        invoke(self._hide_flash, delay=0.06)

        eye_origin = self.world_position + Vec3(0, 1.55, 0)
        target_pos = player.world_position + Vec3(0, player.current_height * 0.85, 0)
        delta = target_pos - eye_origin
        dist = delta.length()
        if dist <= 0.01 or dist > config.SUSPECT_WEAPON_RANGE:
            return

        dir_norm = delta / dist
        hit = raycast(
            eye_origin,
            dir_norm,
            distance=dist,
            ignore=self._ignore(player),
            debug=False
        )
        is_mate = hasattr(player, "mate_name")
        chance = config.SUSPECT_HIT_CHANCE
        if is_mate and player.crouched:
            chance *= config.SQUAD_CROUCH_HIT_FACTOR
        if not hit.hit and random.random() <= chance:
            if is_mate:
                player.take_damage(config.SUSPECT_DAMAGE)
            elif callable(self.on_player_hit):
                self.on_player_hit(self, config.SUSPECT_DAMAGE)

    def get_prompt(self, player_dist: float):
        hp_tag = f"HP {int(self.hp)}/{int(self.max_hp)} | STUN {int(self.stun)}%"
        if self.state == "restrained":
            return f"{self.suspect_name} [FESTGENOMMEN] — {hp_tag}"
        if self.state == "incapacitated":
            return f"{self.suspect_name} [KAMPFUNFÄHIG] — {hp_tag}"
        if self.state == "surrendered":
            if player_dist <= config.SUSPECT_ARREST_DISTANCE:
                return f"[F] {self.suspect_name} festnehmen ({hp_tag})"
            return f"{self.suspect_name} [AUFGEGEBEN] — näher heran ({hp_tag})"
        w_tag = " [BEWAFFNET]" if (self.has_weapon and not self.weapon_dropped) else ""
        return f"[V] {self.suspect_name}{w_tag} ({hp_tag})"

    def update_ai(self, player, dt, squad=()):
        self._sync_bars()

        if self.fire_cooldown > 0:
            self.fire_cooldown = max(0.0, self.fire_cooldown - dt)

        if self.state == "idle":
            self.body.color = lerp(self.body.color, color.rgb32(175, 110, 55), min(1.0, dt * 4.0))
            self.marker.color = color.rgb32(230, 190, 55)
            self.weapon_pivot.rotation_x = lerp(self.weapon_pivot.rotation_x, 22.0, min(1.0, dt * 6.0))
        elif self.state == "alerted":
            self.body.color = lerp(self.body.color, color.rgb32(215, 70, 60), min(1.0, dt * 4.0))
            self.marker.color = color.rgb32(240, 65, 65)
            self.weapon_pivot.rotation_x = lerp(self.weapon_pivot.rotation_x, -4.0, min(1.0, dt * 10.0))
        elif self.state == "surrendered":
            self.body.scale = lerp(self.body.scale, Vec3(0.62, 0.72, 0.42), min(1.0, dt * 8.0))
            self.body.y = lerp(self.body.y, 0.72, min(1.0, dt * 8.0))
            self.head.y = lerp(self.head.y, 1.25, min(1.0, dt * 8.0))
            self.bar_root.y = lerp(self.bar_root.y, 1.85, min(1.0, dt * 8.0))
        elif self.state == "restrained":
            self.body.scale = lerp(self.body.scale, Vec3(0.62, 0.65, 0.44), min(1.0, dt * 8.0))
            self.body.y = lerp(self.body.y, 0.62, min(1.0, dt * 8.0))
            self.head.y = lerp(self.head.y, 1.12, min(1.0, dt * 8.0))
            self.bar_root.y = lerp(self.bar_root.y, 1.72, min(1.0, dt * 8.0))

        if self.state in ("surrendered", "restrained", "incapacitated"):
            return

        targets = [player] + [m for m in squad if not m.is_downed]
        visible = [t for t in targets if self._check_los(t)]
        self.has_los_to_player = player in visible
        if visible:
            target = min(visible, key=lambda t: (t.world_position - self.world_position).length())
            self.state = "alerted"
            delta = target.world_position - self.world_position
            target_yaw = math.degrees(math.atan2(delta.x, delta.z))
            self.rotation_y = lerp(self.rotation_y, target_yaw, min(1.0, dt * config.SUSPECT_TURN_SPEED))

            if self.has_weapon and not self.weapon_dropped:
                self.alert_timer += dt
                if self.alert_timer >= config.SUSPECT_REACTION_DELAY:
                    self._try_shoot_player(target)
        else:
            self.alert_timer = max(0.0, self.alert_timer - dt * 0.5)