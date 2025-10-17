"""Level loading and tile utilities."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Tuple

import pygame

from . import settings


@dataclass
class GrapplePoint:
    position: pygame.Vector2


@dataclass
class SpawnPoint:
    position: pygame.Vector2


@dataclass
class LevelLayout:
    tiles: List[pygame.Rect]
    grapple_points: List[GrapplePoint]
    enemy_spawns: List[SpawnPoint]
    boss_spawn: SpawnPoint
    player_spawn: SpawnPoint
    exit_rect: pygame.Rect


LEVEL_MAP = [
    "################################################################",
    "#..............................................................#",
    "#..............................................................#",
    "#....................................E.........................#",
    "#.............G.................................................#",
    "#..............................#####............................#",
    "#.............#####.........................#####...............#",
    "#.......................G............................G..........#",
    "#.........P.....................................................#",
    "######...............###########.........................#######",
    "#....#..........................#####..........................#",
    "#....#.........................................................#",
    "#....###############.........................###################",
    "#..................#............................................#",
    "#..................#....................E.......................#",
    "#..................#########.........................###########",
    "#.........................#...........G........................#",
    "#..E......................#.....................................#",
    "#.........................#..................................B..#",
    "################################################################",
]


CHAR_MAPPING = {
    "#": "solid",
    "G": "grapple",
    "E": "enemy",
    "P": "player",
    "B": "boss",
}


class Level:
    def __init__(self, level_map: Iterable[str] = LEVEL_MAP) -> None:
        level_rows = list(level_map)
        self.tiles: List[pygame.Rect] = []
        self.grapple_points: List[GrapplePoint] = []
        self.enemy_spawns: List[SpawnPoint] = []
        self.player_spawn: SpawnPoint | None = None
        self.boss_spawn: SpawnPoint | None = None
        self.pixel_width = len(level_rows[0]) * settings.TILE_SIZE
        self.pixel_height = len(level_rows) * settings.TILE_SIZE

        for y, line in enumerate(level_rows):
            for x, char in enumerate(line):
                tile_type = CHAR_MAPPING.get(char)
                if tile_type == "solid":
                    rect = pygame.Rect(
                        x * settings.TILE_SIZE,
                        y * settings.TILE_SIZE,
                        settings.TILE_SIZE,
                        settings.TILE_SIZE,
                    )
                    self.tiles.append(rect)
                elif tile_type == "grapple":
                    self.grapple_points.append(
                        GrapplePoint(
                            pygame.Vector2(
                                x * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                                y * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                            )
                        )
                    )
                elif tile_type == "enemy":
                    self.enemy_spawns.append(
                        SpawnPoint(
                            pygame.Vector2(
                                x * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                                y * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                            )
                        )
                    )
                elif tile_type == "player":
                    self.player_spawn = SpawnPoint(
                        pygame.Vector2(
                            x * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                            y * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                        )
                    )
                elif tile_type == "boss":
                    self.boss_spawn = SpawnPoint(
                        pygame.Vector2(
                            x * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                            y * settings.TILE_SIZE + settings.TILE_SIZE / 2,
                        )
                    )

        if not self.player_spawn:
            raise ValueError("Level requires a player spawn point")
        if not self.boss_spawn:
            raise ValueError("Level requires a boss spawn point")

        # Exit rect is near the far right of the map for a victory condition
        self.exit_rect = pygame.Rect(
            (len(level_rows[0]) - 2) * settings.TILE_SIZE,
            (len(level_rows) - 3) * settings.TILE_SIZE,
            settings.TILE_SIZE,
            settings.TILE_SIZE * 2,
        )

    def tile_collide(self, rect: pygame.Rect) -> List[pygame.Rect]:
        return [tile for tile in self.tiles if tile.colliderect(rect)]

    def draw_tiles(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        for tile in self.tiles:
            draw_rect = tile.move(-camera.x, -camera.y)
            pygame.draw.rect(surface, settings.GROUND, draw_rect)

    def draw_grapple_points(self, surface: pygame.Surface, camera: pygame.Vector2) -> None:
        for point in self.grapple_points:
            pygame.draw.circle(
                surface,
                settings.GRAPPLE_COLOUR,
                (int(point.position.x - camera.x), int(point.position.y - camera.y)),
                8,
            )

