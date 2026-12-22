# player.py — Taktischer First-Person-Controller mit Lehnen, Kollision, Waffe & HP

from ursina import (
    Entity, camera, held_keys, mouse, time, clamp, lerp, raycast, Vec3, distance
)
import math
import config
from weapon import TacticalWeapon


class TacticalPlayer(Entity):
    def __init__(self, position=(0, 0, 0), on_downed=None, **kwargs):
        super().__init__(position=position, **kwargs)
        self.on_downed = on_downed

        self.max_hp = config.PLAYER_MAX_HP
        self.hp = config.PLAYER_MAX_HP
        self.is_downed = False
        self.damage_flash = 0.0

        self.rotation_y = 0

        self.camera_pivot = Entity(
            parent=self,
            y=config.EYE_HEIGHT_STAND
        )
        camera.parent = self.camera_pivot
        camera.position = Vec3(0, 0, 0)
        camera.rotation = Vec3(0, 0, 0)
        camera.fov = config.TARGET_FOV

        self.pitch = 0.0
        self.is_crouching = False
        self.is_quiet = False
        self.current_height = config.EYE_HEIGHT_STAND
        self.current_lean = 0.0
        self.velocity_xz = Vec3(0, 0, 0)
        self.vertical_velocity = 0.0
        self.grounded = False
        self.looked_door = None
        self.looked_suspect = None
        self.looked_suspect_dist = 999.0

        self.weapon = TacticalWeapon(owner=self)

        mouse.locked = True

    def take_damage(self, amount: float, source_name: str = "Feuer"):
        if self.is_downed:
            return
        self.hp = max(0.0, self.hp - max(0.0, amount))
        self.damage_flash = 1.0
        if self.hp <= 0.0:
            self.is_downed = True
            if callable(self.on_downed):
                self.on_downed(source_name)

    def _can_stand_up(self):
        origin = self.world_position + Vec3(0, config.EYE_HEIGHT_CROUCH, 0)
        needed = (config.PLAYER_HEIGHT_STAND - config.EYE_HEIGHT_CROUCH) + 0.05
        hit = raycast(origin, Vec3(0, 1, 0), distance=needed, ignore=(self,), debug=False)
        return not hit.hit

    def _handle_look(self):
        if not mouse.locked:
            return
        sens_mult = config.ADS_SENSITIVITY_FACTOR if self.weapon.is_aiming else 1.0
        self.rotation_y += mouse.velocity[0] * config.MOUSE_SENSITIVITY_X * sens_mult
        self.pitch -= mouse.velocity[1] * config.MOUSE_SENSITIVITY_Y * sens_mult
        self.pitch = clamp(self.pitch, -config.PITCH_LIMIT, config.PITCH_LIMIT)

    def _handle_stance(self, dt):
        wants_crouch = bool(held_keys['left control'] or held_keys['c'])
        if wants_crouch:
            self.is_crouching = True
        elif self.is_crouching and self._can_stand_up():
            self.is_crouching = False

        self.is_quiet = bool(held_keys['left shift']) and not self.is_crouching

        target_eye = config.EYE_HEIGHT_CROUCH if self.is_crouching else config.EYE_HEIGHT_STAND
        self.current_height = lerp(self.current_height, target_eye, min(1.0, dt * config.CROUCH_SMOOTHING))
        self.camera_pivot.y = self.current_height

    def _handle_movement(self, dt):
        forward_input = int(held_keys['w']) - int(held_keys['s'])
        right_input = int(held_keys['d']) - int(held_keys['a'])

        move_dir = (self.forward * forward_input + self.right * right_input)
        move_dir.y = 0
        if move_dir.length() > 0:
            move_dir = move_dir.normalized()

        if self.is_crouching:
            speed = config.SPEED_CROUCH
        elif self.is_quiet:
            speed = config.SPEED_QUIET
        else:
            speed = config.SPEED_WALK

        if self.weapon.is_aiming:
            speed *= config.SPEED_ADS_FACTOR

        target_vel = move_dir * speed
        self.velocity_xz = lerp(self.velocity_xz, target_vel, min(1.0, dt * config.MOVE_SMOOTHING))

        dx = self.velocity_xz.x * dt
        dz = self.velocity_xz.z * dt

        if abs(dx) > 1e-5:
            if self._is_move_clear(Vec3(math.copysign(1, dx), 0, 0), abs(dx)):
                self.x += dx
            else:
                self.velocity_xz.x = 0

        if abs(dz) > 1e-5:
            if self._is_move_clear(Vec3(0, 0, math.copysign(1, dz)), abs(dz)):
                self.z += dz
            else:
                self.velocity_xz.z = 0

        ray_origin = self.world_position + Vec3(0, 0.5, 0)
        ground_hit = raycast(
            ray_origin,
            Vec3(0, -1, 0),
            distance=0.5 + config.GROUND_RAY_EXTRA,
            ignore=(self,),
            debug=False
        )
        if ground_hit.hit and self.vertical_velocity <= 0:
            self.y = ground_hit.world_point.y
            self.vertical_velocity = 0
            self.grounded = True
        else:
            self.grounded = False
            self.vertical_velocity -= config.GRAVITY * dt
            self.y += self.vertical_velocity * dt

    def _is_move_clear(self, direction, step_dist):
        check_dist = step_dist + config.PLAYER_RADIUS + config.SKIN_WIDTH
        heights = (0.45, self.current_height * 0.85)
        for h in heights:
            origin = self.world_position + Vec3(0, h, 0)
            hit = raycast(origin, direction, distance=check_dist, ignore=(self,), debug=False)
            if hit.hit:
                return False
        return True

    def _handle_lean(self, dt):
        target_lean = int(held_keys['e']) - int(held_keys['q'])

        max_allowed = config.LEAN_MAX_OFFSET
        if target_lean != 0:
            lean_dir = self.right * target_lean
            origin = self.camera_pivot.world_position
            hit = raycast(
                origin,
                lean_dir,
                distance=config.LEAN_MAX_OFFSET + config.LEAN_WALL_MARGIN,
                ignore=(self,),
                debug=False
            )
            if hit.hit:
                max_allowed = max(0.0, hit.distance - config.LEAN_WALL_MARGIN)

        desired_offset = target_lean * max_allowed
        target_normalized = desired_offset / config.LEAN_MAX_OFFSET if config.LEAN_MAX_OFFSET > 0 else 0.0

        self.current_lean = lerp(self.current_lean, target_normalized, min(1.0, dt * config.LEAN_SPEED))

        if abs(self.current_lean) > 0.01:
            sign = 1 if self.current_lean > 0 else -1
            cur_dir = self.right * sign
            cur_dist = abs(self.current_lean) * config.LEAN_MAX_OFFSET
            hit = raycast(
                self.camera_pivot.world_position,
                cur_dir,
                distance=cur_dist + config.LEAN_WALL_MARGIN,
                ignore=(self,),
                debug=False
            )
            if hit.hit:
                clamped_dist = max(0.0, hit.distance - config.LEAN_WALL_MARGIN)
                self.current_lean = sign * (clamped_dist / config.LEAN_MAX_OFFSET)

        camera.x = self.current_lean * config.LEAN_MAX_OFFSET
        camera.rotation_x = self.pitch
        camera.rotation_z = -self.current_lean * config.LEAN_MAX_ROLL

    def _handle_fov(self, dt):
        target_fov = config.ADS_FOV if self.weapon.is_aiming else config.TARGET_FOV
        camera.fov = lerp(camera.fov, target_fov, min(1.0, dt * config.WEAPON_ADS_SPEED))

    def _update_interaction_ray(self):
        hit = raycast(
            camera.world_position,
            camera.forward,
            distance=max(config.INTERACT_DISTANCE, config.SUSPECT_VISION_RANGE),
            ignore=(self, self.weapon, self.weapon.body, self.weapon.rail, self.weapon.flash),
            debug=False
        )
        self.looked_door = None
        self.looked_suspect = None
        self.looked_suspect_dist = 999.0

        if not hit.hit:
            return

        if hasattr(hit.entity, 'door_owner') and hit.distance <= config.INTERACT_DISTANCE:
            self.looked_door = hit.entity.door_owner
        elif hasattr(hit.entity, 'suspect_owner'):
            suspect = hit.entity.suspect_owner
            self.looked_suspect = suspect
            self.looked_suspect_dist = distance(self.world_position, suspect.world_position)

    def update(self):
        dt = time.dt
        if self.damage_flash > 0:
            self.damage_flash = max(0.0, self.damage_flash - dt * 2.5)
        self._handle_look()
        self._handle_stance(dt)
        self._handle_movement(dt)
        self._handle_lean(dt)
        self._handle_fov(dt)
        self._update_interaction_ray()