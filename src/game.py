"""Entry point for the grappling-hook metroidvania prototype."""
from __future__ import annotations

from typing import List

import pygame

from . import settings
from .entities import Boss, Enemy, Player, Projectile, check_entity_damage, find_best_grapple
from .level import Level


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.mixer.quit()
        self.screen = pygame.display.set_mode((settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT))
        pygame.display.set_caption("Starhook Citadel")
        self.clock = pygame.time.Clock()
        self.level = Level()
        self.player = Player(self.level)
        self.enemies: List[Enemy] = [Enemy(spawn.position) for spawn in self.level.enemy_spawns]
        self.boss = Boss(self.level.boss_spawn.position)
        self.projectiles: List[Projectile] = []
        self.camera = pygame.Vector2(0, 0)
        self.running = True
        self.state = "intro"
        self.state_timer = 0.0
        self.font_small = pygame.font.SysFont(settings.FONT_NAME, 20)
        self.font_large = pygame.font.SysFont(settings.FONT_NAME, 42)
        self.background_gradient = self._make_background()
        self.boss_defeated = False

    def _make_background(self) -> pygame.Surface:
        surf = pygame.Surface((settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT))
        for y in range(settings.SCREEN_HEIGHT):
            t = y / settings.SCREEN_HEIGHT
            colour = pygame.Color(
                int(settings.SKY.r * (1 - t) + 12 * t),
                int(settings.SKY.g * (1 - t) + 18 * t),
                int(settings.SKY.b * (1 - t) + 42 * t),
            )
            pygame.draw.line(surf, colour, (0, y), (settings.SCREEN_WIDTH, y))
        return surf

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(settings.FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                if event.key == pygame.K_e:
                    target = find_best_grapple(self.player, self.level, self.camera)
                    self.player.request_grapple(target)
                if event.key == pygame.K_q:
                    self.player.release_grapple()
                if event.key == pygame.K_j:
                    self.player.start_attack()
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_e:
                    self.player.release_grapple()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    target = find_best_grapple(self.player, self.level, self.camera)
                    self.player.request_grapple(target)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    self.player.release_grapple()

    def update(self, dt: float) -> None:
        keys = pygame.key.get_pressed()
        if self.state == "intro":
            self.state_timer += dt
            if self.state_timer > 1.4:
                self.state = "playing"
                self.state_timer = 0
            return

        if self.state == "playing":
            self.player.update(dt, keys, self.level)
            for enemy in self.enemies:
                enemy.update(dt, self.level)
            if self.boss.health > 0:
                self.boss.update(dt, self.level, self.player, self.projectiles)
            check_entity_damage(self.player, self.enemies, self.boss, self.projectiles, dt)
            self._update_camera()
            self._check_outcomes()
        elif self.state in {"victory", "defeat"}:
            self.state_timer += dt
            if self.state_timer > 3.0:
                self.reset()

    def _update_camera(self) -> None:
        target = pygame.Vector2(self.player.rect.center)
        self.camera.x = target.x - settings.SCREEN_WIDTH / 2
        self.camera.y = target.y - settings.SCREEN_HEIGHT / 2
        self.camera.x = max(0, min(self.camera.x, self.level.pixel_width - settings.SCREEN_WIDTH))
        self.camera.y = max(0, min(self.camera.y, self.level.pixel_height - settings.SCREEN_HEIGHT))

    def _check_outcomes(self) -> None:
        if self.player.health <= 0:
            self.state = "defeat"
            self.state_timer = 0
            return
        if self.boss.health <= 0:
            self.boss.health = 0
            self.boss_defeated = True
            if self.level.exit_rect.colliderect(self.player.rect):
                self.state = "victory"
                self.state_timer = 0

    def reset(self) -> None:
        self.player = Player(self.level)
        self.enemies = [Enemy(spawn.position) for spawn in self.level.enemy_spawns]
        self.boss = Boss(self.level.boss_spawn.position)
        self.projectiles.clear()
        self.state = "playing"
        self.state_timer = 0
        self.boss_defeated = False

    def draw(self) -> None:
        self.screen.blit(self.background_gradient, (0, 0))
        pygame.draw.rect(self.screen, settings.GROUND, (0, settings.SCREEN_HEIGHT - 180, settings.SCREEN_WIDTH, 180))
        self.level.draw_tiles(self.screen, self.camera)
        self.level.draw_grapple_points(self.screen, self.camera)
        if self.boss_defeated:
            exit_rect = self.level.exit_rect.move(-self.camera.x, -self.camera.y)
            glow_surface = pygame.Surface(exit_rect.size, pygame.SRCALPHA)
            glow_colour = (settings.HEALTH_GREEN.r, settings.HEALTH_GREEN.g, settings.HEALTH_GREEN.b, 90)
            pygame.draw.rect(glow_surface, glow_colour, glow_surface.get_rect(), border_radius=12)
            self.screen.blit(glow_surface, exit_rect)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera)
        for projectile in self.projectiles:
            projectile.draw(self.screen, self.camera)
        self.boss.draw(self.screen, self.camera)
        self.player.draw(self.screen, self.camera)
        self._draw_ui()
        if self.state == "intro":
            self._draw_intro()
        elif self.state == "victory":
            self._draw_center_message("Citadel Cleansed!", settings.HEALTH_GREEN)
        elif self.state == "defeat":
            self._draw_center_message("Fallen Ranger", settings.HEALTH_RED)
        pygame.display.flip()

    def _draw_ui(self) -> None:
        margin = 20
        bar_width = 220
        bar_height = 20
        pct = max(0.0, min(1.0, self.player.health / self.player.max_health))
        pygame.draw.rect(self.screen, settings.WHITE, (margin - 2, margin - 2, bar_width + 4, bar_height + 4), border_radius=6)
        inner_width = int(bar_width * pct)
        pygame.draw.rect(self.screen, settings.HEALTH_RED, (margin, margin, bar_width, bar_height), border_radius=4)
        pygame.draw.rect(self.screen, settings.HEALTH_GREEN, (margin, margin, inner_width, bar_height), border_radius=4)
        text = self.font_small.render("Press E or LMB to grapple, J to slash", True, settings.WHITE)
        self.screen.blit(text, (margin, margin + 28))
        boss_pct = max(0.0, min(1.0, self.boss.health / self.boss.max_health))
        boss_width = 320
        pygame.draw.rect(
            self.screen,
            settings.WHITE,
            (settings.SCREEN_WIDTH - boss_width - margin - 2, margin - 2, boss_width + 4, bar_height + 4),
            border_radius=6,
        )
        pygame.draw.rect(
            self.screen,
            settings.HEALTH_RED,
            (settings.SCREEN_WIDTH - boss_width - margin, margin, boss_width, bar_height),
            border_radius=4,
        )
        pygame.draw.rect(
            self.screen,
            settings.BOSS_COLOUR,
            (settings.SCREEN_WIDTH - boss_width - margin, margin, int(boss_width * boss_pct), bar_height),
            border_radius=4,
        )

    def _draw_center_message(self, text: str, colour: pygame.Color) -> None:
        surf = self.font_large.render(text, True, colour)
        rect = surf.get_rect(center=(settings.SCREEN_WIDTH / 2, settings.SCREEN_HEIGHT / 2))
        self.screen.blit(surf, rect)

    def _draw_intro(self) -> None:
        text = self.font_large.render("Starhook Ranger", True, settings.WHITE)
        rect = text.get_rect(center=(settings.SCREEN_WIDTH / 2, settings.SCREEN_HEIGHT / 2 - 60))
        self.screen.blit(text, rect)
        subtitle = self.font_small.render("Descend, grapple and defeat the Citadel mind.", True, settings.WHITE)
        sub_rect = subtitle.get_rect(center=(settings.SCREEN_WIDTH / 2, settings.SCREEN_HEIGHT / 2))
        self.screen.blit(subtitle, sub_rect)


if __name__ == "__main__":
    Game().run()

