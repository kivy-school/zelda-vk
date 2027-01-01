from __future__ import annotations

import struct
from random import random
from typing import TYPE_CHECKING, ClassVar, NamedTuple

from kivent_core.systems.gamesystem import GameSystem
from kivy.resources import resource_find
from kivy_vk.graphics.vk_instructions import (
    VkDraw, VkRenderContext, VkShader)

from .sky import Sky

if TYPE_CHECKING:
    from kivent_core.systems.gameview import GameView
    from kivy_vk.graphics.vk_instructions import ShaderBuffer

    from .stage import Stage

# The kinds the shader draws: leaves that burst out, rings of light round
# somebody, a line of ground that catches fire, leaves that whirl inward,
# lightning, a crescent, scratches, smoke, a burst of rays, and the light
# in the air round what glows.
LEAVES: int = 0
MEND: int = 1
FIRE: int = 2
STORM: int = 3
BOLT: int = 4
SLASH: int = 5
CLAW: int = 6
PUFF: int = 7
NOVA: int = 8
GLOW: int = 9

# What the shader leaves round the line of a FIRE in its square, in units
# of the world: from each end of the line to the square's edge, under
# the line, and over one that leads north or south. How tall the square
# of one that leads east or west is, and how wide that of the others.
EDGE: float = 44.0
LOW: float = 44.0
HIGH: float = 90.0
ACROSS: float = 170.0
UPRIGHT: float = 150.0
# And under the feet of whoever a MEND is round.
FEET: float = 40.0

Color = tuple[float, float, float]


class Look(NamedTuple):
    # How an effect looks: which kind, how wide and tall it is in the
    # world, how far above where it is played its middle is, how many
    # seconds it lasts, its colour and that of its dark side, and the
    # way it leads, for a kind that leads somewhere: east, north, west
    # or south, 0 to 3.
    kind: int
    width: float
    height: float
    rise: float
    time: float
    tint: Color
    shade: Color
    way: float = 0.0


NOTHING: Look = Look(LEAVES, 0.0, 0.0, 0.0, 1.0, (0.0, 0.0, 0.0),
                     (0.0, 0.0, 0.0))


def fire(long: float, time: float, tint: Color,
         shade: Color) -> dict[str, Look]:
    # The looks of a FIRE whose line is `long`, by the way it leads. It
    # is played where the middle of its line is on the ground.
    flat = (long + 2 * EDGE, ACROSS, ACROSS / 2 - LOW)
    tall = (UPRIGHT, long + LOW + HIGH, (HIGH - LOW) / 2)
    return {
        "right": Look(FIRE, *flat, time, tint, shade, 0.0),
        "up": Look(FIRE, *tall, time, tint, shade, 1.0),
        "left": Look(FIRE, *flat, time, tint, shade, 2.0),
        "down": Look(FIRE, *tall, time, tint, shade, 3.0),
    }


def mend(width: float, height: float, time: float, tint: Color,
         shade: Color) -> Look:
    # The look of a MEND. It is played where the feet are of whoever it
    # is round.
    return Look(MEND, width, height, height / 2 - FEET, time, tint, shade)


class Spark:
    # One effect that plays, or a place for one.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f 4f 4f")

    __slots__ = ("look", "seed", "time", "x", "y")

    def __init__(self) -> None:
        self.look: Look = NOTHING
        # What is left of it, in seconds.
        self.time: float = 0.0
        self.x: float = 0.0
        self.y: float = 0.0
        self.seed: float = 0.0

    def pack(self, buffer: ShaderBuffer) -> None:
        look = self.look
        tint = look.tint
        shade = look.shade
        buffer.pack(
            self.PACKED, self.x - look.width / 2,
            self.y + look.rise - look.height / 2, look.width, look.height,
            look.kind, 1.0 - self.time / look.time, self.seed,
            look.time - self.time, tint[0], tint[1], tint[2], look.way,
            shade[0], shade[1], shade[2], 1.0)


class Scene:
    # The input of the effects' shader: what the camera shows of the
    # world and whether this is the time they are drawn over what stands
    # on the map, then the effects that play.
    HEAD: ClassVar[struct.Struct] = struct.Struct("<4f f 44x")

    def __init__(self, shown: list[Spark], front: bool) -> None:
        self.left: float = 0.0
        self.bottom: float = 0.0
        self.width: float = 1.0
        self.height: float = 1.0
        self.front: float = float(front)
        self.shown: list[Spark] = shown

    def packed_size(self) -> None:
        return None

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(self.HEAD, self.left, self.bottom, self.width,
                    self.height, self.front)
        for spark in self.shown:
            spark.pack(buffer)
        if not self.shown:
            # A list of nothing is no list: one that takes up no room.
            buffer.pack(self.HEAD, 0.0, 0.0, 0.0, 0.0, 0.0)


class Effects(GameSystem):
    # The layer over everything: what plays once and is gone, such as the
    # leaves of cut grass. A shader of PySpirv's draws all that play in one
    # pass. The places for them are made at the start and used again and
    # again, so that playing one makes nothing new.
    #
    # It draws them a second time, in `behind`: whoever puts that under
    # what stands on the map has the far side there of what goes round
    # somebody.
    COUNT: int = 48

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.looks: dict[str, Look] = {}
        # How many seconds each lasts.
        self.durations: dict[str, float] = {}
        self.pool: list[Spark] = [Spark() for _ in range(self.COUNT)]
        shown: list[Spark] = []
        self.scenes: tuple[Scene, Scene] = (
            Scene(shown, True), Scene(shown, False))
        path = resource_find("shaders/sparks.spv")
        self.shaders: tuple[VkShader, VkShader] = (
            VkShader(path, input=self.scenes[0]),
            VkShader(path, input=self.scenes[1]))
        self.draws: tuple[VkDraw, VkDraw] = (
            VkDraw(vertices=6, instances=1), VkDraw(vertices=6, instances=1))
        context = VkRenderContext(
            shader=self.shaders[0], blend="premultiplied")
        context.add(self.draws[0])
        self.canvas.add(context)
        self.behind: VkRenderContext = VkRenderContext(
            shader=self.shaders[1], blend="premultiplied")
        self.behind.add(self.draws[1])
        self._camera: GameView | None = None
        self._empty: bool = False
        # A morning that stays, until there is another sky.
        self.under(Sky(1.0, 1.0, 0.25))

    def under(self, sky: Sky) -> None:
        # The sky whose light shows what gives none itself: leaves,
        # dust.
        self.sky: Sky = sky
        for shader in self.shaders:
            sky.light(shader)

    def among(self, stage: Stage) -> None:
        # The stage with what stands on the map: what burns on the ground
        # is hidden by whatever stands nearer than it.
        for shader in self.shaders:
            stage.show(shader)

    def load(self, looks: dict[str, Look]) -> None:
        # The effects there are to play, by name.
        self.looks = looks
        self.durations = {name: look.time for name, look in looks.items()}

    def play(self, name: str, x: float, y: float) -> Spark | None:
        # The one that plays it, for whoever moves it meanwhile: none if
        # all play already.
        for spark in self.pool:
            if spark.time <= 0.0:
                look = spark.look = self.looks[name]
                spark.time = look.time
                spark.x = x
                spark.y = y
                spark.seed = random()
                return spark
        return None

    def advance(self, dt: float) -> None:
        # The game's time went on: so do the effects.
        for spark in self.pool:
            if spark.time > 0.0:
                spark.time -= dt

    def clear(self) -> None:
        for spark in self.pool:
            spark.time = 0.0

    def _update(self, dt: float) -> None:
        # Once a frame, not in steps of a fixed length.
        self.update(dt)

    def update(self, dt: float) -> None:
        scenes = self.scenes
        shown = scenes[0].shown
        shown.clear()
        for spark in self.pool:
            if spark.time > 0.0:
                shown.append(spark)
        if not shown:
            if self._empty:
                return
            self._empty = True
        else:
            self._empty = False
            camera = self._camera
            if camera is None:
                camera = self._camera = self.gameworld.system_manager[
                    self.gameview]
            scale = camera.camera_scale
            for scene in scenes:
                scene.left = -camera.camera_pos[0]
                scene.bottom = -camera.camera_pos[1]
                scene.width = camera.width * scale
                scene.height = camera.height * scale
        count = max(len(shown), 1)
        for draw in self.draws:
            draw.instances = count
        for shader in self.shaders:
            shader.update()
