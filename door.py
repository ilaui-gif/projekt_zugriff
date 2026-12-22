# door.py — Taktische Tür mit Scharnier-Pivot, Spalt-Modus & Schloss

from ursina import Entity, color, lerp, time
import config


class TacticalDoor(Entity):
    def __init__(
        self,
        hinge_pos,
        width=1.0,
        height=2.08,
        thickness=0.06,
        swing_dir=1,          # +1 oder -1 je nach Öffnungsrichtung
        locked=False,
        door_color=color.rgb32(92, 72, 56),
        **kwargs
    ):
        # Dieses Entity sitzt exakt auf der Scharnier-Achse
        super().__init__(position=hinge_pos, **kwargs)

        self.width = width
        self.height = height
        self.swing_dir = swing_dir
        self.locked = locked

        self.state = "closed"   # "closed", "peek", "open"
        self.target_angle = 0.0
        self.current_angle = 0.0

        # Türblatt relativ zum Scharnier versetzen
        self.panel = Entity(
            parent=self,
            model='cube',
            scale=(width, height, thickness),
            position=(width / 2, height / 2, 0),
            color=door_color,
            collider='box'
        )
        # Referenz zurück auf die Tür-Logik für den Interaktions-Raycast
        self.panel.door_owner = self

        # Einfacher Türgriff (Platzhalter) auf beiden Seiten
        handle_col = color.rgb32(190, 195, 200)
        for z_sign in (-1, 1):
            Entity(
                parent=self.panel,
                model='cube',
                scale=(0.14, 0.03, 0.35),
                position=(0.36, -0.05, z_sign * 0.65),
                color=handle_col
            )

    def get_prompt(self):
        if self.locked:
            return "Tür [VERSCHLOSSEN]"
        if self.state == "closed":
            return "[F] Tür öffnen | [G] Spalt öffnen"
        if self.state == "peek":
            return "[F] Ganz öffnen | [G] Schließen"
        return "[F] Tür schließen"

    def interact_primary(self):
        """Taste F: Öffnen / Schließen."""
        if self.locked:
            return "verschlossen"
        if self.state in ("closed", "peek"):
            self.state = "open"
            self.target_angle = config.DOOR_OPEN_ANGLE * self.swing_dir
        else:
            self.state = "closed"
            self.target_angle = 0.0
        return self.state

    def interact_peek(self):
        """Taste G: Taktischer Spalt / Schließen."""
        if self.locked:
            return "verschlossen"
        if self.state == "closed":
            self.state = "peek"
            self.target_angle = config.DOOR_PEEK_ANGLE * self.swing_dir
        elif self.state == "peek":
            self.state = "closed"
            self.target_angle = 0.0
        else:
            self.state = "peek"
            self.target_angle = config.DOOR_PEEK_ANGLE * self.swing_dir
        return self.state

    def update(self):
        self.current_angle = lerp(
            self.current_angle,
            self.target_angle,
            min(1.0, time.dt * config.DOOR_SWING_SPEED)
        )
        self.rotation_y = self.current_angle