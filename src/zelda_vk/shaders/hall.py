from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
import pyspirv.stdlib.fragment.sdf as sdf  # type: ignore

# A hall: walls that stand on the ground, dark between them, and lamps
# that shine there. A map of its own, under the ground: rock is all round
# it, and a way out leads south through its south wall. For the ground,
# which paints it, and for what stands in it, which its lamps light.
#
# A place is told as the map tells it, with how high above the ground as a
# third number: x to the east, y to the north, z up. The camera looks down
# from the south: what is higher shows as much further up the screen.

# How far a lamp shines from its middle, for the shade round things throw.
WIDE = 9.0
# How sharp the shade of a wall is: less is softer.
SHARP = 14.0
# In how many steps the way to a lamp is walked at most.
STEPS = 14
# How many lamps there are at most.
LAMPS = 16
# What is left of the light where no lamp shines.
DIM = float3(0.115, 0.14, 0.215)
# Of a lamp's light, what comes back from all around it.
BACK = 0.14
# How deep the flicker of a flame goes, and how far it sways besides.
FLICKER = 0.12
SWAY = 0.07
# Of the lamps' light, what comes back from the rooms to the top of a wall.
OVER = 0.34
# Towards the eye, 1 long: it looks from the south and from above, as
# much of the one as of the other.
EYE = float3(0.0, -0.7071, 0.7071)
# The kinds of lamp: one that shines evenly, a flame, a flame in a holder
# on a wall, which the ground paints there, and the fire of a spell, in
# which what stands there burns.
EVEN = 0.0
FLAME = 1.0
TORCH = 2.0
BLAZE = 3.0


class Hall:
    box: float4     # left, bottom, width, height of its outer walls
    state: float4   # how tall its walls stand; 1 while the camera is in it
    count: float4   # how many of the parts are walls, lamps, round things
    mark: float4    # where its floor is carved in rings, and how wide
    way: float4     # the way out: its middle, half its width, how far south


class Part:
    # A wall: its middle and half its size; how much of the walls' height.
    # A lamp: where, how high, how far it shines; its colour and its kind.
    # A round thing: where, and how wide from its middle.
    place: float4
    tint: float4


class Met:
    at: float2      # where on the ground
    high: float     # how high above it
    side: float     # 0 the floor, 1 the top of a wall, 2 its southern face


def met(parts: list[Part], hall: Hall, spot: float2) -> Met:
    # What the eye's line through `spot` meets first: the top of a wall,
    # the face it shows to the south, or the floor.
    best = 0.0
    side = 0.0
    for index in range(int(hall.count.x)):
        wall = parts[index]
        if abs(spot.x - wall.place.x) < wall.place.z:
            tall = hall.state.x * wall.tint.x
            south = wall.place.y - wall.place.w
            if spot.y >= south and spot.y - tall <= wall.place.y + wall.place.w:
                high = min(tall, spot.y - south)
                if high > best:
                    best = high
                    side = 1.0 if spot.y - south >= tall else 2.0
    return Met(float2(spot.x, spot.y - best), best, side)


def walled(parts: list[Part], hall: Hall, at: float2) -> float:
    # How far the nearest wall is that stands in a lamp's light; under 0
    # in one.
    far = 1.0e4
    for index in range(int(hall.count.x)):
        wall = parts[index]
        if wall.tint.x > 0.5:
            far = min(far, sdf.sd_box(at - wall.place.xy, wall.place.zw))
    return far


def past_walls(parts: list[Part], hall: Hall, at: float2,
               lamp: float2) -> float:
    # How much of a lamp is seen from a place, past the walls: the way to
    # it is walked, as far each step as the nearest wall is.
    to = lamp - at
    far = length(to)
    way = to / max(far, 1.0e-4)
    seen = 1.0
    walked = 2.0
    for step in range(STEPS):
        if walked < far:
            near = walled(parts, hall, at + way * walked)
            if near < 0.05:
                return 0.0
            seen = light.soft_shadow_step(seen, near, walked, SHARP)
            walked += max(near, 1.0)
    return clamp(seen, 0.0, 1.0)


def past_rounds(parts: list[Part], hall: Hall, at: float2, lamp: float2,
                own: float2) -> float:
    # The same past the round things: pillars, and whoever walks there.
    # Not past the one that stands at `own`: nothing is in its own shade.
    # Nor past the one the lamp is in: that holds it.
    seen = 1.0
    first = int(hall.count.x + hall.count.y)
    to = lamp - at
    far = length(to)
    way = to / max(far, 1.0e-4)
    for index in range(first, first + int(hall.count.z)):
        thing = parts[index].place
        if (distance(thing.xy, own) > thing.z
                and distance(thing.xy, lamp) > thing.z):
            from_it = at - thing.xy
            along = -dot(from_it, way)
            across = abs(from_it.x * way.y - from_it.y * way.x)
            if along > -thing.z and across < thing.z + WIDE:
                # Under it, as at its edge: its shade starts at its foot.
                near = length(from_it)
                place = at
                if near < thing.z + 0.05:
                    place = thing.xy + from_it / max(near, 1.0e-4) * (
                        thing.z + 0.05)
                seen *= light.circle_shadow(
                    place, lamp, WIDE, thing.xy, thing.z)
    return seen


def strength(lamp: Part, index: int, time: float, far: float) -> float:
    # How much of a lamp's light is left `far` from it: none where it
    # reaches no more. A flame flickers.
    power = light.falloff_range(far, lamp.place.w)
    if lamp.tint.w >= FLAME:
        seed = float(index)
        power *= light.flicker(time, seed, FLICKER) * (
            1.0 + SWAY * sin(time * 9.1 + seed * 5.0) * sin(
                time * 3.7 + seed))
    return power


def shone(lamp: Part, index: int, time: float, at: float3,
          facing: float3, gloss: float) -> float3:
    # The light of one lamp on a surface at `at` that faces `facing`, with
    # nothing in its way.
    to = lamp.place.xyz - at
    far = length(to)
    if far >= lamp.place.w:
        return float3(0.0)
    way = to / max(far, 1.0e-4)
    lit = light.lambert(facing, way)
    # What of it comes back to the eye as from a mirror.
    gleam = pow(max(dot(facing, normalize(way + EYE)), 0.0), 22.0)
    return lamp.tint.rgb * strength(lamp, index, time, far) * (
        lit + BACK + gloss * lit * gleam)


def lamplight(parts: list[Part], hall: Hall, time: float, at: float3,
              facing: float3, gloss: float) -> float3:
    # All the lamps' light on a surface of the hall, each as far as the
    # walls and the round things let it through.
    total = float3(0.0)
    first = int(hall.count.x)
    for index in range(int(hall.count.y)):
        lamp = parts[first + index]
        glow = shone(lamp, index, time, at, facing, gloss)
        if glow.r + glow.g + glow.b > 0.006:
            seen = past_walls(parts, hall, at.xy, lamp.place.xy)
            if seen > 0.0:
                seen *= past_rounds(
                    parts, hall, at.xy, lamp.place.xy, float2(-1.0e5))
            total += glow * seen
    return total


def returned(parts: list[Part], hall: Hall, time: float, at: float2,
             facing: float3) -> float3:
    # The lamps' light on the top of a wall: none shines on it, all of
    # them a little from below, past nothing.
    total = float3(0.0)
    first = int(hall.count.x)
    for index in range(int(hall.count.y)):
        total += shone(parts[first + index], index, time, float3(at, 0.0),
                       facing, 0.0)
    return total * OVER


def by_lamps(color: float3, glow: float3, gleam: float3) -> float3:
    # A colour in the dark of the hall, with the lamps' light on it, and
    # what of their light comes back from it as it is.
    return light.tonemap_aces(color * (DIM + glow) + gleam)
