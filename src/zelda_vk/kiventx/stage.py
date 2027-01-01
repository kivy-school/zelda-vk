from __future__ import annotations

import struct
from operator import attrgetter
from typing import TYPE_CHECKING, ClassVar

import skia
from kivent_core.systems.gamesystem import GameSystem
from kivy.resources import resource_find
from kivy_vk_skia import SkiaPyCanvas
from kivy_vk.graphics.vk_instructions import (
    VkDraw, VkRenderContext, VkShader)

from .hall import Hall
from .sky import Sky

if TYPE_CHECKING:
    from kivent_core.systems.gameview import GameView
    from kivent_core.systems.position_systems import PositionComponent2D
    from kivy_vk.graphics.vk_instructions import ShaderBuffer

# Where the sheet is put: far from anything the camera shows.
AWAY: float = -1.0e5

_HEIGHT = attrgetter("height")
_FOOT = attrgetter("foot")
# The cell of a picture there is none of.
_NONE: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


class Picture:
    # One picture on the sheet: `width` by `height` units, with (0, 0) of
    # what is drawn `origin_x` in from its left edge and `origin_y` down
    # from its top one. Drawn once, however many things of the world show
    # it.
    #
    # A class of its own draws in `paint()`. Whoever changes what it shows
    # calls `redraw()`: it is drawn again when it is next seen, and not
    # otherwise.
    #
    # What has a body has a second picture, its `relief`, of how that
    # leans: the light falls on its colours by it. Its `paint()` draws the
    # one or, with `lean`, the other.

    def __init__(self, width: float, height: float, origin_x: float,
                 origin_y: float) -> None:
        self.width: float = width
        self.height: float = height
        self.origin_x: float = origin_x
        self.origin_y: float = origin_y
        # From (0, 0) down to its bottom edge.
        self.below: float = height - origin_y
        # How far under (0, 0) the ground is that what it shows stands
        # on: its shadow lies from there.
        self.stands: float = 0.0
        # Where it is on the sheet: in units, and as parts of the whole.
        self.left: float = 0.0
        self.top: float = 0.0
        self.cell: tuple[float, float, float, float] = _NONE
        self.stale: bool = True
        self.relief: Picture | None = None

    def redraw(self) -> None:
        self.stale = True
        if self.relief is not None:
            self.relief.stale = True

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        pass


class Relief(Picture):
    # How the bodies of another picture lean: as large as it, beside it on
    # the sheet, and drawn by it.

    def __init__(self, of: Picture) -> None:
        super().__init__(of.width, of.height, of.origin_x, of.origin_y)
        self.of: Picture = of

    def paint(self, canvas: skia.Canvas, lean: bool = False) -> None:
        self.of.paint(canvas, True)


class Sheet(SkiaPyCanvas):
    # One surface of Skia's with every picture of the game on it, each in
    # a place of its own. A unit of the world is as many pixels on it as
    # on the screen, whatever the size of the window: the camera that
    # shows the world shows the sheet, where nobody looks.
    WIDTH: float = 1280.0
    GAP: float = 2.0

    def __init__(self) -> None:
        super().__init__()
        self.pictures: list[Picture] = []
        self.height: float = 0.0
        self._clip: skia.Rect = skia.Rect.MakeEmpty()

    def add(self, picture: Picture) -> None:
        self.pictures.append(picture)
        if picture.relief is not None:
            self.pictures.append(picture.relief)

    def lay_out(self) -> None:
        # Every picture gets its place, in rows, the tallest first. To be
        # called when all of them were added.
        width = self.WIDTH
        gap = self.GAP
        x = y = gap
        row = 0.0
        for picture in sorted(self.pictures, key=_HEIGHT, reverse=True):
            if x + picture.width + gap > width:
                x = gap
                y += row + gap
                row = 0.0
            picture.left = x
            picture.top = y
            x += picture.width + gap
            row = max(row, picture.height)
        height = self.height = y + row + gap
        for picture in self.pictures:
            picture.cell = (
                picture.left / width, picture.top / height,
                picture.width / width, picture.height / height)
        self.rect = (AWAY, AWAY, width, height)

    def on_first_draw(self) -> None:
        # A surface, new and empty: all of it is drawn.
        if not self.height:
            return
        width, height = self.surface_size
        canvas = self.canvas
        canvas.resetMatrix()
        canvas.scale(width / self.WIDTH, height / self.height)
        for picture in self.pictures:
            self.draw(picture)

    def draw(self, picture: Picture) -> None:
        # The picture again, in its place, over nothing.
        canvas = self.canvas
        clip = self._clip
        clip.setXYWH(
            picture.left, picture.top, picture.width, picture.height)
        canvas.save()
        canvas.clipRect(clip)
        canvas.clear(skia.ColorTRANSPARENT)
        canvas.translate(
            picture.left + picture.origin_x, picture.top + picture.origin_y)
        picture.paint(canvas)
        canvas.restore()
        picture.stale = False


class Stand:
    # What the stage has of an entity: the picture that shows it, with its
    # (0, 0) where the entity is. `drop` is how far below that it stands
    # on the ground: what stands lower is drawn over what stands higher.
    # `gone` is how much of it is out of sight, 0 to 1. KivEnt sets
    # `picture` and what else the entity was made with.
    PACKED: ClassVar[struct.Struct] = struct.Struct("<4f 4f 4f 4f")

    __slots__ = ("_id", "drop", "entity_id", "foot", "gone", "ground",
                 "hidden", "picture", "position", "x", "y")

    def __init__(self, component_id: int) -> None:
        self._id: int = component_id
        self.entity_id: int = -1
        self.picture: Picture | None = None
        self.position: PositionComponent2D | None = None
        self.drop: float = 0.0
        self.hidden: bool = False
        self.gone: float = 0.0
        # Of the frame that is drawn: the bottom left corner of the
        # picture in the world, where it stands for what is before it
        # and what behind, and the ground under what it shows.
        self.x: float = 0.0
        self.y: float = 0.0
        self.foot: float = 0.0
        self.ground: float = 0.0

    def pack(self, buffer: ShaderBuffer) -> None:
        picture = self.picture
        relief = picture.relief
        buffer.pack(
            self.PACKED, self.x, self.y, picture.width, picture.height,
            *picture.cell, *(_NONE if relief is None else relief.cell),
            self.position.x, self.foot, self.ground, self.gone)


class Scene:
    # The input of the stage's shader: what the camera shows of the world,
    # how large the sheet is in pixels, how many shadows are drawn (one
    # of each stand, or none), how many stands are in sight, and those
    # stands, from the back to the front.
    HEAD: ClassVar[struct.Struct] = struct.Struct("<4f 2f 24x 2f 8x")
    NONE: ClassVar[struct.Struct] = struct.Struct("<64x")

    def __init__(self) -> None:
        self.left: float = 0.0
        self.bottom: float = 0.0
        self.width: float = 1.0
        self.height: float = 1.0
        self.sheet_width: float = 1.0
        self.sheet_height: float = 1.0
        self.shadows: int = 0
        self.shown: list[Stand] = []

    def packed_size(self) -> None:
        return None

    def pack(self, buffer: ShaderBuffer) -> None:
        buffer.pack(
            self.HEAD, self.left, self.bottom, self.width, self.height,
            self.sheet_width, self.sheet_height, self.shadows,
            len(self.shown))
        for stand in self.shown:
            stand.pack(buffer)
        if not self.shown:
            # A list of nothing is no list: one that takes up no room.
            buffer.pack(self.NONE)


class Stage(GameSystem):
    # The layer of the game with everything that stands on the map: what
    # grows and lies there, and who walks among it. Skia draws each
    # picture once, on one sheet; a shader of PySpirv's puts the stands
    # the camera shows on the screen in one draw, those further back
    # first, and before them the shadow each throws. On the land the sky
    # lights them, the one `under()` says; in a hall its lamps do:
    # `light()` says which.

    STANDS: ClassVar[str] = "uInput_list_Stand"

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.sheet: Sheet = Sheet()
        self.scene: Scene = Scene()
        self.shader: VkShader = VkShader(
            resource_find("shaders/stage.spv"), input=self.scene,
            textures={"pictures": self.sheet})
        self.draw: VkDraw = VkDraw(vertices=6, instances=1)
        context = VkRenderContext(shader=self.shader, blend="premultiplied")
        context.add(self.draw)
        self.canvas.add(self.sheet)
        self.canvas.add(context)
        self._camera: GameView | None = None
        # None, and a morning that stays, until there are others.
        self.light(Hall())
        self.under(Sky(1.0, 1.0, 0.25))

    def light(self, hall: Hall) -> None:
        # The hall whose lamps light what stands in it.
        self.hall: Hall = hall
        hall.light(self.shader)

    def under(self, sky: Sky) -> None:
        # The sky whose light falls on what stands on the land.
        self.sky: Sky = sky
        sky.light(self.shader)

    def show(self, shader: VkShader) -> None:
        # Give what stands on the map, and the sheet with its pictures,
        # to another shader that takes them: one that draws something
        # which stands among them.
        shader.set_block(self.STANDS, self.scene)
        shader.set_texture("pictures", self.sheet)

    def _update(self, dt: float) -> None:
        # Once a frame, not in steps of a fixed length.
        self.update(dt)

    def init_component(self, component_index: int, entity_id: int, zone: str,
                       args: dict[str, object]) -> None:
        # A stand of its own in place of the component KivEnt made.
        stand = Stand(component_index)
        stand.entity_id = entity_id
        for name, value in args.items():
            setattr(stand, name, value)
        stand.position = self.gameworld.entities[entity_id].position
        self.components[component_index] = stand

    def update(self, dt: float) -> None:
        camera = self._camera
        if camera is None:
            camera = self._camera = self.gameworld.system_manager[self.gameview]
        scale = camera.camera_scale
        scene = self.scene
        left = scene.left = -camera.camera_pos[0]
        bottom = scene.bottom = -camera.camera_pos[1]
        scene.width = camera.width * scale
        scene.height = camera.height * scale
        right = left + scene.width
        top = bottom + scene.height
        sheet = self.sheet
        size = sheet.surface_size
        if size is not None:
            scene.sheet_width, scene.sheet_height = size
        # Shadows, where the sun or the moon shines: not in a hall.
        sky = self.sky
        shaded = sky.dark > 0.004 and not self.hall.there
        long_x = sky.long_x
        long_y = sky.long_y
        shown = scene.shown
        shown.clear()
        drawn = False
        for stand in self.components:
            if stand is None or stand.hidden:
                continue
            picture: Picture = stand.picture
            position = stand.position
            x = stand.x = position.x - picture.origin_x
            y = stand.y = position.y - picture.below
            ground = position.y - picture.stands
            seen = (x < right and x + picture.width > left and y < top
                    and y + picture.height > bottom)
            if not seen and shaded:
                # Out of sight itself, its shadow may reach into it.
                reach_x = long_x * picture.height
                reach_y = long_y * picture.height
                seen = (
                    x + (reach_x if reach_x < 0.0 else 0.0) < right
                    and x + picture.width
                    + (reach_x if reach_x > 0.0 else 0.0) > left
                    and ground + (reach_y if reach_y < 0.0 else 0.0) < top
                    and ground + (reach_y if reach_y > 0.0 else 0.0)
                    > bottom)
            if seen:
                stand.foot = position.y - stand.drop
                stand.ground = ground
                shown.append(stand)
                if picture.stale and size is not None:
                    sheet.draw(picture)
                    relief = picture.relief
                    if relief is not None:
                        sheet.draw(relief)
                    drawn = True
        if drawn:
            sheet.ask_update()
        # Nearly in order already: the map is made from its top row down.
        shown.sort(key=_FOOT, reverse=True)
        scene.shadows = len(shown) if shaded else 0
        self.draw.instances = max(len(shown), 1) + scene.shadows
        self.shader.update()
