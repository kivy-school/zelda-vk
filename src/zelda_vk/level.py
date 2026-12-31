from __future__ import annotations

from math import hypot
from random import choice
from typing import TYPE_CHECKING

from .art.hero import HeroArt
from .art.monsters import KINDS
from .art.props import grass, objects
from .art.terrain import Terrain
from .art.weapons import WeaponArt
from .kiventx.hall import Hall
from .kiventx.rect import Rect
from .kiventx.sky import Sky
from .kiventx.tile import Tile
from .kiventx.util import import_csv_layout
from .maps import Door, Map
from .monster import Monster
from .player import Player
from .rigs import PropPicture
from .settings import (
    DAY,
    EFFECTS,
    EMPTY,
    FLAMES,
    GRASS_BODY,
    HEALTH,
    ENERGY,
    LEAF_RISE,
    LEAVES,
    MONSTER_IDS,
    MONSTERS,
    MORNING,
    NIGHT,
    OBJECT_BODY,
    PLAYER_ID,
    SPELLS,
    TILE_SIZE,
    WEAPONS,
)
from .temple import Temple

if TYPE_CHECKING:
    from kivent_core.gameworld import GameWorld
    from kivent_core.systems.gameview import GameView

    from .app import Game
    from .art.monsters import MonsterArt
    from .kiventx.effects import Effects
    from .kiventx.grid import Grid
    from .kiventx.ground import Ground
    from .kiventx.input import Controls
    from .kiventx.stage import Stage
    from .settings import Body
    from .ui import Hud


class Flame(Rect):
    # Where a flame of the fire spell burns, for `time` more seconds.
    __slots__ = ("damage", "time")

    def __init__(self) -> None:
        super().__init__(0.0, 0.0, 44.0, 48.0)
        self.damage: float = 0.0
        self.time: float = 0.0


# Seconds a map takes to go dark when the player has left it through a
# door, and the next one to come out of the dark.
PASS: float = 0.2
# The other way from each facing.
BACK: dict[str, str] = {
    "down": "up", "up": "down", "left": "right", "right": "left"}


class Level:
    def __init__(self, game: Game) -> None:
        self.game: Game = game
        self.gameworld: GameWorld = game.gameworld
        self.hud: Hud = game.hud
        self.controls: Controls = game.controls
        self.camera: GameView = self.gameworld.system_manager["camera"]
        # The ground, everything that stands on it, and the effects.
        self.ground: Ground = self.gameworld.system_manager["ground"]
        self.stage: Stage = self.gameworld.system_manager["stage"]
        self.effects: Effects = self.gameworld.system_manager["effects"]
        self.effects.load(EFFECTS)
        self.cut_grass: list[Tile] = []
        self.flames: list[Flame] = [Flame() for _ in range(4 * FLAMES)]
        self._view: list[float] = [0.0, 0.0, 0.0, 0.0]

        self.blocks: list[list[str]] = import_csv_layout(
            "assets/map/map_FloorBlocks.csv")
        self.grass: list[list[str]] = import_csv_layout(
            "assets/map/map_Grass.csv")
        self.objects: list[list[str]] = import_csv_layout(
            "assets/map/map_Objects.csv")
        self.entities: list[list[str]] = import_csv_layout(
            "assets/map/map_Entities.csv")
        # The ground, of each half of a tile.
        self.terrain: list[list[str]] = import_csv_layout(
            "assets/map/map_Terrain.csv")
        self.rows: int = len(self.blocks)
        self.columns: int = len(self.blocks[0])
        self.width: float = self.columns * TILE_SIZE
        self.height: float = self.rows * TILE_SIZE
        # The map of the land, where the game starts; the one the level
        # is on now, with what is solid on it and who lives there.
        self.land: Map = Map(Rect(0.0, 0.0, self.width, self.height))
        self.maps: list[Map] = [self.land]
        self.map: Map = self.land
        self.grid: Grid = self.land.grid
        self.monsters: list[Monster] = self.land.monsters
        # Through a door: the one the player is on his way to, on another
        # map; the one he is at, walking into it or out of it; and how
        # dark the screen is meanwhile, 0 to 1.
        self.bound: Door | None = None
        self.door: Door | None = None
        self.dark: float = 0.0
        # The light of the land: the sun for a while, then the moon.
        self.sky: Sky = Sky(DAY, NIGHT, MORNING)
        self.ground.under(self.sky)
        self.stage.under(self.sky)
        self.effects.under(self.sky)

        self.load_graphics()
        self.create_map()
        # The temple of the raccoon's island: a map of its own, which the
        # ground paints while the level is on it, and whose lamps light
        # whoever stands in it.
        hall = Hall()
        self.ground.light(hall)
        self.stage.light(hall)
        self.temple: Temple = Temple(self, hall)
        self.stage.sheet.lay_out()
        self.show_stats()

    def add_map(self, box: Rect) -> Map:
        # Another map, where `box` is in the world: far enough from the
        # others that the camera shows none of them from it.
        added = Map(box)
        self.maps.append(added)
        return added

    def load_graphics(self) -> None:
        self.ground.show(Terrain(self.terrain, TILE_SIZE / 2))

        # What Skia draws is made once: the shapes and the colours of each
        # thing, which every picture of it is drawn with.
        self.hero_art: HeroArt = HeroArt(
            tuple(WeaponArt(weapon.name) for weapon in WEAPONS))
        self.monster_art: dict[str, MonsterArt] = {
            name: KINDS[name]() for name in MONSTERS}
        # One picture of each kind of thing that stands on the map, by its
        # number in the layer of the map it is in.
        sheet = self.stage.sheet
        self.grass_pictures: dict[str, PropPicture] = {
            number: PropPicture(art) for number, art in grass().items()}
        self.object_pictures: dict[str, PropPicture] = {
            number: PropPicture(art) for number, art in objects().items()}
        for picture in self.grass_pictures.values():
            sheet.add(picture)
        for picture in self.object_pictures.values():
            sheet.add(picture)

    def create_map(self) -> None:
        half = TILE_SIZE / 2
        start = (half, half)
        # From the top row down: what stands further down is made later,
        # and so drawn over what stands behind it.
        for row in range(self.rows):
            y = (self.rows - 1 - row) * TILE_SIZE
            for column in range(self.columns):
                x = column * TILE_SIZE
                if self.blocks[row][column] != EMPTY:
                    self.grid.add(Tile(x, y, TILE_SIZE, TILE_SIZE, "edge"))
                number = self.grass[row][column]
                if number != EMPTY:
                    self.add_prop(
                        self.grass_pictures[number], x, y, "grass",
                        GRASS_BODY, self.land)
                number = self.objects[row][column]
                if number != EMPTY:
                    self.add_prop(
                        self.object_pictures[number], x, y, "object",
                        OBJECT_BODY, self.land)
                number = self.entities[row][column]
                if number == PLAYER_ID:
                    start = (x + half, y + half)
                elif number != EMPTY:
                    self.monsters.append(Monster(
                        self, MONSTERS[MONSTER_IDS[number]],
                        x + half, y + half))
        self.start: tuple[float, float] = start
        self.player: Player = Player(self, *start)

    def add_prop(self, picture: PropPicture, x: float, y: float, kind: str,
                 body: Body, on: Map, back: float = 0.0) -> Tile:
        # Something that stands on a map, the bottom left corner of its
        # ground at x, y: an entity where the middle of that ground is,
        # which the stage shows. It stands where its solid part begins,
        # or `back` behind that: whoever is in front of there is drawn
        # over it, whoever is behind it under it.
        width = picture.art.WIDTH
        inset, bottom, tall = body
        entity = self.gameworld.init_entity(
            {
                "position": (x + width / 2, y),
                "stage": {"picture": picture, "drop": -bottom - back},
            },
            ["position", "stage"],
        )
        tile = Tile(
            x + inset, y + bottom, width - 2 * inset, tall, kind,
            self.gameworld.entities[entity].stage)
        on.grid.add(tile)
        return tile

    def go(self, leave: Door, enter: Door) -> None:
        # Through a door to another map: the player walks into `leave` by
        # himself, this map goes dark, and he walks out of `enter` on the
        # other.
        if self.bound is None:
            self.bound = enter
            self.door = leave
            self.player.lead(leave.x, leave.y, BACK[leave.facing])

    def show(self, to: Map) -> None:
        # On another map from now on: nothing that burned or played on
        # the last one comes along.
        self.map = to
        self.grid = to.grid
        self.monsters = to.monsters
        for flame in self.flames:
            flame.time = 0.0
        self.effects.clear()

    def arrive(self) -> None:
        # On the other map, in the door there: he walks out of it.
        enter = self.bound
        if enter is None:
            return
        self.bound = None
        self.door = enter
        self.show(enter.on)
        player = self.player
        player.set_down(enter.x, enter.y)
        player.lead(enter.out_x, enter.out_y, enter.facing)
        player.show()
        self._veil()
        self.temple.update(0.0)
        self.follow()

    def _veil(self) -> None:
        # The player goes out of sight on the last of his way into a
        # door, and comes into it again on the first of his way out.
        door = self.door
        if door is None:
            return
        player = self.player
        if self.bound is None and not player.led:
            # He is through.
            self.door = None
            player.stand.gone = 0.0
            return
        box = player.hitbox
        far = hypot(box.x + box.width / 2 - door.x, box.y - door.y)
        player.stand.gone = max(0.0, 1.0 - far / door.reach)

    def update(self, dt: float) -> None:
        self.sky.turn(dt)
        player = self.player
        if self.bound is not None:
            # On the way to another map: nothing else moves. He walks
            # into the door, and then this map goes dark.
            if player.led:
                player.update(dt)
            else:
                self.dark = min(1.0, self.dark + dt / PASS)
                self.hud.dark = self.dark
                if self.dark >= 1.0:
                    self.arrive()
            self._veil()
            self.effects.advance(dt)
            self.follow()
            return
        if self.dark > 0.0:
            self.dark = max(0.0, self.dark - dt / PASS)
            self.hud.dark = self.dark
        player.update(dt)
        self._veil()
        if player.striking:
            self.hit(player.weapon_box, player.damage)
        for flame in self.flames:
            if flame.time > 0.0:
                flame.time -= dt
                self.hit(flame, flame.damage)
        for monster in self.monsters:
            if monster.alive:
                monster.update(dt)
        self.temple.update(dt)
        self.effects.advance(dt)
        self.follow()

    def hit(self, box: Rect, damage: float) -> None:
        # What a weapon or a flame does to the grass and the monsters in it.
        grid = self.grid
        tile = grid.find(box, "grass")
        while tile is not None:
            tile.show(False)
            grid.remove(tile)
            self.cut_grass.append(tile)
            self.effects.play(
                choice(LEAVES), tile.center_x, tile.center_y + LEAF_RISE)
            tile = grid.find(box, "grass")
        for monster in self.monsters:
            if (monster.alive and monster.hurt_time <= 0.0
                    and monster.touches(box)):
                monster.hurt(damage)

    def burn(self, x: float, y: float, damage: float) -> None:
        for flame in self.flames:
            if flame.time <= 0.0:
                flame.x = x - flame.width / 2
                flame.y = y - flame.height / 2
                flame.damage = damage
                flame.time = self.effects.durations["flame"]
                self.effects.play("flame", x, y)
                return

    def follow(self) -> None:
        # The camera shows the player in the middle, and stops at the
        # edges of the map he is on.
        camera = self.camera
        scale = camera.camera_scale
        width = camera.width * scale
        height = camera.height * scale
        box = self.map.box
        # On whole pixels: what stands on the map is drawn on them, and
        # would shift against the ground otherwise.
        left = round((box.x + _within(
            self.player.x - box.x - width / 2, box.width - width))
            / scale) * scale
        bottom = round((box.y + _within(
            self.player.y - box.y - height / 2, box.height - height))
            / scale) * scale
        view = self._view
        if (left != view[0] or bottom != view[1] or width != view[2]
                or height != view[3]):
            view[0] = left
            view[1] = bottom
            view[2] = width
            view[3] = height
            camera.camera_pos = (-left, -bottom)
            camera.update_render_state()

    def reset(self) -> None:
        # Back to how the level starts: on the land, in the morning.
        self.bound = None
        self.door = None
        self.player.stand.gone = 0.0
        self.dark = 0.0
        self.hud.dark = 0.0
        self.sky.reset()
        self.show(self.land)
        for tile in self.cut_grass:
            tile.show(True)
            self.grid.add(tile)
        self.cut_grass.clear()
        for each in self.maps:
            for monster in each.monsters:
                monster.reset()
        self.temple.reset()
        self.player.reset()
        self.player.place(*self.start)
        self.show_stats()

    def show_stats(self) -> None:
        player = self.player
        hud = self.hud
        hud.max_health = player.stats[HEALTH]
        hud.max_energy = player.stats[ENERGY]
        hud.health = player.health
        hud.energy = player.energy
        hud.exp = player.exp
        hud.show_weapon(WEAPONS[player.weapon])
        hud.show_spell(SPELLS[player.spell])


def _within(value: float, span: float) -> float:
    # A view's edge kept on a map: `span` is how far it can go. A view
    # larger than the map is centred on it.
    if span < 0.0:
        return span / 2
    return min(max(value, 0.0), span)
