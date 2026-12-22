# civilian.py — Zivilisten-KI (nicht beschießen, ducken bei Gefahr, sichern mit [F])

from ursina import Entity, color, lerp, Vec3, camera
import config


class CivilianAI(Entity):
    def __init__(self, position=(1.2, 0, 4.4), name="Zivilist", on_shot=None, **kwargs):
        super().__init__(position=position, **kwargs)
        self.civilian_name = name
        self.on_shot = on_shot

        self.max_hp = config.CIVILIAN_MAX_HP
        self.hp = config.CIVILIAN_MAX_HP
        self.shots_taken = 0

        # Zustände: "calm", "cowering", "secured", "injured"
        self.state = "calm"

        # Platzhalter-Körper (Helles Blau/Weiß zur klaren Unterscheidung)
        self.body = Entity(
            parent=self,
            model='cube',
            scale=(0.52, 1.12, 0.30),
            position=(0, 1.12, 0),
            color=color.rgb32(215, 225, 235),
            collider='box'
        )
        self.head = Entity(
            parent=self,
            model='sphere',
            scale=(0.28, 0.32, 0.28),
            position=(0, 1.88, 0),
            color=color.rgb32(225, 190, 165),
            collider='box'
        )

        # Plakette / Marker über dem Kopf
        self.marker = Entity(
            parent=self,
            model='cube',
            scale=(0.18, 0.18, 0.18),
            position=(0, 2.28, 0),
            color=color.rgb32(110, 220, 255)
        )

        # 3D-Lebensbalken über dem Kopf
        self.bar_root = Entity(parent=self, position=(0, 2.58, 0))
        self.hp_bg = Entity(
            parent=self.bar_root,
            model='quad',
            scale=(0.76, 0.10),
            color=color.rgba32(20, 22, 26, 210)
        )
        self.hp_fill = Entity(
            parent=self.bar_root,
            model='quad',
            origin=(-0.5, 0),
            position=(-0.36, 0, -0.01),
            scale=(0.72, 0.07),
            color=color.rgb32(95, 215, 255)
        )

        self.body.civilian_owner = self
        self.head.civilian_owner = self

    def register_shot(self, damage: float = config.CIVILIAN_SHOT_HP_LOSS):
        """Regelverstoß: Zivilist wurde getroffen."""
        self.shots_taken += 1
        self.hp = max(0.0, self.hp - max(0.0, damage))
        self.body.color = color.rgb32(245, 130, 130)
        if self.hp <= 0.0:
            self.state = "injured"
            self.marker.color = color.rgb32(235, 55, 65)
        else:
            self.state = "cowering"
            self.marker.color = color.rgb32(245, 185, 65)

        if callable(self.on_shot):
            self.on_shot(self)

    def calm_down(self):
        if self.state == "secured":
            return f"{self.civilian_name} ist bereits gesichert."
        if self.state == "injured":
            return f"{self.civilian_name} ist verletzt — NICHT schießen!"
        self.state = "cowering"
        return f"{self.civilian_name}: Ich bleibe unten, bitte nicht schießen!"

    def secure(self):
        if self.state in ("secured", "injured"):
            return False
        self.state = "secured"
        self.marker.color = color.rgb32(85, 225, 165)
        self.body.color = color.rgb32(120, 195, 185)
        return True

    def get_prompt(self, player_dist: float):
        hp_tag = f"HP {int(self.hp)}/{int(self.max_hp)}"
        if self.state == "secured":
            return f"{self.civilian_name} [ZIVILIST — GESICHERT] ({hp_tag})"
        if self.state == "injured":
            return f"{self.civilian_name} [ZIVILIST — VERLETZT!] ({hp_tag})"
        if player_dist <= config.CIVILIAN_SAFE_DISTANCE:
            return f"[F] {self.civilian_name} sichern — NICHT SCHIESSEN! ({hp_tag})"
        return f"[V] {self.civilian_name} beruhigen — NICHT SCHIESSEN! ({hp_tag})"

    def _sync_bars(self):
        ratio = max(0.0, min(1.0, self.hp / self.max_hp)) if self.max_hp > 0 else 0.0
        self.hp_fill.scale_x = 0.72 * ratio
        self.bar_root.world_rotation_y = camera.world_rotation_y

    def update_civ(self, dt: float):
        self._sync_bars()

        if self.state == "calm":
            self.body.color = lerp(self.body.color, color.rgb32(215, 225, 235), min(1.0, dt * 4.0))
        elif self.state == "cowering":
            self.body.scale = lerp(self.body.scale, Vec3(0.58, 0.68, 0.40), min(1.0, dt * 8.0))
            self.body.y = lerp(self.body.y, 0.68, min(1.0, dt * 8.0))
            self.head.y = lerp(self.head.y, 1.20, min(1.0, dt * 8.0))
            self.bar_root.y = lerp(self.bar_root.y, 1.80, min(1.0, dt * 8.0))
        elif self.state == "secured":
            self.body.scale = lerp(self.body.scale, Vec3(0.56, 0.85, 0.36), min(1.0, dt * 8.0))
            self.body.y = lerp(self.body.y, 0.85, min(1.0, dt * 8.0))
            self.head.y = lerp(self.head.y, 1.48, min(1.0, dt * 8.0))
            self.bar_root.y = lerp(self.bar_root.y, 2.05, min(1.0, dt * 8.0))
        elif self.state == "injured":
            self.body.scale = lerp(self.body.scale, Vec3(0.60, 0.45, 0.45), min(1.0, dt * 8.0))
            self.body.y = lerp(self.body.y, 0.45, min(1.0, dt * 8.0))
            self.head.y = lerp(self.head.y, 0.82, min(1.0, dt * 8.0))
            self.bar_root.y = lerp(self.bar_root.y, 1.45, min(1.0, dt * 8.0))