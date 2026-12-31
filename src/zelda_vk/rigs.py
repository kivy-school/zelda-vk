from __future__ import annotations

from typing import TYPE_CHECKING

from .kiventx.stage import Picture, Relief

if TYPE_CHECKING:
    import skia

    from .art.hero import HeroArt
    from .art.monsters import MonsterArt
    from .art.props import Brazier, PropArt, Shrine


class PropPicture(Picture):
    # A kind of thing that stands on the map: one picture, for all of the
    # kind.

    def __init__(self, art: PropArt) -> None:
        side, up, down = art.SIZE
        super().__init__(2.0 * side, up + down, side, up)
        self.art: PropArt = art
        self.relief = Relief(self)

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.art.draw(canvas, lean)


class BrazierRig(PropPicture):
    # A fire that burns: drawn again when `burn()` moves its flames on,
    # and not otherwise.
    STEPS: int = 24

    def __init__(self, art: Brazier) -> None:
        super().__init__(art)
        self.fire: Brazier = art
        self.step: int = 0

    def burn(self, phase: float) -> None:
        # `phase` is where the flames are in their dance, 0 to 1.
        step = int(phase * self.STEPS) % self.STEPS
        if step != self.step:
            self.step = step
            self.redraw()

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.fire.draw(canvas, lean, self.step / self.STEPS)


class ShrineRig(PropPicture):
    # The small temple as much out of the ground as it is now: drawn
    # again when `rise()` brings more of it up, and not otherwise. All of
    # it but what is seen through its door, or with `within` only that.
    STEPS: int = 150

    def __init__(self, art: Shrine, within: bool = False) -> None:
        super().__init__(art)
        self.shrine: Shrine = art
        self.within: bool = within
        # All of it to begin with, when nobody sees it yet: what Skia sets
        # up to draw it for the first time is not set up while it comes.
        self.step: int = self.STEPS

    def rise(self, part: float) -> None:
        # `part` is how much of it stands out of the ground, 0 to 1.
        step = round(part * self.STEPS)
        if step != self.step:
            self.step = step
            self.redraw()

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.shrine.draw(canvas, lean, self.step / self.STEPS, self.within)


class HeroRig(Picture):
    # The hero as the game has him now: drawn again when `pose()` is given
    # another one, and not otherwise.

    def __init__(self, art: HeroArt) -> None:
        span = art.SPAN
        super().__init__(2.0 * span, 2.0 * span, span, span)
        self.art: HeroArt = art
        self.facing: str = "down"
        self.stride: int = 0
        self.strike: int = -1
        self.weapon: int = 0
        self.flash: bool = False
        self.stands = art.FEET
        self.relief = Relief(self)

    def pose(self, facing: str, stride: float, strike: float, weapon: int,
             flash: bool) -> None:
        # In steps the eye does not see: standing still, or holding a
        # weapon out, is one pose and one drawing.
        stride_step = round(stride * 24.0)
        strike_step = round(strike * 40.0) if strike >= 0.0 else -1
        if (facing != self.facing or stride_step != self.stride
                or strike_step != self.strike or weapon != self.weapon
                or flash != self.flash):
            self.facing = facing
            self.stride = stride_step
            self.strike = strike_step
            self.weapon = weapon
            self.flash = flash
            self.redraw()

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.art.draw(
            canvas, lean, self.facing, self.stride / 24.0,
            self.strike / 40.0 if self.strike >= 0 else -1.0, self.weapon,
            self.flash)


class MonsterRig(Picture):
    # A monster as the game has it now. The art is its kind's, shared by
    # all of the kind.

    def __init__(self, art: MonsterArt) -> None:
        span = art.SPAN
        super().__init__(2.0 * span, 2.0 * span, span, span)
        self.art: MonsterArt = art
        self.state: int = 0
        self.phase: int = 0
        self.flash: bool = False
        self.stands = art.FEET
        self.relief = Relief(self)

    def pose(self, state: int, phase: float, flash: bool) -> None:
        phase_step = int(phase * 20.0)
        if (state != self.state or phase_step != self.phase
                or flash != self.flash):
            self.state = state
            self.phase = phase_step
            self.flash = flash
            self.redraw()

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.art.draw(
            canvas, lean, self.state, self.phase / 20.0, self.flash)
