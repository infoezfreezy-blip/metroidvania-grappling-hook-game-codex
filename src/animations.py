"""Simple animation helpers for sprite-less visuals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import pygame


@dataclass
class AnimationFrame:
    surface: pygame.Surface
    duration: float


class Animation:
    """Cycles through pre-rendered frames."""

    def __init__(self, frames: List[AnimationFrame], loop: bool = True) -> None:
        if not frames:
            raise ValueError("Animation requires at least one frame")
        self.frames = frames
        self.loop = loop
        self._time = 0.0
        self._index = 0

    @property
    def image(self) -> pygame.Surface:
        return self.frames[self._index].surface

    def update(self, dt: float) -> None:
        self._time += dt
        while self._time >= self.frames[self._index].duration:
            self._time -= self.frames[self._index].duration
            self._index += 1
            if self._index >= len(self.frames):
                if self.loop:
                    self._index = 0
                else:
                    self._index = len(self.frames) - 1
                    break

    def reset(self) -> None:
        self._time = 0.0
        self._index = 0

