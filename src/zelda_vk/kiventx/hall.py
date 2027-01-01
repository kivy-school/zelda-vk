from __future__ import annotations

import struct
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from kivy_vk.graphics.vk_instructions import ShaderBuffer, VkShader

# The kinds of lamp, as the shaders know them: one that shines evenly, a
# flame, which flickers, a flame in a holder on a wall, which the ground
# paints there, and the fire of a spell, in which what stands there burns.
EVEN: float = 0.0
FLAME: float = 1.0
TORCH: float = 2.0
BLAZE: float = 3.0
# How many lamps the shaders take.
LAMPS: int = 16

Color = tuple[float, float, float]


class Wall:
    # A wall that stands on the ground: its middle, half its size, and
    # how much of the height of the hall's walls it has.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f")

    __slots__ = ("half_height", "half_width", "share", "x", "y")

    def __init__(self, x: float, y: float, width: float, height: float,
                 share: float = 1.0) -> None:
        # From its left and bottom edge.
        self.half_width: float = width / 2
        self.half_height: float = height / 2
        self.x: float = x + self.half_width
        self.y: float = y + self.half_height
        self.share: float = share

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(
            self.PACKED, self.x, self.y, self.half_width, self.half_height,
            self.share, 0.0, 0.0, 0.0)


class Lamp:
    # A light: where it is and how high over the ground, how far it
    # shines, its colour, as bright as it is, and its kind.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f")

    __slots__ = ("blue", "green", "high", "kind", "reach", "red", "x", "y")

    def __init__(self, x: float = 0.0, y: float = 0.0, high: float = 0.0,
                 reach: float = 1.0, color: Color = (0.0, 0.0, 0.0),
                 kind: float = EVEN) -> None:
        self.x: float = x
        self.y: float = y
        self.high: float = high
        self.reach: float = reach
        self.red: float = color[0]
        self.green: float = color[1]
        self.blue: float = color[2]
        self.kind: float = kind

    def shine(self, color: Color, power: float) -> None:
        self.red = color[0] * power
        self.green = color[1] * power
        self.blue = color[2] * power

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(
            self.PACKED, self.x, self.y, self.high, self.reach,
            self.red, self.green, self.blue, self.kind)


class Round:
    # Something round that stands in the light and throws a shade: where
    # its foot is, and how wide it is from its middle.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 16x")

    __slots__ = ("radius", "x", "y")

    def __init__(self, x: float = 0.0, y: float = 0.0,
                 radius: float = 0.0) -> None:
        self.x: float = x
        self.y: float = y
        self.radius: float = radius

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(self.PACKED, self.x, self.y, self.radius, 0.0)


class Parts:
    # The second input of the shaders that know a hall: its walls, then
    # its lamps, then the round things, one after the other.
    NONE: ClassVar[struct.Struct] = struct.Struct("<32x")

    def __init__(self, hall: Hall) -> None:
        self.hall: Hall = hall

    def packed_size(self) -> None:
        return None

    def pack(self, buffer: ShaderBuffer) -> None:
        hall = self.hall
        for wall in hall.walls:
            wall.pack(buffer)
        for lamp in hall.lamps:
            lamp.pack(buffer)
        for thing in hall.rounds:
            thing.pack(buffer)
        if not (hall.walls or hall.lamps or hall.rounds):
            # A list of nothing is no list: one that takes up no room.
            buffer.pack(self.NONE)


class Hall:
    # Walls on the ground with the dark between them, and the lamps that
    # shine there: a map of its own, which the ground paints while the
    # camera is `there`, and whose lamps light whoever stands in it. An
    # input of the shaders of both, beside their own; `parts` is another.
    #
    # Whoever changes it says so with `changed()`.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f 4f 4f 4f")
    BLOCK: ClassVar[str] = "uInput_hall.Hall"
    PARTS: ClassVar[str] = "uInput_list_hall.Part"

    def __init__(self) -> None:
        # The left, bottom, width and height of its outer walls.
        self.box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        # How tall its walls stand, and whether the camera is in it.
        self.tall: float = 0.0
        self.there: bool = False
        # Where its floor is carved in rings, and how wide.
        self.mark: tuple[float, float, float] = (0.0, 0.0, 0.0)
        # The way out, south through its south wall: where its middle is,
        # half its width, and how far it leads.
        self.way: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.walls: list[Wall] = []
        self.lamps: list[Lamp] = []
        self.rounds: list[Round] = []
        self.parts: Parts = Parts(self)
        # Counts up with every change.
        self.version: int = 0

    def changed(self) -> None:
        self.version += 1

    def light(self, shader: VkShader) -> None:
        # Give it to a shader that takes a hall.
        shader.set_block(self.BLOCK, self)
        shader.set_block(self.PARTS, self.parts)

    def packed_size(self) -> int:
        return self.PACKED.size

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(
            self.PACKED, *self.box, self.tall, float(self.there), 0.0, 0.0,
            len(self.walls), len(self.lamps), len(self.rounds), 0.0,
            *self.mark, 0.0, *self.way, 0.0)
