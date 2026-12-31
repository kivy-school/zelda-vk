from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
from pyspirv.stdlib.fragment.color import desaturate  # type: ignore
from pyspirv.stdlib.fragment.surface import bump  # type: ignore
from hall import (  # type: ignore
    BACK, Hall, Part, by_lamps, met, past_rounds, past_walls, strength)
from sun import lighted  # type: ignore

# Everything that stands on the map, drawn in one go: each is a rectangle of
# the world that shows a rectangle of the sheet Skia drew the pictures on.
# The first of the list is not one of them: it is what the camera shows and
# how large the sheet is.
#
# What has a body has a second picture on the sheet, of how it leans: red
# is how much it rises to the right, green how much up the picture, HALF
# of either is flat. The light falls on its colours by that. Blue is what
# gives light itself: no dark takes its colours.
#
# In the daylight the sun lights it. In the temple the lamps do, each from
# where it is, as far as the walls and the round things let it through to
# where this one stands: the side of a body that is turned to a lamp is in
# its light, the other in the dark. And a wall that stands before it hides
# it.
HALF = 0.50196
# How much it rises where the picture says all it can.
STEEP = 3.6
# A picture is seen from the south and from above, as much of the one as
# of the other.
ASKEW = 0.7071
# How much of a lamp's colour is taken from its light on what stands
# there: it keeps more of its own.
PLAIN = 0.45
# How much light a colour takes at most.
MOST = 1.05
# How far a body is turned to a lamp where all of its light is on it.
TURN = 0.55
# Of a lamp's light, what comes back from the edge of a body that is
# turned to it, in the lamp's own colour.
RIM = 0.6

QUAD = [float2(0.0, 0.0), float2(1.0, 0.0), float2(1.0, 1.0),
        float2(0.0, 0.0), float2(1.0, 1.0), float2(0.0, 1.0)]


class Stand:
    place: float4   # left, bottom, width, height, in units of the world
    cell: float4    # left, top, width, height of its picture, 0 to 1
    relief: float4  # the same of its lean picture; no width: it has none
    foot: float4    # where it stands on the ground: x and y


class Seen:
    position: float4
    at: float2
    lean: float2    # where in the picture of how it leans
    leans: float    # 1 where there is one
    world: float2   # where on the map
    foot: float3    # where it stands, and how much in the dark of the hall
    seen_a: float4  # how much of each lamp is seen from there
    seen_b: float4
    seen_c: float4
    seen_d: float4


def vertex(vertex_index: int, instance_index: int, resolution: float2,
           stands: list[Stand], hall: Hall, parts: list[Part]) -> Seen:
    view = stands[0].place
    sheet = stands[0].cell.xy
    stand = stands[instance_index + 1]
    corner = QUAD[vertex_index]
    # Pixels to a unit. The sheet has as many: put on whole pixels, a pixel
    # of the sheet is a pixel of the screen, and the picture is as sharp as
    # Skia drew it.
    scale = resolution / view.zw
    spot = (floor((stand.place.xy - view.xy) * scale + 0.5)
            + corner * stand.place.zw * scale)
    across = float2(corner.x, 1.0 - corner.y)
    texel = floor(stand.cell.xy * sheet + 0.5) + across * stand.cell.zw * sheet
    lean = (floor(stand.relief.xy * sheet + 0.5)
            + across * stand.relief.zw * sheet)
    # The lamps of the temple, for one that stands in it.
    foot = stand.foot.xy
    dark = hall.state.y
    seen = [1.0] * 16
    if dark > 0.0:
        first = int(hall.count.x)
        for index in range(int(hall.count.y)):
            lamp = parts[first + index].place.xy
            seen[index] = past_walls(parts, hall, foot, lamp) * past_rounds(
                parts, hall, foot, lamp, foot)
    return Seen(float4(spot / resolution * 2.0 - 1.0, 0.0, 1.0),
                at=float2(texel.x / sheet.x, 1.0 - texel.y / sheet.y),
                lean=float2(lean.x / sheet.x, 1.0 - lean.y / sheet.y),
                leans=step(1.0e-6, stand.relief.z),
                world=view.xy + spot / scale,
                foot=float3(foot, dark),
                seen_a=float4(seen[0], seen[1], seen[2], seen[3]),
                seen_b=float4(seen[4], seen[5], seen[6], seen[7]),
                seen_c=float4(seen[8], seen[9], seen[10], seen[11]),
                seen_d=float4(seen[12], seen[13], seen[14], seen[15]))


def fragment(at: float2, lean: float2, leans: float, world: float2,
             foot: float3, seen_a: float4, seen_b: float4, seen_c: float4,
             seen_d: float4, time: float, pictures: Texture, hall: Hall,
             parts: list[Part]) -> float4:
    color = pictures(at)
    if color.a <= 0.004:
        return color
    high = max(world.y - foot.y, 0.0)
    if hall.state.y > 0.0 and met(parts, hall, world).high > high + 0.5:
        # A wall stands before it.
        return float4(0.0)
    way = pictures(lean)
    own = color.rgb / color.a
    rise = float2(0.0)
    lit = own
    if leans > 0.5:
        rise = (way.rg - HALF * way.a) * STEEP
        lit = lighted(own, rise)
    if foot.z > 0.0:
        toward = bump(float3(0.0, 0.0, 1.0), rise, 1.0)
        facing = float3(toward.x, ASKEW * (toward.y - toward.z),
                        ASKEW * (toward.y + toward.z))
        place = float3(world.x, foot.y, high)
        # Where a body turns away from the eye, at its edge.
        edge = light.fresnel(toward, 0.0, 1.0)
        seen = [seen_a.x, seen_a.y, seen_a.z, seen_a.w,
                seen_b.x, seen_b.y, seen_b.z, seen_b.w,
                seen_c.x, seen_c.y, seen_c.z, seen_c.w,
                seen_d.x, seen_d.y, seen_d.z, seen_d.w]
        glow = float3(0.0)
        gleam = float3(0.0)
        first = int(hall.count.x)
        for index in range(int(hall.count.y)):
            lamp = parts[first + index]
            to = lamp.place.xyz - place
            far = length(to)
            if far < lamp.place.w and seen[index] > 0.0:
                bright = lamp.tint.rgb * (
                    strength(lamp, index, time, far) * seen[index])
                # In its light from where the body turns to the lamp, and
                # all of it soon after.
                lit = smoothstep(0.0, TURN, dot(facing, to / max(far, 1.0e-4)))
                glow += bright * (lit + BACK)
                gleam += bright * (lit * edge)
        glow = desaturate(glow, PLAIN)
        # No more of it than MOST: a colour in much light stays its own,
        # and does not go white.
        glow = MOST * light.tonemap_exposure(glow, 1.0 / MOST)
        # What gives light itself keeps its colours.
        shines = way.b * step(0.5, leans)
        lit_by = by_lamps(own, glow, gleam * RIM * step(0.5, leans))
        lit = mix(lit, mix(lit_by, own, shines), foot.z)
    return float4(lit * color.a, color.a)
