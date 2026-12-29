from __future__ import annotations

from collections.abc import Callable

from kivy.core.window import Window


class Controls:
    # What the keys ask for, and the pad of a screen that is touched. `x`
    # and `y` are the direction held (-1, 0 or 1), `attack` says whether
    # that is held, and `listener` is called with the name of an action
    # when its key or its button goes down.
    # Kivy keeps the handlers it is bound to by weak reference.
    __slots__ = ("__weakref__", "_down", "_stick_x", "_stick_y", "attack",
                 "keymap", "listener", "x", "y")

    def __init__(self, keymap: dict[int, str],
                 listener: Callable[[str], None]) -> None:
        self.keymap: dict[int, str] = keymap
        self.listener: Callable[[str], None] = listener
        self.x: int = 0
        self.y: int = 0
        self.attack: bool = False
        # What is held, to the action it holds: a key by its code, a
        # button of the screen by its action.
        self._down: dict[int | str, str] = {}
        self._stick_x: int = 0
        self._stick_y: int = 0
        Window.bind(on_key_down=self._key_down, on_key_up=self._key_up)

    def release(self) -> None:
        self._down.clear()
        self._stick_x = self._stick_y = 0
        self._refresh()

    def hold(self, action: str) -> None:
        # A button of the screen went down: what the key of it would do.
        if action not in self._down:
            self._down[action] = action
            self._refresh()
            self.listener(action)

    def drop(self, action: str) -> None:
        if self._down.pop(action, None) is not None:
            self._refresh()

    def tap(self, action: str) -> None:
        # Asked for once, with nothing held.
        self.listener(action)

    def push(self, x: int, y: int) -> None:
        # The stick of the screen: where it is pushed, each -1, 0 or 1. A
        # side it is newly pushed to is the key of that side going down.
        before_x = self._stick_x
        before_y = self._stick_y
        if x == before_x and y == before_y:
            return
        self._stick_x = x
        self._stick_y = y
        self._refresh()
        if x and x != before_x:
            self.listener("right" if x > 0 else "left")
        if y and y != before_y:
            self.listener("up" if y > 0 else "down")

    def _key_down(self, window: object, key: int, *args: object) -> None:
        # A held key comes again and again: only its first time counts.
        if key in self.keymap and key not in self._down:
            action = self._down[key] = self.keymap[key]
            self._refresh()
            self.listener(action)

    def _key_up(self, window: object, key: int, *args: object) -> None:
        if self._down.pop(key, None) is not None:
            self._refresh()

    def _refresh(self) -> None:
        x = self._stick_x
        y = self._stick_y
        attack = False
        for action in self._down.values():
            if action == "left":
                x -= 1
            elif action == "right":
                x += 1
            elif action == "down":
                y -= 1
            elif action == "up":
                y += 1
            elif action == "attack":
                attack = True
        # Two of one direction (an arrow and a letter, a key and the
        # stick) are still one.
        self.x = max(-1, min(1, x))
        self.y = max(-1, min(1, y))
        self.attack = attack
