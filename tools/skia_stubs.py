#!/usr/bin/env python3
# skia-python's stubs, for a build for a phone
# ============================================
#
# kivy-vk-skia writes the stubs of its skia module from a module that loads
# on the machine that builds. One built for iOS or for Android does not load
# there: such a build takes the stubs that the build for the machine itself
# left in the checkout, of the same Python.
#
# In the action a phone is built in a new checkout, and the wheels of the
# build for the machine are at hand. This puts the stubs of those wheels
# where that build would have left them::
#
#     python tools/skia_stubs.py wheels kivy-vk-skia
#
# The stubs say the same for every machine: for each Python the folder has
# such a wheel for, the first one is taken. It needs only Python.

# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

#: The project whose wheels hold the stubs, as a wheel is named by it, and
#: the folder of the stubs in a wheel.
PROJECT: str = 'kivy_vk_skia'
STUBS: str = 'skia-stubs'

#: What the platform of a wheel for a phone starts with: its module loaded
#: on no machine that built it, and its stubs are taken from another.
PHONES: tuple[str, ...] = ('ios_', 'android_')

#: Where kivy-vk-skia keeps what it builds of skia-python, from its
#: checkout: a folder for each machine and Python, named by them at its
#: end, with the stubs in ``stubs`` of it.
BUILT: str = 'build/skia-python'
FOLDER: str = 'wheel-cpython-{}'


def log(message: str) -> None:
    print('[stubs] {}'.format(message), flush=True)


def take(wheel: Path, stubs: Path) -> int:
    # The files of the stubs, written now: kivy-vk-skia takes no stubs that
    # are older than what the module is made of.
    count = 0
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith(STUBS + '/') and not name.endswith('/'):
                target = stubs / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
                count += 1
    return count


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Puts the stubs of skia-python, from the wheels of '
                    'kivy-vk-skia for a machine that builds, where a build '
                    'of it for a phone takes them.')
    parser.add_argument(
        'wheels', type=Path, help='the folder the wheels are in')
    parser.add_argument(
        'checkout', type=Path, help='the checkout of kivy-vk-skia')
    args = parser.parse_args(argv)

    folder: Path = args.wheels.resolve()
    built: Path = args.checkout.resolve() / BUILT
    done: list[str] = []
    for wheel in sorted(folder.glob(PROJECT + '-*.whl')):
        # A wheel is named <project>-<version>-<python>-<abi>-<platform>.
        python, _, platform = wheel.stem.split('-')[-3:]
        if platform.startswith(PHONES) or python in done:
            continue
        if not python.startswith('cp'):
            continue
        stubs = built / FOLDER.format(python[2:]) / 'stubs'
        if not take(wheel, stubs):
            raise SystemExit('{} has no {}'.format(wheel.name, STUBS))
        log('{}: {} -> {}'.format(python, wheel.name, stubs))
        done.append(python)
    if not done:
        raise SystemExit(
            'no wheel of {} for a machine that builds in {}'.format(
                PROJECT, folder))
    return 0


if __name__ == '__main__':
    sys.exit(main())
