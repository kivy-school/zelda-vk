from __future__ import annotations

import struct
from math import cos, hypot, pi, sin, sqrt
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from kivy_vk.graphics.vk_instructions import ShaderBuffer, VkShader

Color = tuple[float, float, float]

# How far the light stands to the left of the map when it comes up and to
# its right when it goes down, and how far to the north of it all the way:
# what it shines on throws its shadow down the screen.
ACROSS: float = 0.9
NORTH: float = 0.45
# How high it stands at the horizon, where 1 is as high as it gets.
HORIZON: float = 0.2
# How high it is, of that, when all of it is up.
UP: float = 0.24
# Below how high the sun's light is warm, and none of it white.
WARM_UP: float = 0.66
# What the light makes of white: the sun when it is high, when it is low,
# the moon, and no light but the sky's, between the two.
WHITE: Color = (1.0, 1.0, 1.0)
WARM: Color = (1.0, 0.8, 0.6)
MOON: Color = (0.42, 0.54, 0.9)
DUSK: Color = (0.5, 0.52, 0.82)
# How much the moon shapes what it falls on, where the sun is 1.
MOONLIGHT: float = 0.6
# How much of the night there is between the two, where the moon is 1.
HALF_LIT: float = 0.5
# How dark a shadow of the sun is and one of the moon, how long one gets
# at most for a unit of height, and how much softer its edge is for each.
SUN_SHADE: float = 0.36
MOON_SHADE: float = 0.26
LONGEST: float = 2.4
SOFTER: float = 0.035


def _step(low: float, high: float, value: float) -> float:
    # From 0 to 1 between two values, evenly at both ends.
    part = min(max((value - low) / (high - low), 0.0), 1.0)
    return part * part * (3.0 - 2.0 * part)


class Sky:
    # The light of the land as the hour has it: the sun for `day` seconds,
    # then the moon for `night`, each from the left of the map to its
    # right. An input of the shaders that take one, beside their own.
    #
    # `turn()` moves the hour on; the shaders are told by whoever calls it.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f 4f")
    BLOCK: ClassVar[str] = "uInput_sky.Sky"

    __slots__ = ("blue", "dark", "day", "green", "high", "long_x", "long_y",
                 "night", "north", "power", "red", "right", "soft", "start",
                 "time", "unlit")

    def __init__(self, day: float, night: float, start: float) -> None:
        self.day: float = day
        self.night: float = night
        # Seconds into the day when the game starts, and now.
        self.start: float = start
        self.time: float = start
        # Towards the light, 1 long, and how much it shapes.
        self.right: float = 0.0
        self.north: float = 0.0
        self.high: float = 1.0
        self.power: float = 1.0
        # What it makes of white, and how much of the night there is.
        self.red: float = 1.0
        self.green: float = 1.0
        self.blue: float = 1.0
        self.unlit: float = 0.0
        # How far a shadow reaches for a unit of height, how dark it is,
        # and how much softer for a unit of height.
        self.long_x: float = 0.0
        self.long_y: float = 0.0
        self.dark: float = 0.0
        self.soft: float = SOFTER
        self.turn(0.0)

    def reset(self) -> None:
        self.time = self.start
        self.turn(0.0)

    def turn(self, dt: float) -> None:
        # The hour, `dt` seconds on.
        time = self.time = (self.time + dt) % (self.day + self.night)
        by_day = time < self.day
        part = time / self.day if by_day else (time - self.day) / self.night
        # Up on the left, over the top, down on the right.
        rise = sin(pi * part)
        x = -cos(pi * part) * ACROSS
        z = HORIZON + (1.0 - HORIZON) * rise
        long = sqrt(x * x + NORTH * NORTH + z * z)
        right = self.right = x / long
        north = self.north = NORTH / long
        high = self.high = z / long
        # How much of it is over the horizon: its light comes and goes
        # with that, and between the sun and the moon there is neither.
        up = _step(0.0, UP, rise)
        if by_day:
            warm = 1.0 - _step(0.1, WARM_UP, rise)
            self.red = DUSK[0] + (WHITE[0] + (WARM[0] - WHITE[0]) * warm
                                  - DUSK[0]) * up
            self.green = DUSK[1] + (WHITE[1] + (WARM[1] - WHITE[1]) * warm
                                    - DUSK[1]) * up
            self.blue = DUSK[2] + (WHITE[2] + (WARM[2] - WHITE[2]) * warm
                                   - DUSK[2]) * up
            self.power = up
            self.unlit = HALF_LIT * (1.0 - up)
            self.dark = SUN_SHADE * up
        else:
            self.red = DUSK[0] + (MOON[0] - DUSK[0]) * up
            self.green = DUSK[1] + (MOON[1] - DUSK[1]) * up
            self.blue = DUSK[2] + (MOON[2] - DUSK[2]) * up
            self.power = MOONLIGHT * up
            self.unlit = HALF_LIT + (1.0 - HALF_LIT) * up
            self.dark = MOON_SHADE * up
        # A shadow lies away from the light, and no longer than LONGEST.
        long_x = -right / high
        long_y = -north / high
        most = LONGEST / max(hypot(long_x, long_y), LONGEST)
        self.long_x = long_x * most
        self.long_y = long_y * most

    def light(self, shader: VkShader) -> None:
        # Give it to a shader that takes a sky.
        shader.set_block(self.BLOCK, self)

    def packed_size(self) -> int:
        return self.PACKED.size

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(
            self.PACKED, self.right, self.north, self.high, self.power,
            self.red, self.green, self.blue, self.unlit,
            self.long_x, self.long_y, self.dark, self.soft)
