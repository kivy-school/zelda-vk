from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
import pyspirv.stdlib.fragment.sdf as sdf  # type: ignore
from pyspirv.stdlib.fragment.color import desaturate  # type: ignore
from pyspirv.stdlib.fragment.surface import bump  # type: ignore
from pyspirv.stdlib.vertex.quad import quad_uv  # type: ignore
from fire import fiery, pulled, rand, torn, tuft  # type: ignore
from hall import (  # type: ignore
    BACK, BLAZE, Hall, Part, by_lamps, met, past_rounds, past_walls,
    strength)
from sky import SHADE, Sky, lamped, lighted, toned  # type: ignore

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
# On the land the sun lights it, or the moon, from where the hour has
# it; and before all of them the shadow of each is drawn: its picture,
# laid on the ground away from that light. In the temple the lamps light
# it, each from where it is, as far as the walls and the round things
# let it through to where this one stands: the side of a body that is
# turned to a lamp is in its light, the other in the dark. And a wall
# that stands before it hides it. On the land the lamps are what the
# spells light, and their light comes on top of the sky's.
#
# What stands in the fire of a spell burns with it: small fires like
# those on the ground, on its own picture. And what has that fire behind
# it is lit from there: round its edges.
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
# How near the foot of a lamp something stands that is in its light from
# all sides: all of it at half of this.
AMID = 14.0
# On the land, where the sky lights a body already, a lamp's light comes
# back from less of its edge than in the dark of the hall, and less of
# it; and more of the lamp's colour is in its light.
THIN = 1.5
LESS = 0.85
TINGED = 0.2

# How wide the edge of a shadow is at the foot of what throws it, in
# units.
EDGE = 0.7
# Where round a point of a shadow its picture is asked, for a soft edge.
ROUND = [float2(1.0, 1.0), float2(-1.0, 1.0), float2(1.0, -1.0),
         float2(-1.0, -1.0)]

# How near the foot of a spell's fire something stands that burns with
# all of it, and how far where it burns no more.
IN_FIRE = 34.0
OUT_OF_FIRE = 46.0
# The room round its picture it is drawn with while it burns, to either
# side and over it, in units: its fires reach out of it.
ROOM = float2(20.0, 56.0)
# How far its fires are apart, to the side and up it, and how high up it
# they stand, in units. Of the places for one, how many are left out at
# its foot; further up it are more, and they are smaller. How large the
# largest and the smallest of them are, of one on the ground, and how
# far the climbing air pulls them aside at most.
APART = float2(24.0, 20.0)
CLIMBS = 84.0
SPARSE = 0.15
LARGE = 1.05
SMALL = 0.6
ASIDE = 18.0
# The fire's dark side, of its own colour; and how much of that what
# burns glows itself.
EMBER = float3(0.95, 0.5, 0.4)
GLOWS = 0.55
# How much further north than its foot a spell's fire burns that is
# behind it. How far from a flame of it, as the eye sees it, its light
# still comes round what hides it: along the row, and as much less over
# and under it. Where round a point its picture is asked, for how near
# an edge it is: on rings this far from it, each with its share of the
# light. How much of the fire's light comes round an edge, and how much
# of that is left in the full light of the day.
BEHIND = 6.0
ROUND_IT = 92.0
FLAT = 1.7
RING = [float2(1.0, 0.0), float2(0.5, 0.866), float2(-0.5, 0.866),
        float2(-1.0, 0.0), float2(-0.5, -0.866), float2(0.5, -0.866)]
RINGS = float3(2.5, 5.5, 9.0)
SHARE = float3(0.7, 0.6, 0.5) / 6.0
BACKLIT = 1.5
BY_DAY = 0.75

class Stand:
    place: float4   # left, bottom, width, height, in units of the world
    cell: float4    # left, top, width, height of its picture, 0 to 1
    relief: float4  # the same of its lean picture; no width: it has none
    foot: float4    # where it stands: x, and y for what is before it; where the ground under its picture is; how much of it is out of sight


class Seen:
    position: float4
    at: float2
    lean: float2    # where in the picture of how it leans
    leans: float    # 1 where there is one
    world: float2   # where on the map
    foot: float4    # where it stands; how much in the dark of the hall; how much of it is out of sight
    cast: float2    # 1 for its shadow; how high over the ground what throws that point of it is
    fire: float4    # the colour of the spell's fire it stands in; how much of it has it
    edge: float4    # its picture on the sheet, 0 to 1: left, bottom, right, top
    unit: float2    # how much of the sheet a unit of the world is
    seen_a: float4  # how much of each lamp is seen from there
    seen_b: float4
    seen_c: float4
    seen_d: float4


def vertex(vertex_index: int, instance_index: int, resolution: float2,
           stands: list[Stand], hall: Hall, parts: list[Part],
           sky: Sky) -> Seen:
    view = stands[0].place
    sheet = stands[0].cell.xy
    # Before the stands, the shadow of each: as many more of them.
    shadows = int(stands[0].foot.x)
    cast = instance_index < shadows
    index = instance_index
    if not cast:
        index -= shadows
    stand = stands[index + 1]
    corner = quad_uv(vertex_index)
    foot = stand.foot.xy
    first = int(hall.count.x)
    # The fire of a spell it stands in: the one it is nearest the foot of.
    fire = float4(0.0)
    if not cast:
        for index in range(int(hall.count.y)):
            source = parts[first + index]
            if source.tint.w >= BLAZE:
                power = max(source.tint.r, max(source.tint.g, source.tint.b))
                away = abs(source.place.xy - foot)
                amount = min(power, 1.0) * (1.0 - smoothstep(
                    IN_FIRE, OUT_OF_FIRE, max(away.x, away.y)))
                if amount > fire.w:
                    fire = float4(source.tint.rgb / max(power, 1.0e-4), amount)
    # What burns is drawn with room round its picture, for its fire.
    wide = corner
    if fire.w > 0.0:
        wide = corner + float2(
            (corner.x * 2.0 - 1.0) * ROOM.x,
            corner.y * ROOM.y) / stand.place.zw
    # Pixels to a unit. The sheet has as many: put on whole pixels, a pixel
    # of the sheet is a pixel of the screen, and the picture is as sharp as
    # Skia drew it.
    scale = resolution / view.zw
    spot = (floor((stand.place.xy - view.xy) * scale + 0.5)
            + wide * stand.place.zw * scale)
    over = 0.0
    if cast:
        # The picture laid on the ground, from where it stands: what is
        # higher falls further from the light.
        over = stand.place.y + corner.y * stand.place.w - stand.foot.z
        spot = (floor((float2(stand.place.x, stand.foot.z) - view.xy) * scale
                      + 0.5)
                + (float2(corner.x * stand.place.z, 0.0)
                   + sky.shade.xy * over) * scale)
    across = float2(wide.x, 1.0 - wide.y)
    texel = floor(stand.cell.xy * sheet + 0.5) + across * stand.cell.zw * sheet
    lean = (floor(stand.relief.xy * sheet + 0.5)
            + across * stand.relief.zw * sheet)
    # The lamps of the temple, for one that stands in it.
    dark = hall.state.y
    seen = [1.0] * 16
    if dark > 0.0 and not cast:
        for index in range(int(hall.count.y)):
            lamp = parts[first + index].place.xy
            seen[index] = past_walls(parts, hall, foot, lamp) * past_rounds(
                parts, hall, foot, lamp, foot)
    return Seen(float4(spot / resolution * 2.0 - 1.0, 0.0, 1.0),
                at=float2(texel.x / sheet.x, 1.0 - texel.y / sheet.y),
                lean=float2(lean.x / sheet.x, 1.0 - lean.y / sheet.y),
                leans=step(1.0e-6, stand.relief.z),
                world=view.xy + spot / scale,
                foot=float4(foot, dark, stand.foot.w),
                cast=float2(1.0 if cast else 0.0, over),
                fire=fire,
                edge=float4(stand.cell.x, 1.0 - stand.cell.y - stand.cell.w,
                            stand.cell.x + stand.cell.z, 1.0 - stand.cell.y),
                unit=scale / sheet,
                seen_a=float4(seen[0], seen[1], seen[2], seen[3]),
                seen_b=float4(seen[4], seen[5], seen[6], seen[7]),
                seen_c=float4(seen[8], seen[9], seen[10], seen[11]),
                seen_d=float4(seen[12], seen[13], seen[14], seen[15]))


def shadow(pictures: Texture, at: float2, over: float, edge: float4,
           unit: float2, sky: Sky) -> float:
    # How much of a shadow there is at a point of it: all where its
    # picture is, with an edge that is softer the higher over the ground
    # what throws it there is.
    if over < 0.0:
        # Under the ground it stands on is none of it.
        return 0.0
    wide = (EDGE + sky.shade.w * over) * unit
    cover = pictures(at).a * 0.36
    for tap in range(4):
        cover += pictures(clamp(
            at + wide * ROUND[tap], edge.xy, edge.zw)).a * 0.16
    return cover * sky.shade.z


def within(at: float2, edge: float4) -> float:
    # 1 in its picture on the sheet, 0 past its edges.
    return step(sdf.sd_box(
        at - (edge.xy + edge.zw) * 0.5, (edge.zw - edge.xy) * 0.5), 0.0)


def bare(pictures: Texture, at: float2, edge: float4) -> float:
    # How little of its picture is at a place of the sheet.
    return 1.0 - pictures(at).a * within(at, edge)


def edged(pictures: Texture, at: float2, edge: float4,
          unit: float2) -> float:
    # How near an edge of its picture a point of it is: most at one,
    # less further in, and nothing from the widest ring in.
    out = 0.0
    for tap in range(6):
        way = RING[tap] * unit
        out += (SHARE.x * bare(pictures, at + way * RINGS.x, edge)
                + SHARE.y * bare(pictures, at + way * RINGS.y, edge)
                + SHARE.z * bare(pictures, at + way * RINGS.z, edge))
    return min(out, 1.0)


def ablaze(drawn: float4, pictures: Texture, at: float2, edge: float4,
           unit: float2, local: float2, time: float, fire: float4) -> float4:
    # What stands in the fire of a spell, burning with it: small fires
    # like those on the ground, each with its foot on its picture, most
    # of them near its own foot and fewer and smaller up it; and it
    # glows itself in the heat. `local` is the place from its foot.
    tint = fire.rgb
    shade = tint * EMBER
    lick = torn(local.x, local.y, time, 0.0)
    sway = pulled(local.x, local.y, time, 0.0) * ASIDE
    column = floor(local.x / APART.x)
    row = floor(local.y / APART.y)
    hot = -10.0
    for down in range(4):
        for side in range(3):
            across = column + float(side) - 1.0
            up = row - float(down)
            own = rand(across * 7.3 + up * 3.7 + 0.5)
            root = float2(
                (across + 0.5 + (own - 0.5) * 0.7) * APART.x,
                (up + rand(own * 5.1) * 0.8) * APART.y)
            climbed = root.y / CLIMBS
            # Its foot is on the picture, or there is none.
            spot = at + (root - local) * unit
            size = (fire.w * pictures(spot).a * within(spot, edge)
                    * step(0.0, root.y) * step(climbed, 1.0)
                    * step(SPARSE + 0.75 * climbed, rand(own * 9.7))
                    * mix(SMALL, LARGE, rand(own * 3.3))
                    * (1.0 - 0.35 * climbed)
                    * (0.86 + 0.14 * sin(time * 11.0 + own * 40.0)))
            if size > 0.2:
                hot = max(hot, tuft(local - root, size, lick, sway))
    cover = smoothstep(0.0, 0.16, hot)
    seen = cover * 0.94
    glowing = fire.w * (1.0 - smoothstep(0.0, 1.3, local.y / CLIMBS)) * GLOWS
    return float4(
        (drawn.rgb + shade * (drawn.a * glowing)) * (1.0 - seen)
        + fiery(hot, tint, shade) * cover,
        drawn.a * (1.0 - seen) + seen)


def fragment(at: float2, lean: float2, leans: float, world: float2,
             foot: float4, cast: float2, fire: float4, edge: float4,
             unit: float2, seen_a: float4, seen_b: float4, seen_c: float4,
             seen_d: float4, time: float, pictures: Texture, hall: Hall,
             parts: list[Part], sky: Sky) -> float4:
    left = 1.0 - foot.w
    if cast.x > 0.5:
        cover = shadow(pictures, at, cast.y, edge, unit, sky) * left
        return float4(SHADE * cover, cover)
    color = pictures(at)
    if fire.w <= 0.0 and color.a <= 0.004:
        return color
    if fire.w > 0.0:
        # Round its picture is room for its fire, and nothing of the
        # sheet.
        color *= within(at, edge)
    high = max(world.y - foot.y, 0.0)
    if hall.state.y > 0.0 and met(parts, hall, world).high > high + 0.5:
        # A wall stands before it.
        return float4(0.0)
    way = pictures(lean)
    own = color.rgb / max(color.a, 1.0e-4)
    rise = float2(0.0)
    lit = own
    # What gives light itself keeps its colours.
    shines = way.b * step(0.5, leans)
    if leans > 0.5:
        rise = (way.rg - HALF * way.a) * STEEP
        lit = lighted(own, rise, sky)
    # By night it keeps them where all else loses some.
    lit = mix(toned(lit, sky), own, shines * sky.tone.w)
    lamps = int(hall.count.y)
    if foot.z > 0.0 or lamps > 0:
        toward = bump(float3(0.0, 0.0, 1.0), rise, 1.0)
        facing = float3(toward.x, ASKEW * (toward.y - toward.z),
                        ASKEW * (toward.y + toward.z))
        place = float3(world.x, foot.y, high)
        # Where a body turns away from the eye, at its edge.
        rim = light.fresnel(toward, 0.0, mix(THIN, 1.0, foot.z))
        seen = [seen_a.x, seen_a.y, seen_a.z, seen_a.w,
                seen_b.x, seen_b.y, seen_b.z, seen_b.w,
                seen_c.x, seen_c.y, seen_c.z, seen_c.w,
                seen_d.x, seen_d.y, seen_d.z, seen_d.w]
        glow = float3(0.0)
        gleam = float3(0.0)
        # The light of a spell's fire that burns behind it, where it
        # hides the fire.
        behind = float3(0.0)
        first = int(hall.count.x)
        for index in range(lamps):
            lamp = parts[first + index]
            to = lamp.place.xyz - place
            far = length(to)
            if lamp.tint.w >= BLAZE and lamp.place.y > foot.y + BEHIND:
                off = lamp.place.xy + float2(0.0, lamp.place.z) - world
                behind += lamp.tint.rgb * (
                    strength(lamp, index, time, 0.0) * seen[index]
                    * light.falloff_range(
                        length(off * float2(1.0, FLAT)), ROUND_IT))
            if far < lamp.place.w and seen[index] > 0.0:
                bright = lamp.tint.rgb * (
                    strength(lamp, index, time, far) * seen[index])
                # In its light from where the body turns to the lamp, and
                # all of it soon after. What stands in the lamp itself is
                # in its light from all sides.
                turned = max(
                    smoothstep(0.0, TURN, dot(facing, to / max(far, 1.0e-4))),
                    1.0 - smoothstep(AMID * 0.5, AMID, distance(
                        foot.xy, lamp.place.xy)))
                if lamp.tint.w >= BLAZE:
                    # And what burns in a fire, from its foot up.
                    turned = max(turned, fire.w * (
                        1.0 - smoothstep(0.2, 1.3, high / CLIMBS)))
                glow += bright * (turned + BACK)
                gleam += bright * (turned * rim)
        glow = desaturate(glow, mix(TINGED, PLAIN, foot.z))
        gleam *= RIM * step(0.5, leans)
        back = float3(0.0)
        if behind.r + behind.g + behind.b > 0.03:
            # It comes round its edges, in the fire's own colour however
            # much of it.
            back = behind * (edged(pictures, at, edge, unit) * BACKLIT)
            most = max(back.r, max(back.g, back.b))
            back *= light.tonemap_exposure(most, 1.0) / max(most, 1.0e-4)
        if foot.z > 0.0:
            # No more of it than MOST: a colour in much light stays its
            # own, and does not go white.
            glow = MOST * light.tonemap_exposure(glow, 1.0 / MOST)
            lit_by = by_lamps(own, glow, gleam + back)
            lit = mix(lit, mix(lit_by, own, shines), foot.z)
        else:
            # On the land it comes on top of the sky's.
            lit += (own * lamped(glow, sky) + lamped(gleam, sky) * LESS
                    + back * mix(BY_DAY, 1.0, sky.tone.w)) * (1.0 - shines)
    drawn = float4(lit * color.a, color.a)
    if fire.w > 0.0:
        drawn = ablaze(drawn, pictures, at, edge, unit,
                       world - foot.xy, time, fire)
    # Less of it where it goes out of sight.
    return drawn * left
