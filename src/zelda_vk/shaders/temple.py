from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
import pyspirv.stdlib.fragment.sdf as sdf  # type: ignore
from pyspirv.stdlib.fragment.noise import (  # type: ignore
    gradient_noise, simplex_noise, value_noise)
from pyspirv.stdlib.fragment.random import hash12  # type: ignore
from hall import (  # type: ignore
    TORCH, Hall, Part, by_lamps, indoors, lamplight, met, returned, walled)
from sun import SUN, lighted  # type: ignore

# The temple, as the ground paints it: a floor of slabs, walls of cut
# stone that stand over it, and the flames in their holders. Dark inside,
# where its lamps light it; in the daylight outside.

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

# How far before its wall the flame of a torch burns.
OUT = 12.0
# What is left of the daylight in the shade the temple throws beside it.
SHADE = float3(0.56, 0.6, 0.72)


def slabs(at: float2, size: float2, gap: float,
          worn: float) -> tuple[float3, float2, float]:
    # Slabs in rows, each row a part of a slab on from the last. How a
    # slab faces there, its edges worn round over `worn`; which slab it is;
    # and how much of the joint between two is there.
    row = floor(at.y / size.y)
    along = at.x + size.x * (
        0.5 * mod(row, 2.0) + 0.3 * hash12(float2(row, 7.0)))
    cell = float2(floor(along / size.x), row)
    local = (float2(fract(along / size.x), fract(at.y / size.y)) - 0.5) * size
    inner = abs(local) - (size * 0.5 - gap)
    far = max(inner.x, inner.y)
    out = float2(0.0, sign(local.y))
    if inner.x > inner.y:
        out = float2(sign(local.x), 0.0)
    return (light.bevel_normal(far, out, worn), cell,
            smoothstep(-0.5, 0.5, far))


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
    cut = 3.2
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
    turn = atan2(from_it.y, from_it.x) / 6.2832 * 12.0
    aside = (fract(turn) - 0.5) / 12.0 * 6.2832 * far
    between = smoothstep(wide * 0.72 + cut, wide * 0.72 + cut + 2.0, far) * (
        1.0 - smoothstep(wide - cut - 2.0, wide - cut, far))
    ray = (1.0 - smoothstep(cut * 0.3, cut * 0.8, abs(aside))) * between
    across = float2(-out.y, out.x)
    lean -= across * clamp(aside / cut, -1.0, 1.0) * ray
    return float3(lean * 0.9, max(deep, ray))


def paved(at: float2, hall: Hall) -> tuple[float3, float3]:
    # The floor: its colour and how it faces.
    facing, cell, joint = slabs(at, float2(58.0, 42.0), 1.5, 4.5)
    seed = hash12(cell)
    color = mix(PAVE_DARK, PAVE, seed)
    color = mix(color, PAVE_LIGHT, smoothstep(0.82, 1.0, seed))
    color *= 0.88 + 0.24 * value_noise(at * 0.045)
    # No slab lies quite even, and the stone is worn in shallow hollows.
    askew = (float2(hash12(cell + 4.1), hash12(cell + 9.7)) - 0.5) * 0.2
    here = gradient_noise(at * 0.07 + 3.0)
    worn = float2(gradient_noise(at * 0.07 + float2(0.3, 0.0) + 3.0) - here,
                  gradient_noise(at * 0.07 + float2(0.0, 0.3) + 3.0) - here)
    lean = facing.xy / facing.z + askew - worn * 0.8
    color = mix(color, JOINT, joint)
    lean *= 1.0 - joint
    cut = carved(at, hall)
    color = mix(color, color * 0.62, cut.z)
    return color, normalize(float3(lean + cut.xy, 1.0))


def coursed(along: float, up: float, full: float) -> tuple[float3, float3]:
    # The face of a wall: courses of cut stone under a coping. Its colour,
    # and how it faces as the wall stands: to the south.
    facing, cell, joint = slabs(float2(along, up), float2(38.0, 12.0), 0.9,
                                2.6)
    seed = hash12(cell + 20.0)
    color = mix(STONE_DARK, STONE, seed)
    color = mix(color, STONE_LIGHT, step(0.84, seed))
    color *= 0.9 + 0.2 * value_noise(float2(along, up) * 0.09)
    color = mix(color, JOINT, joint * 0.85)
    lean = facing.xy / facing.z * (1.0 - joint)
    # The coping, and moss that hangs from it here and there.
    top = smoothstep(full - 7.0, full - 6.0, up)
    color = mix(color, STONE_LIGHT, top)
    lean = mix(lean, float2(0.0, clamp((up - full + 3.5) * 0.5, -1.0, 1.0)),
               top)
    hang = full - 6.0 - 9.0 * smoothstep(0.55, 0.8, value_noise(
        float2(along * 0.06, 2.0)))
    moss = smoothstep(hang, hang + 1.5, up) * (1.0 - top) * step(
        0.5, value_noise(float2(along * 0.021, 9.0)))
    color = mix(color, MOSS, moss * 0.85)
    # Darker to its foot.
    color *= 0.72 + 0.28 * smoothstep(0.0, 16.0, up)
    return color, normalize(float3(lean.x, -1.0, lean.y))


def capped(at: float2) -> tuple[float3, float3]:
    # The top of a wall: square blocks.
    size = 32.0
    cell = floor(at / size)
    local = (fract(at / size) - 0.5) * size
    inner = abs(local) - (size * 0.5 - 0.9)
    far = max(inner.x, inner.y)
    out = float2(0.0, sign(local.y))
    if inner.x > inner.y:
        out = float2(sign(local.x), 0.0)
    facing = light.bevel_normal(far, out, 3.4)
    joint = smoothstep(-0.5, 0.5, far)
    seed = hash12(cell + 50.0)
    color = mix(STONE, STONE_LIGHT, seed) * (
        0.9 + 0.2 * value_noise(at * 0.07))
    color = mix(color, JOINT, joint * 0.8)
    return color, normalize(float3(facing.xy / facing.z * (1.0 - joint), 1.0))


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


def shaded(color: float3, spot: float2, hall: Hall) -> float3:
    # The ground beside the temple, in the shade its walls throw away from
    # the sun: as long as they are tall.
    half = hall.box.zw * 0.5
    from_it = spot - hall.box.xy - half
    # Where the top of a wall's shade falls, from its foot.
    thrown = -SUN.xy / SUN.z * hall.state.x
    # All the places the walls are over, on the way from the ground to
    # their tops: as far as the nearest edge of those.
    low = from_it - min(thrown, float2(0.0))
    high = from_it - max(thrown, float2(0.0))
    far = max(max(-half.x - low.x, high.x - half.x),
              max(-half.y - low.y, high.y - half.y))
    across = normalize(float2(-thrown.y, thrown.x))
    far = max(far, abs(dot(from_it, across)) - dot(abs(across), half))
    return mix(color, color * SHADE,
               hall.state.y * (1.0 - smoothstep(-2.5, 3.5, far)))


def built(color: float3, spot: float2, time: float, hall: Hall,
          parts: list[Part]) -> float3:
    # The ground's colour at `spot` with the temple on it.
    low = spot - hall.box.xy
    there = hall.state.y
    if there <= 0.0:
        return color
    if (low.x < 0.0 or low.x > hall.box.z or low.y < 0.0
            or low.y > hall.box.w + hall.state.x):
        return shaded(color, spot, hall)
    seen = met(parts, hall, spot)
    if seen.side < 0.5 and low.y > hall.box.w:
        return color
    at = seen.at
    full = hall.state.z
    stone = float3(0.0)
    facing = float3(0.0, 0.0, 1.0)
    # How it leans as the ground does, for the daylight.
    rise = float2(0.0)
    gloss = 0.3
    shown = 1.0
    if seen.side < 0.5:
        stone, facing = paved(at, hall)
        rise = -facing.xy / facing.z
        # The shade in the corners, and the sand that still lies on it
        # while it comes up.
        stone *= light.occlusion(walled(parts, hall, at), 15.0, 0.5)
        sand = 0.5 + 0.34 * simplex_noise(at * 0.011) + 0.16 * simplex_noise(
            at * 0.047 + 7.0)
        shown = smoothstep(0.0, 0.2, there * 1.5 - 0.55 * sand)
    elif seen.side < 1.5:
        stone, facing = capped(at - hall.box.xy)
        rise = -facing.xy / facing.z
        gloss = 0.1
        # Out of the sand, at first.
        shown = smoothstep(0.0, 0.1, there - 0.06 * value_noise(at * 0.2))
    else:
        # A wall comes out of the ground: its courses come up with it.
        up = seen.high + full - hall.state.x
        stone, facing = coursed(at.x - hall.box.x, up, full)
        rise = float2(-facing.x, 0.6 - 0.5 * facing.z)
        gloss = 0.15
    dark = indoors(hall, at)
    glow = float3(0.0)
    if seen.side > 0.5 and seen.side < 1.5:
        # No lamp is as high as the top of a wall.
        glow = returned(parts, hall, time, at, facing)
    else:
        glow = lamplight(parts, hall, time, float3(at, seen.high), facing,
                         gloss)
    lit = mix(lighted(stone, rise), by_lamps(stone, glow), dark)
    if seen.side > 1.5:
        up = seen.high + full - hall.state.x
        first = int(hall.count.x)
        for index in range(int(hall.count.y)):
            lamp = parts[first + index]
            if (lamp.tint.w >= TORCH and abs(at.y - lamp.place.y - OUT) < 2.0
                    and abs(at.x - lamp.place.x) < 40.0):
                lit = torch(lit, at.x - lamp.place.x, up - lamp.place.z,
                            lamp.place.x, lamp.tint.rgb, time)
    return mix(color, lit, shown)
