from __future__ import annotations

from math import hypot
from random import uniform
from typing import TYPE_CHECKING

from .art.monsters import IDLE
from .art.props import Brazier, Shrine
from .kiventx.hall import EVEN, FLAME, LAMPS, TORCH, Lamp, Round, Wall
from .kiventx.rect import Rect
from .kiventx.tile import Tile
from .maps import Door
from .monster import Monster
from .rigs import BrazierRig, ShrineRig
from .settings import MONSTERS

if TYPE_CHECKING:
    from .kiventx.actor import Actor
    from .kiventx.hall import Color, Hall
    from .level import Level
    from .maps import Map
    from .rigs import PropPicture

# The temple of the raccoon's island. A small one comes out of the sand
# there when the raccoon that guards the place has fallen: big enough for
# its door. Who walks into that goes down into the temple itself, a map
# of its own: three rooms between walls in the rock, dark, lit by the
# torches on its walls, by the fire in its hall, by the light of the
# land in the way out, and by whatever else burns or glows in it: the
# spirits that live there, and the fire spell.

# A half tile: what its plan is told in.
UNIT: float = 32.0
# Where the small one stands on the island: the middle of its front, in
# half tiles from the map's top left corner. And how wide and how deep it
# is solid.
STANDS: tuple[float, float] = (89.0, 81.5)
SOLID: tuple[float, float] = (156.0, 58.0)
# How far from it a raccoon lives that guards it.
GUARDED: float = 500.0
# Seconds from when its guard fell to when it comes, and how long it takes
# to come up.
WAIT: float = 0.8
RISE: float = 3.0
# How near the middle of its door the player goes in.
DOOR_WIDE: float = 17.0
# How far behind its front the sill of its door is, up its steps: who is
# past that is in the door, and behind all of it but what is seen
# through the door. How far past the sill he is out of sight; and how
# far before its front he stands when he has come out.
SILL: float = 25.0
DEEP: float = 26.0
CLEAR: float = 44.0

# Where the temple itself lies in the world, its south-west corner: far
# from the land. And how large it is.
INSIDE: tuple[float, float] = (8192.0, 1024.0)
SIZE: tuple[int, int] = (24, 12)
# How tall its walls stand, and how far before one a torch burns.
TALL: float = 48.0
OUT: float = 12.0
# One dance of the flames of its fire, in seconds.
DANCE: float = 1.5

Box = tuple[float, float, float, float]
# Its walls: left, bottom, width and height of each, from its south-west
# corner. The way out is through the south one; a door leads from the hall
# to the room on each side of it.
WALLS: tuple[Box, ...] = (
    (0.0, 0.0, 10.5, 1.0), (13.5, 0.0, 10.5, 1.0),
    (0.0, 11.0, 24.0, 1.0),
    (0.0, 1.0, 1.0, 10.0), (23.0, 1.0, 1.0, 10.0),
    (7.0, 1.0, 1.0, 2.8), (7.0, 6.6, 1.0, 4.4),
    (16.0, 1.0, 1.0, 2.8), (16.0, 6.6, 1.0, 4.4),
)
# Where the middle of the way out is, along the south wall, half its
# width, and how far it leads south through the rock, up to the light of
# the land. The player walks out by himself when he is this near its
# end; he is out of sight this near it, in that light, and gone this
# near; and he comes in this far from it.
DOOR: float = 12.0
WAY_WIDE: float = 48.0
WAY: float = 96.0
LEAVES: float = 38.0
GLARE: float = 34.0
GONE_AT: float = 8.0
ENTERS: float = 52.0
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

# The light of a flame, of the land's day in the way out, as bright as
# the hour has it, and of a spirit that waits and of one that comes.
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
        land = level.land

        # The small one on the island: there from the start, under the
        # sand, and not shown. Two pictures: all of it but what is seen
        # through its door, which stands at the door's sill, and that,
        # which stands behind whoever is in the door.
        self.door: float = STANDS[0] * UNIT
        self.front: float = level.height - STANDS[1] * UNIT
        art = Shrine()
        self.shrine: ShrineRig = ShrineRig(art)
        self.doorway: ShrineRig = ShrineRig(art, True)
        level.stage.sheet.add(self.shrine)
        level.stage.sheet.add(self.doorway)
        width = art.WIDTH
        solid = ((width - SOLID[0]) / 2, 0.0, SOLID[1])
        self.body: Tile = level.add_prop(
            self.shrine, self.door - width / 2, self.front, "object",
            solid, land, SILL)
        self.within: Tile = level.add_prop(
            self.doorway, self.door - width / 2, self.front, "object",
            solid, land, SILL + DEEP + 10.0)
        land.grid.remove(self.body)
        land.grid.remove(self.within)
        self.body.show(False)
        self.within.show(False)
        self.state: int = GONE
        # Seconds until it comes, how much of it is up, and seconds until
        # the next dust rises round it.
        self.wait: float = 0.0
        self.risen: float = 0.0
        self.dust: float = 0.0
        # The raccoon that lives there guards the place.
        self.guard: Monster | None = None
        for monster in land.monsters:
            if (monster.kind.name == "raccoon" and hypot(
                    monster.home_x - self.door,
                    monster.home_y - self.front) < GUARDED):
                self.guard = monster

        # The temple itself: a map of its own, with the rock round its
        # walls and its way out on it.
        left = self.left = INSIDE[0]
        bottom = self.bottom = INSIDE[1]
        self.box: Rect = Rect(left, bottom, SIZE[0] * UNIT, SIZE[1] * UNIT)
        self.inside: Map = level.add_map(Rect(
            left - 64.0, bottom - WAY - 64.0, self.box.width + 128.0,
            self.box.height + WAY + TALL + 128.0))
        inside = self.inside
        way = left + DOOR * UNIT
        for x, y, wide, deep in WALLS:
            inside.grid.add(Tile(
                left + x * UNIT, bottom + y * UNIT, wide * UNIT, deep * UNIT,
                "edge"))
        for x, y, wide, deep in (
                (way - WAY_WIDE - 64.0, bottom - WAY, 64.0, WAY),
                (way + WAY_WIDE, bottom - WAY, 64.0, WAY),
                (way - WAY_WIDE - 64.0, bottom - WAY - 32.0,
                 2.0 * WAY_WIDE + 128.0, 32.0)):
            inside.grid.add(Tile(x, y, wide, deep, "edge"))
        hall.box = (left, bottom, self.box.width, self.box.height)
        hall.tall = TALL
        hall.mark = (left + FIRE[0] * UNIT, bottom + FIRE[1] * UNIT + 8.0,
                     RINGS)
        hall.way = (way, WAY_WIDE, WAY)
        hall.walls.extend(
            Wall(left + x * UNIT, bottom + y * UNIT, wide * UNIT, deep * UNIT)
            for x, y, wide, deep in WALLS)
        # The two ends of the way between them: the door of the small
        # one, and where the way out of the temple ends in the light.
        self.outer: Door = Door(
            land, self.door, self.front + SILL + DEEP, DEEP, self.door,
            self.front - CLEAR, "down")
        self.inner: Door = Door(
            inside, way, bottom - WAY + GONE_AT, GLARE - GONE_AT, way,
            bottom - WAY + ENTERS, "up")
        # Seconds the player has been in it: what its fire dances by.
        self.time: float = 0.0

        # What stands in it, and the round each throws its shade as.
        self.shades: list[Round] = []
        pictures = level.object_pictures
        for number, x, y, wide, deep, shade in THINGS:
            self._stand(pictures[number], x, y, wide, deep, shade)
        self.fire: BrazierRig = BrazierRig(Brazier())
        level.stage.sheet.add(self.fire)
        self._stand(self.fire, *FIRE, *BOWL)
        for x, y in SPIRITS:
            inside.monsters.append(Monster(
                level, MONSTERS["spirit"], left + x * UNIT,
                bottom + y * UNIT))

        # Its lamps: the light of the land in the way out, the torches,
        # the fire. And places for what else gives light or throws a
        # shade in it.
        self.day: Lamp = Lamp(
            way, bottom - WAY + 10.0, 60.0, 340.0, DAY, EVEN)
        self.torches: list[Lamp] = [
            Lamp(left + x * UNIT, bottom + y * UNIT - OUT, TORCH_HIGH, 260.0,
                 kind=TORCH) for x, y in TORCHES]
        for torch in self.torches:
            torch.shine(WARM, 1.5)
        self.flame: Lamp = Lamp(
            left + FIRE[0] * UNIT, bottom + FIRE[1] * UNIT + 6.0, 44.0,
            460.0, kind=FLAME)
        self.flame.shine(WARM, 1.8)
        self.spare_lamps: list[Lamp] = [Lamp() for _ in range(LAMPS)]
        self.spare_rounds: list[Round] = [Round() for _ in range(12)]

    def _stand(self, picture: PropPicture, x: float, y: float, wide: float,
               deep: float, shade: float) -> None:
        # Something that stands in the temple, the middle of its foot at
        # x, y of the plan: `wide` by `deep` of it is solid, and it throws
        # the shade of something `shade` wide from its middle.
        width = picture.art.WIDTH
        middle = self.left + x * UNIT
        foot = self.bottom + y * UNIT
        self.level.add_prop(
            picture, middle - width / 2, foot, "object",
            ((width - wide) / 2, 0.0, deep), self.inside)
        self.shades.append(Round(middle, foot + deep * 0.4, shade))

    def update(self, dt: float) -> None:
        level = self.level
        hall = self.hall
        if level.map is self.inside:
            self.time += dt
            self.fire.burn((self.time / DANCE) % 1.0)
            self._light()
            player = level.player
            if (not player.led
                    and player.hitbox.y < self.bottom - WAY + LEAVES):
                # Out into the light, and out of the small one's door.
                level.go(self.inner, self.outer)
            return
        if hall.there:
            hall.there = False
            hall.changed()
        state = self.state
        if state == GONE:
            guard = self.guard
            if guard is not None and not guard.alive:
                self.state = WAITING
                self.wait = WAIT
        elif state == WAITING:
            self.wait -= dt
            if self.wait <= 0.0:
                self._come()
        elif state == RISING:
            self._rise(dt)
        else:
            # Who walks into its door goes down into the temple.
            player = level.player
            box = player.hitbox
            if (not player.led and player.facing == "up"
                    and player.controls.y > 0 and player.busy <= 0.0
                    and abs(player.x - self.door) < DOOR_WIDE
                    and abs(box.y + box.height - self.front) < 2.0):
                level.go(self.outer, self.inner)

    def _come(self) -> None:
        # It starts to come up: solid from now on, and nobody is left in
        # it.
        level = self.level
        level.land.grid.add(self.body)
        self.risen = 0.0
        self.dust = 0.0
        self.shrine.rise(0.0)
        self.doorway.rise(0.0)
        self.body.show(True)
        self.within.show(True)
        self.state = RISING
        self._free(level.player)
        for monster in level.land.monsters:
            if monster.alive:
                self._free(monster)

    def _rise(self, dt: float) -> None:
        risen = self.risen = min(1.0, self.risen + dt / RISE)
        up = risen * risen * (3.0 - 2.0 * risen)
        self.shrine.rise(up)
        self.doorway.rise(up)
        # Dust, where it breaks through the sand.
        self.dust -= dt
        if self.dust <= 0.0 and risen < 0.9:
            self.dust = 0.08
            body = self.body
            self.level.effects.play(
                "dust", uniform(body.x - 10.0, body.x + body.width + 10.0),
                uniform(body.y - 14.0, body.y + 18.0))
        if risen >= 1.0:
            self.state = THERE

    def _free(self, actor: Actor) -> None:
        # Out of what is solid of the small one, the shortest way.
        box = actor.hitbox
        body = self.body
        if not box.overlaps(body):
            return
        left = body.x - box.x - box.width
        right = body.x + body.width - box.x
        down = body.y - box.y - box.height
        up = body.y + body.height - box.y
        dx = left if -left < right else right
        dy = down if -down < up else up
        if abs(dx) < abs(dy):
            actor.shift(dx, 0.0)
        else:
            actor.shift(0.0, dy)

    def _light(self) -> None:
        # What shines in the temple and what throws a shade, as it is now.
        level = self.level
        hall = self.hall
        hall.there = True
        lamps = hall.lamps
        lamps.clear()
        # The way out is lit by what the hour makes of the day.
        sky = level.sky
        day = self.day
        day.red = DAY[0] * sky.red * 1.3
        day.green = DAY[1] * sky.green * 1.3
        day.blue = DAY[2] * sky.blue * 1.3
        lamps.append(day)
        lamps.extend(self.torches)
        lamps.append(self.flame)
        spare = self.spare_lamps
        used = 0
        for monster in level.monsters:
            if (monster.alive and monster.kind.name == "spirit"
                    and len(lamps) < LAMPS):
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
            if flame.time > 0.0 and len(lamps) < LAMPS:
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
        rounds.extend(self.shades)
        spare_rounds = self.spare_rounds
        player = level.player
        shade = spare_rounds[0]
        shade.x = player.x
        shade.y = player.hitbox.y
        shade.radius = 13.0
        rounds.append(shade)
        used = 1
        for monster in level.monsters:
            # A flame throws no shade.
            if (monster.alive and monster.kind.name != "spirit"
                    and used < len(spare_rounds)):
                shade = spare_rounds[used]
                used += 1
                shade.x = monster.x
                shade.y = monster.hitbox.y
                shade.radius = monster.kind.size * 0.2
                rounds.append(shade)
        hall.changed()

    def reset(self) -> None:
        # The small one back under the sand, as when the level starts.
        if self.state in (RISING, THERE):
            self.level.land.grid.remove(self.body)
            self.body.show(False)
            self.within.show(False)
        self.state = GONE
        self.risen = 0.0
        self.time = 0.0
        hall = self.hall
        if hall.there:
            hall.there = False
            hall.changed()
