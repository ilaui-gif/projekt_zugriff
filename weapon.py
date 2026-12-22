# weapon.py — Taktische Platzhalter-Waffe (ADS, Rückstoß, Nachladen, Raycast)

from ursina import (
    Entity, camera, color, lerp, raycast, time, Vec3, invoke
)
import random
import math
import config


class TacticalWeapon(Entity):
    def __init__(self, owner, **kwargs):
        super().__init__(parent=camera, **kwargs)
        self.owner = owner

        self.hip_pos = Vec3(*config.WEAPON_HIP_POS)
        self.ads_pos = Vec3(*config.WEAPON_ADS_POS)
        self.position = Vec3(self.hip_pos)

        self.body = Entity(
            parent=self,
            model='cube',
            scale=(0.075, 0.11, 0.42),
            position=(0, 0, 0),
            color=color.rgb32(42, 46, 52)
        )
        self.rail = Entity(
            parent=self,
            model='cube',
            scale=(0.04, 0.03, 0.22),
            position=(0, 0.068, 0.04),
            color=color.rgb32(26, 29, 34)
        )
        self.muzzle = Entity(
            parent=self,
            position=(0, 0.015, 0.24)
        )
        self.flash = Entity(
            parent=self.muzzle,
            model='sphere',
            scale=0.09,
            color=color.rgb32(90, 210, 255),
            enabled=False
        )

        self.mag_size = config.WEAPON_MAG_SIZE
        self.ammo = config.WEAPON_MAG_SIZE
        self.reserve_ammo = config.WEAPON_MAG_SIZE * 4
        self.is_aiming = False
        self.is_reloading = False
        self.cooldown_left = 0.0

        self.kick_z = 0.0
        self.last_hit_label = ""
        self.hit_feedback_timer = 0.0

    def set_aiming(self, aiming: bool):
        self.is_aiming = bool(aiming) and not self.is_reloading

    def reload(self):
        if self.is_reloading:
            return False
        if self.ammo >= self.mag_size or self.reserve_ammo <= 0:
            return False

        self.is_reloading = True
        self.is_aiming = False
        invoke(self._finish_reload, delay=config.WEAPON_RELOAD_TIME)
        return True

    def _finish_reload(self):
        needed = self.mag_size - self.ammo
        transfer = min(needed, self.reserve_ammo)
        self.ammo += transfer
        self.reserve_ammo -= transfer
        self.is_reloading = False

    def _hide_flash(self):
        self.flash.enabled = False

    def try_fire(self):
        if self.is_reloading or self.cooldown_left > 0:
            return None
        if self.ammo <= 0:
            self.last_hit_label = "LEER [R]"
            self.hit_feedback_timer = 0.35
            return None

        self.ammo -= 1
        self.cooldown_left = config.WEAPON_FIRE_COOLDOWN

        self.kick_z = config.WEAPON_RECOIL_KICK_Z
        pitch_kick = config.WEAPON_RECOIL_PITCH * (0.72 if self.is_aiming else 1.0)
        yaw_kick = random.uniform(-config.WEAPON_RECOIL_YAW, config.WEAPON_RECOIL_YAW)
        self.owner.pitch += pitch_kick
        self.owner.rotation_y += yaw_kick

        self.flash.enabled = True
        invoke(self._hide_flash, delay=0.045)

        ignore_list = [self.owner, self, self.body, self.rail, self.flash]
        hit = raycast(
            camera.world_position,
            camera.forward,
            distance=config.WEAPON_RANGE,
            ignore=tuple(ignore_list),
            debug=False
        )

        if hit.hit:
            marker = Entity(
                model='sphere',
                scale=0.055,
                position=hit.world_point + hit.normal * 0.02,
                color=color.rgb32(90, 210, 255)
            )
            invoke(marker.disable, delay=1.2)

            if hasattr(hit.entity, 'civilian_owner'):
                civ = hit.entity.civilian_owner
                civ.register_shot(config.CIVILIAN_SHOT_HP_LOSS)
                self.last_hit_label = f"REGELVERSTOSS: {civ.civilian_name} GETROFFEN!"
            elif hasattr(hit.entity, 'suspect_owner'):
                suspect = hit.entity.suspect_owner
                suspect.apply_stun(config.WEAPON_STUN_DAMAGE)
                self.last_hit_label = f"BETÄUBT: {suspect.suspect_name} ({suspect.state.upper()})"
            elif hasattr(hit.entity, 'door_owner'):
                self.last_hit_label = "TREFFER: TÜR"
            else:
                self.last_hit_label = "TREFFER: DECKUNG/WAND"
            self.hit_feedback_timer = 0.45
            return hit

        return None

    def update(self):
        dt = time.dt

        if self.cooldown_left > 0:
            self.cooldown_left = max(0.0, self.cooldown_left - dt)
        if self.hit_feedback_timer > 0:
            self.hit_feedback_timer = max(0.0, self.hit_feedback_timer - dt)
            if self.hit_feedback_timer == 0:
                self.last_hit_label = ""

        self.kick_z = lerp(self.kick_z, 0.0, min(1.0, dt * config.WEAPON_RECOIL_RETURN))

        target_pos = Vec3(self.ads_pos if self.is_aiming else self.hip_pos)
        if self.is_reloading:
            target_pos.y -= 0.14
            target_pos.x -= 0.05
        target_pos.z += self.kick_z

        self.position = lerp(self.position, target_pos, min(1.0, dt * config.WEAPON_ADS_SPEED))

        move_speed = self.owner.velocity_xz.length()
        if move_speed > 0.2 and not self.is_aiming and not self.is_reloading:
            self.y += math.sin(time.time() * 9.0) * 0.008