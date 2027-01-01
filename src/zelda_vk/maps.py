from __future__ import annotations

from math import ceil
from typing import TYPE_CHECKING

from .kiventx.grid import Grid
from .settings import TILE_SIZE

if TYPE_CHECKING:
    from .kiventx.rect import Rect
    from .monster import Monster


class Map:
    # One map of the game: where it lies in the world, what is solid on
    # it, and who lives there. The level is on one of them at a time.
    __slots__ = ("box", "grid", "monsters")

    def __init__(self, box: Rect) -> None:
        self.box: Rect = box
        self.grid: Grid = Grid(
            ceil(box.width / TILE_SIZE), ceil(box.height / TILE_SIZE),
            TILE_SIZE, box.x, box.y)
        self.monsters: list[Monster] = []


class Door:
    # One end of a way between two maps: the map it is on; where the
    # player's feet are when he is in it, and out of sight; how far from
    # there he begins to go out of sight; and where his feet are when he
    # has come out of it, and which way he looks then.
    __slots__ = ("facing", "on", "out_x", "out_y", "reach", "x", "y")

    def __init__(self, on: Map, x: float, y: float, reach: float,
                 out_x: float, out_y: float, facing: str) -> None:
        self.on: Map = on
        self.x: float = x
        self.y: float = y
        self.reach: float = reach
        self.out_x: float = out_x
        self.out_y: float = out_y
        self.facing: str = facing
