from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
import pyspirv.stdlib.fragment.sdf as sdf  # type: ignore
from pyspirv.stdlib.fragment.noise import (  # type: ignore
    gradient_noise, value_noise)
from pyspirv.stdlib.fragment.random import hash12  # type: ignore
from pyspirv.stdlib.fragment.surface import bump  # type: ignore
from hall import (  # type: ignore
    TORCH, Hall, Part, by_lamps, lamplight, met, returned, walled)

# The temple, as the ground paints it: a floor of slabs, walls of cut
# stone that stand over it, and the flames in their holders. Rock is all
# round it, dark; what light there is comes from its lamps, and falls on
# every stone by how it leans.

PAVE = float3(0.50, 0.54, 0.55)
PAVE_LIGHT = float3(0.62, 0.65, 0.62)
PAVE_DARK = float3(0.40, 0.44, 0.47)
JOINT = float3(0.17, 0.19, 0.22)
STONE = float3(0.56, 0.62, 0.54)
STONE_LIGHT = float3(0.72, 0.76, 0.66)
STONE_DARK = float3(0.43, 0.48, 0.44)
MOSS = float3(0.36, 0.52, 0.27)
IRON = float3(0.10, 0.09, 0.12)
FIRE = float3(1.0, 0.62, 0.18)
FIRE_EDGE = float3(0.95, 0.28, 0.07)
FIRE_CORE = float3(1.0, 0.96, 0.74)
ROCK = float3(0.022, 0.026, 0.04)

# How far before its wall the flame of a torch burns.
OUT = 12.0
# How large a slab of the floor is, and half of how wide the joint
# between two.
SLAB = float2(58.0, 42.0)
GAP = 1.4
# How far in from its edge a slab is worn round, how deep the joints lie
# under it, and how much higher or lower one slab lies than the next.
WORN = 6.0
DEEP = 3.0
UNEVEN = 1.2
# In how many steps the eye's line is followed down into the joints at
# most.
STEPS = 8.0


def cushion(local: float2, half: float2, gap: float, worn: float) -> float3:
    # A block worn round at its edges, at `local` from its middle: how
    # much of its height it has there, all of it on its top and none in
    # the joint round it; and how that changes to the east and the north.
    lack = max(float2(worn) - (half - gap - abs(local)), float2(0.0))
    off = min(length(lack) / worn, 1.0)
    lean = float2(0.0)
    if off < 1.0:
        lean = -2.0 * lack * sign(local) / (worn * worn)
    return float3(1.0 - off * off, lean)


def laid(at: float2) -> float3:
    # The floor at a place: how high it lies there, and how it rises to
    # the east and to the north. Slabs in rows, each row a part of a slab
    # on from the last, no slab as high as the next, and none quite even.
    row = floor(at.y / SLAB.y)
    along = at.x + SLAB.x * (
        0.5 * mod(row, 2.0) + 0.3 * hash12(float2(row, 7.0)))
    cell = float2(floor(along / SLAB.x), row)
    local = (float2(fract(along / SLAB.x), fract(at.y / SLAB.y)) - 0.5) * SLAB
    top = cushion(local, SLAB * 0.5, GAP, WORN)
    tall = DEEP + UNEVEN * (hash12(cell + 3.7) - 0.5)
    askew = (float2(hash12(cell + 4.1), hash12(cell + 9.7)) - 0.5) * 0.15
    return float3(tall * top.x - DEEP, tall * top.yz + askew * top.x)


def sunken(level: float2, unit: float) -> float2:
    # Where the eye's line that would meet a level floor at `level` meets
    # the slabs and the joints between them: it is followed north and down
    # from over the highest slab, two steps for every pixel it crosses,
    # and between the last step over the floor and the first one under it.
    high = UNEVEN * 0.5
    reach = DEEP + high
    count = clamp(ceil(2.0 * reach / unit), 2.0, STEPS)
    pace = reach / count
    at = level - float2(0.0, high)
    line = high
    surface = laid(at).x
    over = line - surface
    for walked in range(8):
        if line <= surface or float(walked) >= count:
            break
        over = line - surface
        at.y += pace
        line -= pace
        surface = laid(at).x
    under = surface - line
    at.y -= clamp(under / max(under + over, 1.0e-6), 0.0, 1.0) * pace
    return at


def carved(at: float2, hall: Hall) -> float3:
    # The rings and the rays cut into the floor round the mark: which way
    # the floor leans for them, and how deep in a cut it is.
    from_it = at - hall.mark.xy
    far = length(from_it)
    wide = hall.mark.z
    if far > wide + 8.0:
        return float3(0.0)
    out = from_it / max(far, 1.0e-4)
    # Three rings.
    cut = 3.6
    off = min(abs(far - wide), min(abs(far - wide * 0.72),
                                   abs(far - wide * 0.34)))
    ring = wide
    if abs(far - wide * 0.72) == off:
        ring = wide * 0.72
    if abs(far - wide * 0.34) == off:
        ring = wide * 0.34
    deep = 1.0 - smoothstep(cut * 0.4, cut, off)
    lean = -out * clamp((far - ring) / cut, -1.0, 1.0) * deep
    # Twelve rays between the two outer ones.
    aside = sdf.op_repeat_polar(from_it, 12.0).y
    between = smoothstep(wide * 0.72 + cut, wide * 0.72 + cut + 2.0, far) * (
        1.0 - smoothstep(wide - cut - 2.0, wide - cut, far))
    ray = (1.0 - smoothstep(cut * 0.3, cut * 0.8, abs(aside))) * between
    across = float2(-out.y, out.x)
    lean -= across * clamp(aside / cut, -1.0, 1.0) * ray
    return float3(lean * 1.5, max(deep, ray))


def paved(level: float2, unit: float,
          hall: Hall) -> tuple[float3, float3, float3]:
    # The floor the eye's line meets on its way to `level`: its colour,
    # how it faces, and where it is.
    at = sunken(level, unit)
    lie = laid(at)
    row = floor(at.y / SLAB.y)
    along = at.x + SLAB.x * (
        0.5 * mod(row, 2.0) + 0.3 * hash12(float2(row, 7.0)))
    seed = hash12(float2(floor(along / SLAB.x), row))
    color = mix(PAVE_DARK, PAVE, seed)
    color = mix(color, PAVE_LIGHT, smoothstep(0.82, 1.0, seed))
    color *= 0.88 + 0.24 * value_noise(at * 0.045)
    # The stone is worn in shallow hollows.
    here = gradient_noise(at * 0.07 + 3.0)
    worn = float2(gradient_noise(at * 0.07 + float2(0.3, 0.0) + 3.0) - here,
                  gradient_noise(at * 0.07 + float2(0.0, 0.3) + 3.0) - here)
    # How much of a slab's top there is: none in a joint, where it is
    # dark, and what lies deep gets less of the light from all around.
    top = smoothstep(-DEEP, -DEEP * 0.45, lie.x)
    color = mix(JOINT, color, top)
    color *= 0.55 + 0.45 * smoothstep(-DEEP, 0.0, lie.x)
    cut = carved(at, hall)
    color = mix(color, color * 0.55, cut.z)
    lean = lie.yz + (worn * 0.6 + cut.xy) * top
    return (color, bump(float3(0.0, 0.0, 1.0), lean, 1.0),
            float3(at, lie.x))


def coursed(along: float, up: float, full: float) -> tuple[float3, float3]:
    # The face of a wall: courses of cut stone under a coping. Its colour,
    # and how it faces as the wall stands: to the south.
    size = float2(38.0, 12.0)
    row = floor(up / size.y)
    run = along + size.x * (
        0.5 * mod(row, 2.0) + 0.3 * hash12(float2(row, 7.0)))
    cell = float2(floor(run / size.x), row)
    local = (float2(fract(run / size.x), fract(up / size.y)) - 0.5) * size
    block = cushion(local, size * 0.5, 0.8, 3.4)
    seed = hash12(cell + 20.0)
    color = mix(STONE_DARK, STONE, seed)
    color = mix(color, STONE_LIGHT, step(0.84, seed))
    color *= 0.9 + 0.2 * value_noise(float2(along, up) * 0.09)
    color = mix(JOINT, color, 0.15 + 0.85 * smoothstep(0.0, 0.5, block.x))
    # Each stone stands out of the wall, and none quite as the next.
    out = 2.4
    lean = block.yz * out + (float2(hash12(cell + 31.0),
                                    hash12(cell + 47.0)) - 0.5) * 0.3 * block.x
    # The coping, and moss that hangs from it here and there.
    top = smoothstep(full - 7.0, full - 6.0, up)
    color = mix(color, STONE_LIGHT, top)
    lean = mix(lean, float2(0.0, -clamp((up - full + 3.5) * 0.5, -1.0, 1.0)),
               top)
    hang = full - 6.0 - 9.0 * smoothstep(0.55, 0.8, value_noise(
        float2(along * 0.06, 2.0)))
    moss = smoothstep(hang, hang + 1.5, up) * (1.0 - top) * step(
        0.5, value_noise(float2(along * 0.021, 9.0)))
    color = mix(color, MOSS, moss * 0.85)
    # Darker to its foot.
    color *= 0.72 + 0.28 * smoothstep(0.0, 16.0, up)
    # It stands out to the south: what rises along it leans it east or
    # west, what rises up it leans it up or down.
    return color, normalize(float3(-lean.x, -1.0, -lean.y))


def capped(at: float2) -> tuple[float3, float3]:
    # The top of a wall: square blocks.
    size = 32.0
    cell = floor(at / size)
    local = (fract(at / size) - 0.5) * size
    block = cushion(local, float2(size * 0.5), 0.8, 4.0)
    seed = hash12(cell + 50.0)
    color = mix(STONE, STONE_LIGHT, seed) * (
        0.9 + 0.2 * value_noise(at * 0.07))
    color = mix(JOINT, color, 0.2 + 0.8 * smoothstep(0.0, 0.5, block.x))
    return color, bump(float3(0.0, 0.0, 1.0), block.yz, 2.0)


def torch(color: float3, along: float, up: float, seed: float,
          tint: float3, time: float) -> float3:
    # A torch on the face of a wall, its flame at (0, 0): the holder over
    # the stone, then the flame and the light round it.
    arm = sdf.sd_box(float2(along, up + 11.0), float2(1.7, 7.0))
    cup = sdf.sd_trapezoid(float2(along, up + 4.2), 3.0, 5.2, 2.4)
    color = mix(color, IRON, 1.0 - smoothstep(-0.4, 0.4, min(arm, cup)))
    sway = 1.3 * sin(time * 11.0 + seed) + 0.7 * sin(time * 17.3 + seed * 1.7)
    tall = 9.5 + 1.8 * sin(time * 13.0 + seed * 2.3)
    flame = sdf.sd_uneven_capsule(
        float2(along - sway * clamp(up / tall, 0.0, 1.0), up + 0.5), 4.2, 0.5,
        tall)
    fire = mix(FIRE_EDGE, FIRE, smoothstep(0.0, 1.6, -flame))
    fire = mix(fire, FIRE_CORE, smoothstep(1.6, 3.6, -flame))
    color += tint * 0.3 * light.glow(flame, 7.0)
    return mix(color, fire, 1.0 - smoothstep(-0.5, 0.4, flame))


def rock(spot: float2, hall: Hall, day: float3) -> float3:
    # The rock round the temple, cut off as high as its walls stand: dark,
    # but for the light of the land, `day`, that comes in where the way
    # out ends.
    grain = 0.75 + 0.5 * value_noise(spot * 0.035)
    mouth = float2(hall.way.x, hall.box.y - hall.way.z)
    return ROCK * grain + day * 0.5 * light.glow(
        sdf.sd_box(spot - mouth, float2(hall.way.y, 1.0)), 46.0)


def inside(spot: float2, time: float, unit: float, hall: Hall,
           parts: list[Part], day: float3) -> float3:
    # What the camera shows at `spot` in the temple. `day` is the light
    # the land has now: it is what waits at the end of the way out.
    seen = met(parts, hall, spot)
    at = seen.at
    low = at - hall.box.xy
    south = -low.y
    # The way out: its floor leads south from the door, between the rock.
    aside = hall.way.y - abs(at.x - hall.way.x)
    leaving = (seen.side < 0.5 and south > 0.0 and south < hall.way.z
               and aside > 0.0)
    if not leaving and (low.x < 0.0 or low.x > hall.box.z or low.y < 0.0
                        or low.y > hall.box.w):
        return rock(spot, hall, day)
    if seen.side > 1.5 and low.y < 0.5:
        # The rock stands before the outer face of the south wall.
        return rock(spot, hall, day)
    stone = float3(0.0)
    facing = float3(0.0, 0.0, 1.0)
    place = float3(at, seen.high)
    gloss = 0.35
    if seen.side < 0.5:
        stone, facing, place = paved(at, unit, hall)
        # The shade in the corners, and along the rock of the way out.
        stone *= light.occlusion(walled(parts, hall, at), 15.0, 0.5)
        if leaving:
            stone *= light.occlusion(aside, 12.0, 0.55)
    elif seen.side < 1.5:
        stone, facing = capped(low)
        gloss = 0.1
    else:
        stone, facing = coursed(low.x, seen.high, hall.state.x)
        gloss = 0.2
    glow = float3(0.0)
    if seen.side > 0.5 and seen.side < 1.5:
        # No lamp is as high as the top of a wall.
        glow = returned(parts, hall, time, at, facing)
    else:
        glow = lamplight(parts, hall, time, place, facing, gloss)
    lit = by_lamps(stone, glow, float3(0.0))
    if seen.side > 1.5:
        first = int(hall.count.x)
        for index in range(int(hall.count.y)):
            lamp = parts[first + index]
            if (abs(lamp.tint.w - TORCH) < 0.5
                    and abs(at.y - lamp.place.y - OUT) < 2.0
                    and abs(at.x - lamp.place.x) < 40.0):
                lit = torch(lit, at.x - lamp.place.x,
                            seen.high - lamp.place.z, lamp.place.x,
                            lamp.tint.rgb, time)
    if leaving:
        # The light of the land, where the way out ends.
        lit = mix(lit, day, 1.0 - smoothstep(0.0, 34.0, hall.way.z - south))
    return lit
