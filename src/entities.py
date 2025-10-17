"""Core entity classes for the metroidvania prototype."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from typing import Iterable, List, Optional

import pygame

from . import settings
from .animations import Animation, AnimationFrame
from .level import GrapplePoint, Level


@dataclass
class Projectile:
    rect: pygame.Rect
    velocity: pygame.Vector2
    damage: int
    colour: pygame.Color
    lifetime: float = 4.0

    def update(self, dt: float, level: Level) -> bool:
        self.rect.x += int(self.velocity.x * dt)
        self.rect.y += int(self.velocity.y * dt)
        self.lifetime -= dt
        if self.lifetime <= 0:
            return False
        for tile in level.tile_collide(self.rect):
            return False
        return True

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        pygame.draw.rect(surface, self.colour, self.rect.move(-camera.x, -camera.y))


@dataclass
class DamageEvent:
    amount: int
    knockback: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2())


class HealthMixin:
    def __init__(self, max_health: int, invuln_time: float = 0.0) -> None:
        self.max_health = max_health
        self.health = max_health
        self.invulnerability_timer = 0.0
        self.invuln_time = invuln_time

    def take_damage(self, damage: DamageEvent) -> bool:
        if self.invulnerability_timer > 0:
            return False
        self.health = max(0, self.health - damage.amount)
        self.invulnerability_timer = self.invuln_time
        self.on_damage(damage)
        return self.health <= 0

    def on_damage(self, damage: DamageEvent) -> None:
        pass

    def heal_full(self) -> None:
        self.health = self.max_health


class Player(HealthMixin):
    def __init__(self, level: Level) -> None:
        super().__init__(settings.PLAYER_MAX_HEALTH, settings.PLAYER_INVULN_TIME)
        self.level = level
        self.position = level.player_spawn.position.copy()
        self.rect = pygame.Rect(0, 0, 40, 56)
        self.rect.center = self.position
        self.velocity = pygame.Vector2()
        self.acceleration = pygame.Vector2()
        self.on_ground = False
        self.on_wall = False
        self.facing = 1
        self.dash_timer = 0.0
        self.grappling = False
        self.grapple_target: Optional[GrapplePoint] = None
        self.grapple_length = 0.0
        self.grapple_cooldown = 0.0
        self.hook_visible_time = 0.0
        self.animation_state = "idle"
        self.animations = self._build_animations()
        self.attack_cooldown = 0.0
        self.attack_rect: Optional[pygame.Rect] = None
        self.attack_timer = 0.0

    def _build_animations(self) -> dict[str, Animation]:
        frames_idle = [AnimationFrame(self._make_player_surface((52, 72), settings.ACCENT), 0.24)]
        frames_run = [
            AnimationFrame(self._make_player_surface((52, 72), settings.ACCENT), 0.12),
            AnimationFrame(self._make_player_surface((56, 72), settings.ACCENT), 0.12),
            AnimationFrame(self._make_player_surface((52, 68), settings.ACCENT), 0.12),
            AnimationFrame(self._make_player_surface((56, 74), settings.ACCENT), 0.12),
        ]
        frames_jump = [AnimationFrame(self._make_player_surface((48, 76), settings.ACCENT), 0.12)]
        frames_grapple = [
            AnimationFrame(self._make_player_surface((48, 70), settings.GRAPPLE_COLOUR), 0.1),
            AnimationFrame(self._make_player_surface((48, 70), settings.ACCENT), 0.1),
        ]
        frames_hurt = [AnimationFrame(self._make_player_surface((52, 72), settings.HEALTH_RED), 0.2)]
        return {
            "idle": Animation(frames_idle),
            "run": Animation(frames_run),
            "jump": Animation(frames_jump),
            "grapple": Animation(frames_grapple),
            "hurt": Animation(frames_hurt),
        }

    def _make_player_surface(self, size: tuple[int, int], colour: pygame.Color) -> pygame.Surface:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        body = pygame.Rect(0, 0, size[0], size[1])
        pygame.draw.rect(surf, colour, body, border_radius=12)
        pygame.draw.rect(surf, settings.BLACK, body, width=3, border_radius=12)
        eye_colour = settings.WHITE
        eye_rect = pygame.Rect(size[0] * 0.6, size[1] * 0.35, 10, 10)
        pygame.draw.rect(surf, eye_colour, eye_rect, border_radius=3)
        return surf

    def current_animation(self) -> Animation:
        return self.animations[self.animation_state]

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, level: Level) -> None:
        self.acceleration.update(0, settings.GRAVITY)
        move = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move += 1
        if move != 0:
            self.facing = move
        speed = settings.PLAYER_MOVE_SPEED if self.on_ground else settings.PLAYER_AIR_CONTROL
        self.acceleration.x += move * speed * 6

        if self.on_ground and (keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]):
            self.velocity.y = -settings.PLAYER_JUMP_FORCE
            self.on_ground = False

        if self.grappling:
            self._update_grapple(dt, keys)
        else:
            if keys[pygame.K_LSHIFT] and self.dash_timer <= 0:
                self.dash_timer = settings.PLAYER_DASH_TIME
                self.velocity.x = self.facing * settings.PLAYER_DASH_SPEED
                self.velocity.y = 0
            if self.grapple_cooldown > 0:
                self.grapple_cooldown -= dt

        if self.dash_timer > 0:
            self.dash_timer -= dt
            self.acceleration.y = 0

        self.velocity += self.acceleration * dt
        if move == 0 and not self.grappling:
            friction = 18 if self.on_ground else 6
            if abs(self.velocity.x) < friction * dt:
                self.velocity.x = 0
            else:
                self.velocity.x -= friction * dt * math.copysign(1, self.velocity.x)
        self.velocity.y = max(-settings.TERMINAL_VELOCITY, min(self.velocity.y, settings.TERMINAL_VELOCITY))
        self.position += self.velocity * dt

        self.rect.centerx = int(self.position.x)
        self._collide_axis(level, axis="x")
        self.on_ground = False
        self.rect.centery = int(self.position.y)
        self._collide_axis(level, axis="y")

        prev_state = self.animation_state
        self.animation_state = self._choose_state()
        if self.animation_state != prev_state:
            self.animations[self.animation_state].reset()
        self.animations[self.animation_state].update(dt)

        if self.invulnerability_timer > 0:
            self.invulnerability_timer = max(0.0, self.invulnerability_timer - dt)
        if self.hook_visible_time > 0:
            self.hook_visible_time -= dt
        if self.attack_cooldown > 0:
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        if self.attack_timer > 0:
            self.attack_timer = max(0.0, self.attack_timer - dt)
            if self.attack_timer == 0:
                self.attack_rect = None

    def _choose_state(self) -> str:
        if self.invulnerability_timer > 0.0:
            return "hurt"
        if self.grappling:
            return "grapple"
        if not self.on_ground:
            return "jump"
        if abs(self.velocity.x) > 10:
            return "run"
        return "idle"

    def _collide_axis(self, level: Level, axis: str) -> None:
        for tile in level.tile_collide(self.rect):
            if axis == "x":
                if self.velocity.x > 0:
                    self.rect.right = tile.left
                elif self.velocity.x < 0:
                    self.rect.left = tile.right
                self.position.x = self.rect.centerx
                self.velocity.x = 0
            else:
                if self.velocity.y > 0:
                    self.rect.bottom = tile.top
                    self.on_ground = True
                elif self.velocity.y < 0:
                    self.rect.top = tile.bottom
                self.position.y = self.rect.centery
                self.velocity.y = 0

    def request_grapple(self, target: Optional[GrapplePoint]) -> None:
        if target and self.grapple_cooldown <= 0:
            self.grappling = True
            self.grapple_target = target
            self.grapple_length = self.position.distance_to(target.position)
            self.hook_visible_time = 0.16

    def release_grapple(self) -> None:
        if self.grappling:
            self.grappling = False
            self.grapple_target = None
            self.grapple_length = 0
            self.grapple_cooldown = 0.25

    def _update_grapple(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        if not self.grapple_target:
            self.release_grapple()
            return

        target_pos = self.grapple_target.position
        offset = self.position - target_pos
        distance = offset.length()
        if distance == 0:
            self.release_grapple()
            return

        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.grapple_length = min(self.grapple_length + settings.GRAPPLE_EXTEND_SPEED * dt, settings.GRAPPLE_RANGE)
        elif keys[pygame.K_w] or keys[pygame.K_UP]:
            self.grapple_length = max(90.0, self.grapple_length - settings.GRAPPLE_RETRACT_SPEED * dt)

        if distance > self.grapple_length:
            offset.scale_to_length(self.grapple_length)
            desired_pos = target_pos + offset
            correction = desired_pos - self.position
            self.position += correction
            self.rect.center = self.position
            if correction.length() > 0:
                radial = correction.normalize()
                radial_vel = self.velocity.dot(radial)
                self.velocity -= radial * radial_vel

        tangent = pygame.Vector2(-offset.y, offset.x)
        if tangent.length_squared() > 0:
            tangent.normalize_ip()
            swing_input = 0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                swing_input -= 1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                swing_input += 1
            self.velocity += tangent * swing_input * settings.GRAPPLE_SWING_ACCEL * dt

        to_target = (target_pos - self.position)
        pull = to_target.normalize() * settings.GRAPPLE_PULL_FORCE * dt if to_target.length() > 0 else pygame.Vector2()
        self.velocity += pull

        mouse_buttons = pygame.mouse.get_pressed()
        if not (keys[pygame.K_e] or mouse_buttons[0]):
            self.release_grapple()

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        anim = self.current_animation()
        image = anim.image
        if self.facing < 0:
            image = pygame.transform.flip(image, True, False)
        draw_rect = image.get_rect(center=(self.rect.centerx - camera.x, self.rect.centery - camera.y))
        surface.blit(image, draw_rect)
        if self.grappling and self.grapple_target:
            pygame.draw.line(
                surface,
                settings.GRAPPLE_COLOUR,
                (self.rect.centerx - camera.x, self.rect.centery - camera.y),
                (self.grapple_target.position.x - camera.x, self.grapple_target.position.y - camera.y),
                3,
            )
        elif self.hook_visible_time > 0 and self.grapple_target:
            pygame.draw.circle(
                surface,
                settings.GRAPPLE_COLOUR,
                (
                    int(self.grapple_target.position.x - camera.x),
                    int(self.grapple_target.position.y - camera.y),
                ),
                10,
                width=3,
            )
        if self.attack_rect and self.attack_timer > 0:
            pygame.draw.rect(surface, settings.WHITE, self.attack_rect.move(-camera.x, -camera.y), width=2)

    def on_damage(self, damage: DamageEvent) -> None:
        self.velocity += damage.knockback

    def start_attack(self) -> Optional[pygame.Rect]:
        if self.attack_cooldown > 0:
            return None
        attack_rect = pygame.Rect(0, 0, 72, 48)
        offset = pygame.Vector2(self.facing * 50, -10)
        attack_rect.center = (self.rect.centerx + offset.x, self.rect.centery + offset.y)
        self.attack_rect = attack_rect
        self.attack_timer = 0.18
        self.attack_cooldown = 0.3
        return attack_rect


class Enemy(HealthMixin):
    def __init__(self, position: pygame.Vector2) -> None:
        super().__init__(settings.ENEMY_MAX_HEALTH, 0.3)
        self.position = position.copy()
        self.rect = pygame.Rect(0, 0, 40, 40)
        self.rect.center = self.position
        self.velocity = pygame.Vector2(random.choice([-1, 1]) * settings.ENEMY_SPEED, 0)
        self.on_ground = False
        self.animation = self._build_animation()

    def _build_animation(self) -> Animation:
        frames = [
            AnimationFrame(self._make_surface(settings.ENEMY_COLOUR, 44), 0.2),
            AnimationFrame(self._make_surface(settings.ENEMY_COLOUR, 40), 0.2),
        ]
        return Animation(frames)

    def _make_surface(self, colour: pygame.Color, size: int) -> pygame.Surface:
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(surf, colour, (size // 2, size // 2), size // 2)
        pygame.draw.circle(surf, settings.BLACK, (size // 2, size // 2), size // 2, 3)
        return surf

    def update(self, dt: float, level: Level) -> None:
        self.animation.update(dt)
        self.velocity.y += settings.GRAVITY * dt
        self.position += self.velocity * dt
        self.rect.centerx = int(self.position.x)
        self._collide(level, axis="x")
        self.rect.centery = int(self.position.y)
        self._collide(level, axis="y")
        if self.invulnerability_timer > 0:
            self.invulnerability_timer = max(0.0, self.invulnerability_timer - dt)

    def _collide(self, level: Level, axis: str) -> None:
        for tile in level.tile_collide(self.rect):
            if axis == "x":
                if self.velocity.x > 0:
                    self.rect.right = tile.left
                    self.velocity.x *= -1
                else:
                    self.rect.left = tile.right
                    self.velocity.x *= -1
                self.position.x = self.rect.centerx
            else:
                if self.velocity.y > 0:
                    self.rect.bottom = tile.top
                    self.on_ground = True
                else:
                    self.rect.top = tile.bottom
                self.velocity.y = 0
                self.position.y = self.rect.centery

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        surface.blit(self.animation.image, self.animation.image.get_rect(center=(self.rect.centerx - camera.x, self.rect.centery - camera.y)))

    def on_damage(self, damage: DamageEvent) -> None:
        self.velocity += damage.knockback


class Boss(HealthMixin):
    def __init__(self, position: pygame.Vector2) -> None:
        super().__init__(settings.BOSS_MAX_HEALTH, 0.5)
        self.position = position.copy()
        self.rect = pygame.Rect(0, 0, 96, 120)
        self.rect.center = self.position
        self.velocity = pygame.Vector2(0, 0)
        self.timer = 0.0
        self.attack_timer = 0.0
        self.animation = self._build_animation()

    def _build_animation(self) -> Animation:
        frames = [
            AnimationFrame(self._make_surface(settings.BOSS_COLOUR, (120, 130)), 0.18),
            AnimationFrame(self._make_surface(settings.BOSS_COLOUR, (128, 134)), 0.18),
        ]
        return Animation(frames)

    def _make_surface(self, colour: pygame.Color, size: tuple[int, int]) -> pygame.Surface:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        body = pygame.Rect(0, 0, *size)
        pygame.draw.rect(surf, colour, body, border_radius=26)
        pygame.draw.rect(surf, settings.BLACK, body, 4, border_radius=26)
        pygame.draw.rect(surf, settings.WHITE, pygame.Rect(size[0] * 0.65, size[1] * 0.3, 18, 18), border_radius=6)
        return surf

    def update(self, dt: float, level: Level, player: Player, projectiles: List[Projectile]) -> None:
        self.animation.update(dt)
        self.timer += dt
        self.attack_timer += dt

        desired = pygame.Vector2(player.position.x, self.position.y)
        delta = desired - self.position
        if abs(delta.x) > 24:
            direction = math.copysign(1, delta.x)
            self.velocity.x = direction * settings.BOSS_MOVE_SPEED
        else:
            self.velocity.x = 0

        if self.timer > 3.5:
            self.velocity.y = -900
            self.timer = 0

        self.velocity.y += settings.GRAVITY * dt
        self.position += self.velocity * dt
        self.rect.centerx = int(self.position.x)
        self._collide(level, axis="x")
        self.rect.centery = int(self.position.y)
        self._collide(level, axis="y")
        if self.invulnerability_timer > 0:
            self.invulnerability_timer = max(0.0, self.invulnerability_timer - dt)

        if self.attack_timer >= settings.BOSS_PROJECTILE_RATE:
            self.attack_timer = 0
            self.shoot(player, projectiles)

    def shoot(self, player: Player, projectiles: List[Projectile]) -> None:
        direction = (player.position - self.position)
        if direction.length_squared() == 0:
            return
        direction = direction.normalize()
        velocity = direction * settings.BOSS_PROJECTILE_SPEED
        rect = pygame.Rect(0, 0, 16, 16)
        rect.center = self.rect.center
        projectiles.append(Projectile(rect, velocity, settings.BOSS_DAMAGE, settings.BOSS_COLOUR))

    def _collide(self, level: Level, axis: str) -> None:
        for tile in level.tile_collide(self.rect):
            if axis == "x":
                if self.velocity.x > 0:
                    self.rect.right = tile.left
                else:
                    self.rect.left = tile.right
                self.position.x = self.rect.centerx
                self.velocity.x *= -1
            else:
                if self.velocity.y > 0:
                    self.rect.bottom = tile.top
                else:
                    self.rect.top = tile.bottom
                self.position.y = self.rect.centery
                self.velocity.y = 0

    def draw(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        surface.blit(
            self.animation.image,
            self.animation.image.get_rect(center=(self.rect.centerx - camera.x, self.rect.centery - camera.y)),
        )

    def on_damage(self, damage: DamageEvent) -> None:
        self.velocity += damage.knockback


def find_best_grapple(player: Player, level: Level, camera: pygame.Vector2) -> Optional[GrapplePoint]:
    mouse_pos = pygame.Vector2(pygame.mouse.get_pos()) + camera
    best_point: Optional[GrapplePoint] = None
    best_distance = settings.GRAPPLE_RANGE
    for point in level.grapple_points:
        distance = player.position.distance_to(point.position)
        if distance <= settings.GRAPPLE_RANGE:
            if not _line_blocked(player.position, point.position, level.tiles):
                if mouse_pos.distance_to(point.position) < best_distance:
                    best_point = point
                    best_distance = mouse_pos.distance_to(point.position)
    return best_point


def _line_blocked(start: pygame.Vector2, end: pygame.Vector2, tiles: Iterable[pygame.Rect]) -> bool:
    steps = int(start.distance_to(end) / (settings.TILE_SIZE / 4)) + 1
    for i in range(1, steps):
        t = i / steps
        sample = start.lerp(end, t)
        point_rect = pygame.Rect(sample.x - 4, sample.y - 4, 8, 8)
        if any(tile.colliderect(point_rect) for tile in tiles):
            return True
    return False


def check_entity_damage(player: Player, enemies: List[Enemy], boss: Boss, projectiles: List[Projectile], dt: float) -> None:
    attack_rect = player.attack_rect if player.attack_timer > 0 else None
    for enemy in enemies[:]:
        if attack_rect and enemy.rect.colliderect(attack_rect):
            knock = pygame.Vector2(player.facing * 320, -220)
            defeated = enemy.take_damage(DamageEvent(1, knock))
            if defeated:
                enemies.remove(enemy)
                continue
        if player.rect.colliderect(enemy.rect):
            if player.velocity.y > 220:
                enemies.remove(enemy)
            else:
                knockback = pygame.Vector2(math.copysign(360, player.rect.centerx - enemy.rect.centerx), -420)
                player.take_damage(DamageEvent(settings.ENEMY_DAMAGE, knockback))
        if enemy.health <= 0:
            enemies.remove(enemy)

    if boss.health > 0 and attack_rect and boss.rect.colliderect(attack_rect):
        knock = pygame.Vector2(player.facing * 420, -320)
        boss_defeated = boss.take_damage(DamageEvent(1, knock))
        if boss_defeated:
            boss.health = 0
    if boss.health > 0 and player.rect.colliderect(boss.rect):
        knockback = pygame.Vector2(math.copysign(480, player.rect.centerx - boss.rect.centerx), -600)
        player.take_damage(DamageEvent(settings.BOSS_DAMAGE, knockback))

    for projectile in projectiles[:]:
        if not projectile.update(dt, player.level):
            projectiles.remove(projectile)
            continue
        if projectile.rect.colliderect(player.rect):
            knockback = pygame.Vector2(projectile.velocity.x * 0.35, -360)
            player.take_damage(DamageEvent(projectile.damage, knockback))
            projectiles.remove(projectile)

