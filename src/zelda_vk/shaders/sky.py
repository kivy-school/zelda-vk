from pyspirv import *  # type: ignore
from pyspirv.stdlib.fragment.color import (  # type: ignore
    desaturate, luminance)
from pyspirv.stdlib.fragment.light import (  # type: ignore
    lambert, tonemap_exposure)
from pyspirv.stdlib.fragment.surface import bump  # type: ignore

# The light of the land, as the hour has it: the sun by day and the moon
# by night, each from the left of the map to its right through the north
# of the sky. For what leans: the ground by its heights, and what stands
# on it by its body. And for the shadows that what stands there throws.
# What burns or glows on the land gives its light besides: a spell.


class Sky:
    light: float4   # towards the sun or the moon, 1 long; how much it shapes what it falls on
    tone: float4    # what its light makes of white; how much of the night there is
    shade: float4   # how far a shadow reaches for a unit of height: x, y; how dark it is; how much softer for a unit of height


# What is left of white in the shade: some of its red and green go.
COOL = float3(0.8, 0.87, 0.98)
# The light counts as no lower than this, for how much more of it a
# surface gets that is turned to it than a flat one.
LOW = 0.45
# How much of its colour a thing loses in the night.
GREY = 0.4
# What a shadow makes of the ground.
SHADE = float3(0.07, 0.09, 0.2)
# How much light there is at most where a lamp shines on the land as
# well as the sky, where the day's own is 1.
FULL = 1.3


def lighted(color: float3, rise: float2, sky: Sky) -> float3:
    # The colour of a surface that rises by `rise`, to the right and up
    # the screen. A flat one keeps its own; what leans away from the light
    # is deeper and a little cooler, what leans towards it paler.
    reach = lambert(
        bump(float3(0.0, 0.0, 1.0), rise, 1.0), sky.light.xyz) / max(
            sky.light.z, LOW)
    dim = clamp(1.0 - reach, 0.0, 1.0) * sky.light.w
    glow = clamp(reach - 1.0, 0.0, 0.3) * sky.light.w
    return pow(color, float3(1.0 + 0.9 * dim - 1.4 * glow)) * mix(
        float3(1.0), COOL, dim)


def lamped(glow: float3, sky: Sky) -> float3:
    # What the light of lamps adds to the sky's on the land, in their own
    # colour: as much of it as there is room for over what the hour
    # gives. That is little by day, and most of it by night.
    room = FULL - luminance(sky.tone.rgb)
    most = max(glow.r, max(glow.g, glow.b))
    return glow * (room * tonemap_exposure(most, 1.0 / room) / max(
        most, 1.0e-4))


def toned(color: float3, sky: Sky) -> float3:
    # A colour as the hour shows it: all of it by day, less of it and
    # bluer by night.
    return desaturate(color, GREY * sky.tone.w) * sky.tone.rgb
