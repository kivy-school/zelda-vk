from __future__ import annotations

from math import hypot
from typing import TYPE_CHECKING

from kivy.clock import Clock, triggered
from kivy.properties import (
    BooleanProperty,
    ListProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.widget import Widget
from kivy_vk_skia import SkiaPyCanvas

from .art.icons import SPAN, SPELLS, WeaponIcon
from .art.pad import GLYPHS, Key, Knob, Socket
from .art.weapons import WeaponArt
from .settings import STATS

if TYPE_CHECKING:
    from kivy.input.motionevent import MotionEvent

    from .art.icons import Icon
    from .kiventx.input import Controls
    from .player import Player
    from .settings import Magic, Weapon


class IconCanvas(SkiaPyCanvas):
    # An icon, drawn by Skia as large as its rect lets it be: again when
    # another is to be shown, and when the size of the rect changes.

    def __init__(self, icon: Icon | None = None) -> None:
        super().__init__()
        self.icon: Icon | None = icon

    def show(self, icon: Icon | None) -> None:
        self.icon = icon
        if self.canvas is not None:
            self.on_first_draw()
            self.ask_update()

    def on_first_draw(self) -> None:
        width, height = self.surface_size
        canvas = self.canvas
        canvas.resetMatrix()
        canvas.clear(0)
        icon = self.icon
        if icon is not None:
            scale = min(width, height) / SPAN
            canvas.translate(width / 2, height / 2)
            canvas.scale(scale, scale)
            icon.draw(canvas)


class Slot(RelativeLayout):
    # A square of the screen that shows an icon. `on_press` says it was
    # touched.
    icon: ObjectProperty = ObjectProperty(None, allownone=True)

    __events__ = ("on_press", )

    def __init__(self, **kwargs: object) -> None:
        self.picture: IconCanvas = IconCanvas()
        super().__init__(**kwargs)
        self.canvas.add(self.picture)
        self.on_size(self, self.size)

    def on_size(self, slot: Slot, size: tuple[float, float]) -> None:
        # A little room around the icon.
        inset = min(size) * 0.14
        self.picture.rect = (
            inset, inset, size[0] - 2 * inset, size[1] - 2 * inset)

    def on_icon(self, slot: Slot, icon: Icon | None) -> None:
        self.picture.show(icon)

    def on_touch_down(self, touch: MotionEvent) -> bool:
        if self.collide_point(*touch.pos):
            self.dispatch("on_press")
            return True
        return False

    def on_press(self) -> None:
        pass


class Hud(FloatLayout):
    # What the player has, drawn over the game. The level sets the values.
    # A slot that is touched asks `controls` for the next of what it shows.
    controls: ObjectProperty = ObjectProperty(None, allownone=True)
    health: NumericProperty = NumericProperty(0.0)
    max_health: NumericProperty = NumericProperty(1.0)
    energy: NumericProperty = NumericProperty(0.0)
    max_energy: NumericProperty = NumericProperty(1.0)
    exp: NumericProperty = NumericProperty(0)
    weapon_icon: ObjectProperty = ObjectProperty(None, allownone=True)
    spell_icon: ObjectProperty = ObjectProperty(None, allownone=True)
    # How dark the game is under it, 0 to 1: on the way from one map to
    # another.
    dark: NumericProperty = NumericProperty(0.0)

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        # Each icon is made when it is first shown, and kept.
        self.icons: dict[str, Icon] = {}

    def show_weapon(self, weapon: Weapon) -> None:
        icon = self.icons.get(weapon.name)
        if icon is None:
            icon = self.icons[weapon.name] = WeaponIcon(
                WeaponArt(weapon.name))
        self.weapon_icon = icon

    def show_spell(self, spell: Magic) -> None:
        icon = self.icons.get(spell.name)
        if icon is None:
            icon = self.icons[spell.name] = SPELLS[spell.name]()
        self.spell_icon = icon


# How much of the pad shows while no finger is on it.
PAD_REST: float = 0.75
# Of the socket's radius: the knob's own, how far it goes from the middle,
# and how far before it asks for a direction.
KNOB: float = 0.5
REACH: float = 0.62
DEAD: float = 0.22
# The sine of 22.5 degrees: a direction is one of eight, each as wide.
EIGHTH: float = 0.3827


class Stick(Widget):
    # The stick of the pad: a socket with a knob in it, which asks
    # `controls` for the direction the knob is pushed in. A finger put down
    # anywhere on the widget has the socket under it, and the knob follows
    # the finger from there; let go, the socket is back at `home`.
    controls: ObjectProperty = ObjectProperty(None, allownone=True)
    radius: NumericProperty = NumericProperty(60.0)
    home: ListProperty = ListProperty([0.0, 0.0])

    def __init__(self, **kwargs: object) -> None:
        self.socket: IconCanvas = IconCanvas(Socket())
        self.knob: IconCanvas = IconCanvas(Knob())
        self.held: bool = False
        self.middle_x: float = 0.0
        self.middle_y: float = 0.0
        super().__init__(**kwargs)
        self.canvas.add(self.socket)
        self.canvas.add(self.knob)
        self.opacity = PAD_REST
        self.rest()

    def on_home(self, stick: Stick, home: list[float]) -> None:
        self.rest()

    def on_radius(self, stick: Stick, radius: float) -> None:
        self.rest()

    def rest(self) -> None:
        if not self.held:
            self.place(self.home[0], self.home[1])

    def place(self, x: float, y: float) -> None:
        # The socket with its middle there, the knob in the middle of it.
        radius = self.radius
        self.middle_x = x
        self.middle_y = y
        self.socket.rect = (x - radius, y - radius, 2 * radius, 2 * radius)
        self.move_knob(0.0, 0.0)

    def move_knob(self, dx: float, dy: float) -> None:
        half = self.radius * KNOB
        self.knob.rect = (self.middle_x + dx - half,
                          self.middle_y + dy - half, 2 * half, 2 * half)

    def follow(self, touch: MotionEvent) -> None:
        dx = touch.x - self.middle_x
        dy = touch.y - self.middle_y
        distance = hypot(dx, dy)
        radius = self.radius
        if distance < radius * DEAD:
            self.controls.push(0, 0)
        else:
            side = distance * EIGHTH
            self.controls.push(
                (dx > side) - (dx < -side), (dy > side) - (dy < -side))
        reach = radius * REACH
        if distance > reach:
            dx *= reach / distance
            dy *= reach / distance
        self.move_knob(dx, dy)

    def on_touch_down(self, touch: MotionEvent) -> bool:
        if (self.held or self.controls is None
                or not self.collide_point(*touch.pos)):
            return False
        touch.grab(self)
        self.held = True
        self.opacity = 1.0
        # Under the finger, as far as all of it stays on the widget.
        radius = self.radius
        self.place(min(max(touch.x, self.x + radius), self.right - radius),
                   min(max(touch.y, self.y + radius), self.top - radius))
        self.follow(touch)
        return True

    def on_touch_move(self, touch: MotionEvent) -> bool:
        if touch.grab_current is not self:
            return False
        self.follow(touch)
        return True

    def on_touch_up(self, touch: MotionEvent) -> bool:
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        self.held = False
        self.opacity = PAD_REST
        self.controls.push(0, 0)
        self.rest()
        return True


class PadButton(Widget):
    # A round button of the pad: `controls` holds `action` for as long as
    # a finger is on it.
    controls: ObjectProperty = ObjectProperty(None, allownone=True)
    action: StringProperty = StringProperty("")

    def __init__(self, **kwargs: object) -> None:
        self.picture: IconCanvas = IconCanvas()
        self.held: bool = False
        super().__init__(**kwargs)
        self.canvas.add(self.picture)
        self.opacity = PAD_REST
        self.bind(pos=self.fit, size=self.fit)
        self.fit()

    def fit(self, *args: object) -> None:
        self.picture.rect = (self.x, self.y, self.width, self.height)

    def on_action(self, button: PadButton, action: str) -> None:
        self.picture.show(Key(GLYPHS[action]()))

    def on_touch_down(self, touch: MotionEvent) -> bool:
        if (self.held or self.controls is None
                or hypot(touch.x - self.center_x, touch.y - self.center_y)
                > self.width / 2):
            return False
        touch.grab(self)
        self.held = True
        self.opacity = 1.0
        self.controls.hold(self.action)
        return True

    def on_touch_up(self, touch: MotionEvent) -> bool:
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        self.held = False
        self.opacity = PAD_REST
        self.controls.drop(self.action)
        return True


class GamePad(FloatLayout):
    # The pad of a screen that is touched, where there are no keys: a
    # stick and the buttons of the actions, laid out in the kv file.
    controls: ObjectProperty = ObjectProperty(None, allownone=True)


class UpgradePanel(BoxLayout):
    # One stat of the upgrade menu.
    index: NumericProperty = NumericProperty(0)
    title: StringProperty = StringProperty("")
    value: NumericProperty = NumericProperty(0.0)
    maximum: NumericProperty = NumericProperty(1.0)
    cost: NumericProperty = NumericProperty(0)
    selected: BooleanProperty = BooleanProperty(False)
    menu: ObjectProperty = ObjectProperty(None)

    def on_touch_down(self, touch: MotionEvent) -> bool:
        if self.menu.opacity and self.collide_point(*touch.pos):
            self.menu.selected = self.index
            self.menu.dispatch("on_buy", self.index)
            return True
        return False


class UpgradeMenu(BoxLayout):
    # Where exp is spent on the player's stats. `on_buy` asks for one.
    selected: NumericProperty = NumericProperty(0)

    __events__ = ("on_buy", )

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.panels: list[UpgradePanel] = [
            UpgradePanel(index=index, title=stat.name, menu=self)
            for index, stat in enumerate(STATS)
        ]
        for panel in self.panels:
            self.add_widget(panel)
        self.on_selected(self, 0)

    def on_selected(self, instance: UpgradeMenu, selected: int) -> None:
        for panel in self.panels:
            panel.selected = panel.index == selected

    def move(self, step: int) -> None:
        self.selected = (self.selected + step) % len(self.panels)

    def show(self, player: Player) -> None:
        for panel, stat in zip(self.panels, STATS):
            panel.value = player.stats[panel.index]
            panel.maximum = stat.maximum
            panel.cost = player.costs[panel.index]

    def on_buy(self, index: int) -> None:
        pass


class DebugPanel(Widget):
    fps: StringProperty = StringProperty()

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.update_fps()

    @triggered(0.05, True)
    def update_fps(self) -> None:
        self.fps = str(int(Clock.get_fps()))
