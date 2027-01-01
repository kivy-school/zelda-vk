from __future__ import annotations

from collections.abc import Callable

import skia

from .icons import GLOW, Icon, WeaponIcon
from .ink import INK, Form, Tone, box, curves, flat, line, moved, oval, star
from .weapons import WeaponArt

# The pad of a screen that is touched: a stick and round buttons, of dark
# glass the game shows through. Each is drawn in a square SPAN wide, its
# middle at (0, 0), as the icons are.

# The light on its edge, what it is, its far edge, and the rim around it.
GLASS: Tone = (0x73FFFFFF, 0x801E1B2E, 0x66000000, 0xD9F4F2FF)
# The knob of the stick, and what is drawn on the buttons with no colour
# of its own.
IVORY: Tone = (0xFFFFFFFF, 0xF0E4E1F2, 0xF0A5A0C0, INK)


class Face(Icon):
    # A round of glass: a button, and the socket of the stick.
    __slots__ = ("glass", )

    def __init__(self, radius: float = 46.0) -> None:
        self.glass: Form = Form(
            oval(0, 0, radius, radius), GLASS, 2.2, 3.6, 2.6)

    def draw(self, canvas: skia.Canvas) -> None:
        self.glass.draw(canvas)


class Key(Icon):
    # A button: `glyph` on a round of glass, small enough to stay on it.
    __slots__ = ("face", "glyph", "scale")

    def __init__(self, glyph: Icon, scale: float = 0.6) -> None:
        self.face: Face = Face()
        self.glyph: Icon = glyph
        self.scale: float = scale

    def draw(self, canvas: skia.Canvas) -> None:
        self.face.draw(canvas)
        canvas.save()
        canvas.scale(self.scale, self.scale)
        self.glyph.draw(canvas)
        canvas.restore()


class Socket(Icon):
    # What the knob of the stick sits in, with the four ways it goes.
    __slots__ = ("face", "marks", "ways")

    def __init__(self) -> None:
        self.face: Face = Face(47.0)
        self.ways: skia.Path = curves(
            ((-7, -33), (0, -40), (7, -33)),
            ((-7, 33), (0, 40), (7, 33)),
            ((-33, -7), (-40, 0), (-33, 7)),
            ((33, -7), (40, 0), (33, 7)))
        self.marks: skia.Paint = line(2.4, 0x99F4F2FF)

    def draw(self, canvas: skia.Canvas) -> None:
        self.face.draw(canvas)
        canvas.drawPath(self.ways, self.marks)


class Knob(Icon):
    # The knob: a ball with a hollow for the thumb.
    __slots__ = ("ball", "hollow", "shadow", "shadow_path")

    def __init__(self) -> None:
        ball = oval(0, 0, 40, 40)
        self.shadow_path: skia.Path = moved(ball, 2.5, 4.0)
        self.shadow: skia.Paint = flat(0x40000000)
        self.ball: Form = Form(ball, IVORY, 3.0, 6.0, 2.0)
        self.hollow: Form = Form(
            oval(0, 0, 19, 19), (IVORY[2], 0xF0C8C4DC, IVORY[0], 0x661E1B2E),
            2.0, 2.6, 1.2)

    def draw(self, canvas: skia.Canvas) -> None:
        canvas.drawPath(self.shadow_path, self.shadow)
        self.ball.draw(canvas)
        self.hollow.draw(canvas)


class SparkGlyph(Icon):
    # Magic: a light with two smaller ones.
    __slots__ = ("large", "small", "white")

    def __init__(self) -> None:
        self.large: Form = Form(
            moved(star(4, 48.0, 15.0), -6, 4), GLOW, 2.4, 4.0, 2.4)
        small = skia.Path()
        for x, y, size in ((38, -36, 17.0), (40, 40, 11.0)):
            small.addPath(star(4, size, size * 0.34), x, y)
        self.small: skia.Path = small
        self.white: skia.Paint = flat(0xFFFFFFF0)

    def draw(self, canvas: skia.Canvas) -> None:
        self.large.draw(canvas)
        canvas.drawPath(self.small, self.white)


class MenuGlyph(Icon):
    # The menu: three bars.
    __slots__ = ("bars", )

    def __init__(self) -> None:
        self.bars: list[Form] = [
            Form(box(-40, y - 8, 80, 16, 8), IVORY, 2.0, 3.4, 2.4)
            for y in (-28, 0, 28)
        ]

    def draw(self, canvas: skia.Canvas) -> None:
        for bar in self.bars:
            bar.draw(canvas)


def _blade() -> Icon:
    return WeaponIcon(WeaponArt("sword"))


# What is on the button of each action.
GLYPHS: dict[str, Callable[[], Icon]] = {
    "attack": _blade, "magic": SparkGlyph, "menu": MenuGlyph}
