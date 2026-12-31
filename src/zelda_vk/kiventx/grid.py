from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .rect import Rect
    from .tile import Tile


class Grid:
    # The solid tiles of a map, kept by the squares they touch: whoever
    # moves is checked against the few around it, not against all of them.
    # Its first square has its bottom left corner at `left`, `bottom` of
    # the world.
    __slots__ = ("bottom", "cells", "columns", "left", "rows", "size")

    def __init__(self, columns: int, rows: int, size: int,
                 left: float = 0.0, bottom: float = 0.0) -> None:
        self.columns: int = columns
        self.rows: int = rows
        self.size: int = size
        self.left: float = left
        self.bottom: float = bottom
        self.cells: list[list[Tile]] = [[] for _ in range(columns * rows)]

    def add(self, tile: Tile) -> None:
        size = self.size
        columns = self.columns
        x = tile.x - self.left
        y = tile.y - self.bottom
        last_column = min(int((x + tile.width - 0.01) // size), columns - 1)
        last_row = min(int((y + tile.height - 0.01) // size), self.rows - 1)
        for row in range(max(int(y // size), 0), last_row + 1):
            for column in range(max(int(x // size), 0), last_column + 1):
                self.cells[row * columns + column].append(tile)

    def remove(self, tile: Tile) -> None:
        size = self.size
        columns = self.columns
        x = tile.x - self.left
        y = tile.y - self.bottom
        last_column = min(int((x + tile.width - 0.01) // size), columns - 1)
        last_row = min(int((y + tile.height - 0.01) // size), self.rows - 1)
        for row in range(max(int(y // size), 0), last_row + 1):
            for column in range(max(int(x // size), 0), last_column + 1):
                self.cells[row * columns + column].remove(tile)

    def find(self, box: Rect, kind: str) -> Tile | None:
        # A tile of this kind that the box is in.
        size = self.size
        columns = self.columns
        cells = self.cells
        right = box.x + box.width
        top = box.y + box.height
        left = self.left
        bottom = self.bottom
        first_column = max(int((box.x - left) // size), 0)
        last_column = min(int((right - left) // size), columns - 1)
        last_row = min(int((top - bottom) // size), self.rows - 1)
        for row in range(max(int((box.y - bottom) // size), 0), last_row + 1):
            for column in range(first_column, last_column + 1):
                for tile in cells[row * columns + column]:
                    if (tile.kind == kind
                            and box.x < tile.x + tile.width and tile.x < right
                            and box.y < tile.y + tile.height and tile.y < top):
                        return tile
        return None

    def push_x(self, box: Rect, dx: float) -> None:
        # The box has moved by dx: back out of what it is in now.
        size = self.size
        columns = self.columns
        cells = self.cells
        top = box.y + box.height
        left = self.left
        bottom = self.bottom
        first_column = max(int((box.x - left) // size), 0)
        last_column = min(
            int((box.x + box.width - left) // size), columns - 1)
        last_row = min(int((top - bottom) // size), self.rows - 1)
        for row in range(max(int((box.y - bottom) // size), 0), last_row + 1):
            for column in range(first_column, last_column + 1):
                for tile in cells[row * columns + column]:
                    if (box.x < tile.x + tile.width
                            and tile.x < box.x + box.width
                            and box.y < tile.y + tile.height and tile.y < top):
                        if dx > 0:
                            box.x = tile.x - box.width
                        else:
                            box.x = tile.x + tile.width

    def push_y(self, box: Rect, dy: float) -> None:
        size = self.size
        columns = self.columns
        cells = self.cells
        right = box.x + box.width
        left = self.left
        bottom = self.bottom
        first_column = max(int((box.x - left) // size), 0)
        last_column = min(int((right - left) // size), columns - 1)
        last_row = min(
            int((box.y + box.height - bottom) // size), self.rows - 1)
        for row in range(max(int((box.y - bottom) // size), 0), last_row + 1):
            for column in range(first_column, last_column + 1):
                for tile in cells[row * columns + column]:
                    if (box.x < tile.x + tile.width and tile.x < right
                            and box.y < tile.y + tile.height
                            and tile.y < box.y + box.height):
                        if dy > 0:
                            box.y = tile.y - box.height
                        else:
                            box.y = tile.y + tile.height
