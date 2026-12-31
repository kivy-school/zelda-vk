from __future__ import annotations

from random import choice, uniform
from typing import TYPE_CHECKING

from .art.monsters import IDLE
from .art.props import Brazier
from .kiventx.hall import EVEN, FLAME, LAMPS, TORCH, Lamp, Round, Wall
from .kiventx.rect import Rect
from .kiventx.tile import Tile
from .monster import Monster
from .rigs import BrazierRig
from .settings import MONSTERS

if TYPE_CHECKING:
    from .kiventx.actor import Actor
    from .kiventx.hall import Color, Hall
    from .level import Level
    from .rigs import PropPicture

# The temple under the sand of the raccoon's island: it comes out of the
# ground when the raccoon that guards the place has fallen. Three rooms
# between walls, dark inside, lit by the torches on its walls, by the
# fire in its hall, by the day in its door, and by whatever else burns
# or glows in it: the spirits that live there, and the fire spell.

# A half tile: what its plan is told in.
UNIT: float = 32.0
# Its north-west corner, in half tiles from the map's top left one, and
# how large it is: south of it the island is left free, to walk round to
# its door.
CORNER: tuple[int, int] = (78, 78)
SIZE: tuple[int, int] = (24, 12)
# How tall its walls stand, and how far before one a torch burns.
TALL: float = 48.0
OUT: float = 12.0
# Seconds from when its guard fell to when it comes, how long it takes to
# come up, and one dance of the flames of its fire.
WAIT: float = 0.8
RISE: float = 3.0
DANCE: float = 1.5
# How much of it is there when what stands in it comes up too.
FURNISHED: float = 0.62

Box = tuple[float, float, float, float]
# Its walls: left, bottom, width and height of each, from its south-west
# corner. The way in is through the south one; a door leads from the hall
# to the room on each side of it.
WALLS: tuple[Box, ...] = (
    (0.0, 0.0, 10.5, 1.0), (13.5, 0.0, 10.5, 1.0),
    (0.0, 11.0, 24.0, 1.0),
    (0.0, 1.0, 1.0, 10.0), (23.0, 1.0, 1.0, 10.0),
    (7.0, 1.0, 1.0, 2.8), (7.0, 6.6, 1.0, 4.4),
    (16.0, 1.0, 1.0, 2.8), (16.0, 6.6, 1.0, 4.4),
)
# Where the middle of the way in is, along the south wall.
DOOR: float = 12.0
# Where a torch burns, and how high on its wall: along that, and where
# the wall's southern face is. Two in the corners of the north wall, two
# on the posts of the doors of the hall.
TORCHES: tuple[tuple[float, float], ...] = (
    (1.9, 11.0), (22.1, 11.0), (7.5, 6.6), (16.5, 6.6))
TORCH_HIGH: float = 28.0
# Where the fire stands in the hall: its floor is carved in rings round it,
# this wide.
FIRE: tuple[float, float] = (12.0, 5.2)
RINGS: float = 88.0
# What stands in it: which of the map's objects, where the middle of its
# foot is, how wide and how deep its solid part, and how wide the round
# it throws its shade as.
THINGS: tuple[tuple[str, float, float, float, float, float], ...] = (
    ("14", 9.3, 3.1, 50.0, 18.0, 20.0),
    ("14", 14.7, 3.1, 50.0, 18.0, 20.0),
    ("14", 9.3, 7.3, 50.0, 18.0, 20.0),
    ("14", 14.7, 7.3, 50.0, 18.0, 20.0),
    ("19", 12.0, 9.6, 96.0, 22.0, 36.0),
    ("20", 4.7, 9.5, 112.0, 24.0, 40.0),
    ("15", 19.3, 9.5, 100.0, 24.0, 36.0),
)
# The fire's own solid part and round.
BOWL: tuple[float, float, float] = (40.0, 16.0, 16.0)
# Where a spirit lives, in the room on each side.
SPIRITS: tuple[tuple[float, float], ...] = ((4.0, 4.8), (20.0, 4.8))

# The light of a flame, of the day in the door, and of a spirit that
# waits and of one that comes.
WARM: Color = (1.0, 0.64, 0.32)
DAY: Color = (0.94, 0.97, 1.0)
COLD: Color = (0.5, 0.78, 1.0)
HOT: Color = (1.0, 0.56, 0.24)

GONE: int = 0
WAITING: int = 1
RISING: int = 2
THERE: int = 3


class Temple:
    def __init__(self, level: Level, hall: Hall) -> None:
        self.level: Level = level
        self.hall: Hall = hall
        left = self.left = CORNER[0] * UNIT
        bottom = self.bottom = level.height - (CORNER[1] + SIZE[1]) * UNIT
        self.box: Rect = Rect(left, bottom, SIZE[0] * UNIT, SIZE[1] * UNIT)
        self.walls: list[Wall] = [
            Wall(left + x * UNIT, bottom + y * UNIT, width * UNIT,
                 height * UNIT) for x, y, width, height in WALLS]
        # What is solid of it: its walls, and then what stands in it.
        self.tiles: list[Tile] = [
            Tile(left + x * UNIT, bottom + y * UNIT, width * UNIT,
                 height * UNIT, "edge") for x, y, width, height in WALLS]
        self.solid: list[Tile] = []
        # What of the map it stands on, and is not there while it is.
        self.taken: list[Tile] = []
        self.state: int = GONE
        # Seconds until it comes, and since it did.
        self.wait: float = 0.0
        self.time: float = 0.0
        self.there: float = 0.0
        self.furnished: bool = False
        self.dust: float = 0.0
        # The raccoon that lives where it comes up guards the place.
        self.guard: Monster | None = None
        for monster in level.monsters:
            if (monster.kind.name == "raccoon"
                    and _holds(self.box, monster.home_x, monster.home_y)):
                self.guard = monster

        # What stands in it: there from the start, and not shown.
        self.things: list[Tile] = []
        self.shades: list[Round] = []
        pictures = level.object_pictures
        for number, x, y, wide, deep, shade in THINGS:
            self._stand(pictures[number], x, y, wide, deep, shade)
        self.fire: BrazierRig = BrazierRig(Brazier())
        level.stage.sheet.add(self.fire)
        self._stand(self.fire, *FIRE, *BOWL)
        self.spirits: list[Monster] = []
        for x, y in SPIRITS:
            spirit = Monster(level, MONSTERS["spirit"], left + x * UNIT,
                             bottom + y * UNIT)
            spirit.sleep()
            self.spirits.append(spirit)
            level.monsters.append(spirit)

        # Its lamps: the day in the door, the torches, the fire. And
        # places for what else gives light or throws a shade in it.
        self.day: Lamp = Lamp(
            left + DOOR * UNIT, bottom - 44.0, 72.0, 350.0, kind=EVEN)
        self.torches: list[Lamp] = [
            Lamp(left + x * UNIT, bottom + y * UNIT - OUT, TORCH_HIGH, 260.0,
                 kind=TORCH) for x, y in TORCHES]
        self.flame: Lamp = Lamp(
            left + FIRE[0] * UNIT, bottom + FIRE[1] * UNIT + 6.0, 44.0,
            460.0, kind=FLAME)
        self.spare_lamps: list[Lamp] = [Lamp() for _ in range(LAMPS)]
        self.spare_rounds: list[Round] = [Round() for _ in range(12)]

    def _stand(self, picture: PropPicture, x: float, y: float, wide: float,
               deep: float, shade: float) -> None:
        # Something that stands in it, the middle of its foot at x, y of
        # the plan: `wide` by `deep` of it is solid, and it throws the
        # shade of something `shade` wide from its middle.
        level = self.level
        width = picture.art.WIDTH
        middle = self.left + x * UNIT
        foot = self.bottom + y * UNIT
        tile = level.add_prop(
            picture, middle - width / 2, foot, "object",
            ((width - wide) / 2, 0.0, deep))
        level.grid.remove(tile)
        tile.show(False)
        self.things.append(tile)
        self.shades.append(Round(middle, foot + deep * 0.4, shade))

    def update(self, dt: float) -> None:
        state = self.state
        if state == GONE:
            guard = self.guard
            if guard is not None and not guard.alive:
                self.state = WAITING
                self.wait = WAIT
            return
        if state == WAITING:
            self.wait -= dt
            if self.wait > 0.0:
                return
            self._come()
        self.time += dt
        if self.state == RISING:
            self._rise(dt)
        self.fire.burn((self.time / DANCE) % 1.0)
        self._light()

    def _come(self) -> None:
        # It starts to come up: what stood there goes, its walls are
        # solid, and nobody is left in one.
        level = self.level
        grid = level.grid
        for kind in ("object", "grass"):
            tile = grid.find(self.box, kind)
            while tile is not None:
                tile.show(False)
                grid.remove(tile)
                self.taken.append(tile)
                tile = grid.find(self.box, kind)
        for tile in self.tiles:
            grid.add(tile)
            self.solid.append(tile)
        self._free_all()
        hall = self.hall
        box = self.box
        hall.box = (box.x, box.y, box.width, box.height)
        hall.full = TALL
        hall.mark = (self.left + FIRE[0] * UNIT,
                     self.bottom + FIRE[1] * UNIT + 8.0, RINGS)
        hall.walls.extend(self.walls)
        self.there = 0.0
        self.dust = 0.0
        self.time = 0.0
        self.state = RISING

    def _rise(self, dt: float) -> None:
        level = self.level
        self.there = min(1.0, self.there + dt / RISE)
        # Dust, where its walls break through the sand.
        self.dust -= dt
        if self.dust <= 0.0:
            self.dust = 0.07
            wall = choice(self.tiles)
            level.effects.play(
                "dust", uniform(wall.x, wall.x + wall.width),
                uniform(wall.y, wall.y + wall.height))
        if not self.furnished and self.there >= FURNISHED:
            self.furnished = True
            grid = level.grid
            for tile in self.things:
                tile.show(True)
                grid.add(tile)
                self.solid.append(tile)
                level.effects.play("dust", tile.center_x, tile.y + 30.0)
            self._free_all()
        if self.there >= 1.0:
            self.state = THERE
            for spirit in self.spirits:
                spirit.reset()
                level.effects.play("nova", spirit.x, spirit.y)

    def _free_all(self) -> None:
        level = self.level
        self._free(level.player)
        for monster in level.monsters:
            if monster.alive:
                self._free(monster)

    def _free(self, actor: Actor) -> None:
        # Out of what is solid of the temple, the shortest way.
        box = actor.hitbox
        for _ in range(4):
            inside: Tile | None = None
            for tile in self.solid:
                if box.overlaps(tile):
                    inside = tile
                    break
            if inside is None:
                return
            left = inside.x - box.x - box.width
            right = inside.x + inside.width - box.x
            down = inside.y - box.y - box.height
            up = inside.y + inside.height - box.y
            dx = left if -left < right else right
            dy = down if -down < up else up
            if abs(dx) < abs(dy):
                actor.shift(dx, 0.0)
            else:
                actor.shift(0.0, dy)
        # Nowhere near: before its door.
        actor.place(self.left + DOOR * UNIT, self.bottom - 40.0)

    def _light(self) -> None:
        # What shines in it and what throws a shade, as it is now.
        level = self.level
        hall = self.hall
        there = self.there
        eased = there * there * (3.0 - 2.0 * there)
        hall.there = there
        hall.tall = TALL * eased
        lamps = hall.lamps
        lamps.clear()
        self.day.shine(DAY, 1.2 * there)
        lamps.append(self.day)
        # A torch is on the wall, and comes up with it.
        high = TORCH_HIGH - TALL + hall.tall
        if high > 3.0:
            for torch in self.torches:
                torch.high = high
                torch.shine(WARM, 1.5)
                lamps.append(torch)
        if self.furnished:
            self.flame.shine(WARM, 1.8 * min(1.0, (there - FURNISHED) * 6.0))
            lamps.append(self.flame)
        spare = self.spare_lamps
        used = 0
        near = self.box
        for monster in level.monsters:
            if (monster.alive and monster.kind.name == "spirit"
                    and len(lamps) < LAMPS
                    and _holds(near, monster.x, monster.y)):
                lamp = spare[used]
                used += 1
                lamp.x = monster.x
                lamp.y = monster.hitbox.y
                lamp.high = 30.0
                lamp.reach = 200.0
                if monster.state == IDLE:
                    lamp.kind = EVEN
                    lamp.shine(COLD, 1.5)
                else:
                    lamp.kind = FLAME
                    lamp.shine(HOT, 1.9)
                lamps.append(lamp)
        burns = level.effects.durations["flame"]
        for flame in level.flames:
            if (flame.time > 0.0 and len(lamps) < LAMPS
                    and _holds(near, flame.center_x, flame.center_y)):
                lamp = spare[used]
                used += 1
                lamp.x = flame.center_x
                lamp.y = flame.y + 8.0
                lamp.high = 20.0
                lamp.reach = 170.0
                lamp.kind = FLAME
                # It flares up, and dies down.
                gone = 1.0 - flame.time / burns
                lamp.shine(HOT, 1.8 * min(1.0, gone * 5.0, (1.0 - gone) * 3.0))
                lamps.append(lamp)

        rounds = hall.rounds
        rounds.clear()
        if self.furnished:
            rounds.extend(self.shades)
        spare_rounds = self.spare_rounds
        used = 0
        player = level.player
        if _holds(near, player.x, player.hitbox.y):
            shade = spare_rounds[used]
            used += 1
            shade.x = player.x
            shade.y = player.hitbox.y
            shade.radius = 13.0
            rounds.append(shade)
        for monster in level.monsters:
            # A flame throws no shade.
            if (monster.alive and monster.kind.name != "spirit"
                    and used < len(spare_rounds)
                    and _holds(near, monster.x, monster.hitbox.y)):
                shade = spare_rounds[used]
                used += 1
                shade.x = monster.x
                shade.y = monster.hitbox.y
                shade.radius = monster.kind.size * 0.2
                rounds.append(shade)
        hall.changed()

    def reset(self) -> None:
        # Back under the sand, as when the level starts.
        for spirit in self.spirits:
            spirit.sleep()
        if self.state in (RISING, THERE):
            grid = self.level.grid
            for tile in self.solid:
                grid.remove(tile)
            self.solid.clear()
            for tile in self.things:
                tile.show(False)
            for tile in self.taken:
                tile.show(True)
                grid.add(tile)
            self.taken.clear()
            hall = self.hall
            hall.there = 0.0
            hall.tall = 0.0
            hall.walls.clear()
            hall.lamps.clear()
            hall.rounds.clear()
            hall.changed()
        self.furnished = False
        self.there = 0.0
        self.state = GONE


def _holds(box: Rect, x: float, y: float) -> bool:
    return (box.x <= x < box.x + box.width
            and box.y <= y < box.y + box.height)
