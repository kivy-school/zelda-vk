from pyspirv import *  # type: ignore
import pyspirv.stdlib.fragment.light as light  # type: ignore
import pyspirv.stdlib.fragment.sdf as sdf  # type: ignore
from pyspirv.stdlib.vertex.quad import quad_uv  # type: ignore
from fire import fiery, pulled, rand, torn, tuft  # type: ignore
from sky import Sky, toned  # type: ignore

# The effects of the game: what flies up, burns, strikes and goes up in
# smoke. Each is one square that knows its kind, how far through it is,
# and two colours; all that are in sight are drawn in one pass, and what
# they show is worked out here.
#
# They are drawn twice: under what stands on the map, and over it. Most
# show only over it. What goes round somebody shows its far side under
# him and its near side over him.

# The line round a shape, where a square is 2 tall.
LINE = 0.024
# How far the light, from up and to the left, is cut off by a shape.
CUT = float2(0.075, -0.075)
# How much of its colour the light in the air adds in its middle, in the
# night, and how much of that in the full light of the day.
HALO = 0.26
BY_DAY = 0.5
WHITE = float3(1.0, 1.0, 1.0)
TURN = 6.2832

# The fire spell, in units of the world. What is left round its line in
# its square: from each end of it to the square's edge, under it, and
# over one that leads north or south.
EDGE = 44.0
LOW = 44.0
HIGH = 90.0
# Of its time, the part in which the fire has spread to the end of its
# line.
SPREAD = 0.22
# How many fires catch along the line and how far to either side of it.
# How far the climbing air pulls them aside at most, and how many sparks
# they throw.
FIRES = 15
DEEP = 13.0
ASIDE = 22.0
EMBERS = 8
# How bright the light is that one throws on the ground at its foot.
POOL = 0.42

# The healing, in units of the world: from the feet of whoever it is
# round to the square's lower edge, and how tall he is. How much of the
# depth of a ring round him shows, and of the circle on the ground under
# him: they are seen from the south, and a little from above.
FEET = 40.0
BODY = 70.0
RINGS = 3
ROUND = 0.36
FLOOR = 0.46
MOTES = 7


class Spark:
    place: float4    # left, bottom, width, height, in units of the world
    look: float4     # its kind, how far through it is, a number of its
    #                  own, and the seconds it has played
    tint: float4     # its colour, and the way it leads
    shade: float4    # the colour of its dark side


class Stand:
    # What stands on the map, as the stage has it. The first of the list
    # is none: it tells how many there are.
    place: float4    # left, bottom, width, height, in units of the world
    cell: float4     # left, top, width, height of its picture, 0 to 1
    relief: float4
    foot: float4     # where it stands: x, and y for what is before it


class Seen:
    position: float4
    local: float2    # from its middle: 1 is its top
    at: float2       # from its middle, in units of the world
    half: float2     # half its size, in them
    world: float2    # where on the map
    look: float4
    tint: float4
    shade: float3
    soft: float      # a pixel
    front: float     # 1 over what stands on the map, 0 under it


def vertex(vertex_index: int, instance_index: int, resolution: float2,
           sparks: list[Spark]) -> Seen:
    # The first of the list is no effect: what the camera shows of the
    # world, and which of the two times this is.
    view = sparks[0].place
    front = sparks[0].look.x
    spark = sparks[instance_index + 1]
    # Under what stands on the map, only what goes round somebody shows:
    # the others take up no room there.
    size = spark.place.zw * (
        1.0 if front > 0.5 or abs(spark.look.x - 1.0) < 0.5 else 0.0)
    corner = quad_uv(vertex_index)
    scale = resolution / view.zw
    spot = (spark.place.xy - view.xy + corner * size) * scale
    tall = max(spark.place.w, 0.001)
    return Seen(
        float4(spot / resolution * 2.0 - 1.0, 0.0, 1.0),
        local=(corner * 2.0 - 1.0) * float2(spark.place.z / tall, 1.0),
        at=(corner - 0.5) * spark.place.zw, half=spark.place.zw * 0.5,
        world=spark.place.xy + corner * spark.place.zw,
        look=spark.look, tint=spark.tint, shade=spark.shade.rgb,
        soft=2.0 / (tall * scale.y), front=front)


def ease(part: float) -> float:
    # Fast at first, then slower.
    return 1.0 - (1.0 - part) * (1.0 - part)


def fill(far: float, soft: float) -> float:
    # 1 inside a shape, from how far outside it a place is.
    return 1.0 - smoothstep(-soft, soft, far)


def over(under: float4, color: float3, cover: float) -> float4:
    return under * (1.0 - cover) + float4(color * cover, cover)


def inked(under: float4, far: float, color: float3, line: float3,
          soft: float) -> float4:
    # A shape in its colour, lined in another.
    lined = over(under, line, fill(far - LINE, soft))
    return over(lined, color, fill(far, soft))


def turned(at: float2, angle: float) -> float2:
    c = cos(angle)
    s = sin(angle)
    return float2(at.x * c + at.y * s, at.y * c - at.x * s)


def dash(at: float2, start: float2, end: float2) -> float:
    # How far from a stroke.
    along = end - start
    part = clamp(dot(at - start, along) / dot(along, along), 0.0, 1.0)
    return length(at - start - along * part)


def leaf(at: float2) -> float:
    # How far outside a leaf that lies along x, a quarter long.
    return max(length(at - float2(0.0, 0.144)),
               length(at + float2(0.0, 0.144))) - 0.194


def glint(at: float2, size: float) -> float:
    # How far outside a star of four points.
    part = abs(at) / size
    reach = sqrt(part.x) + sqrt(part.y)
    return (reach * reach - 1.0) * size * 0.3


def leaves(local: float2, age: float, seed: float, tint: float3,
           shade: float3, soft: float, storm: float) -> float4:
    # Leaves that burst out and fall; in a storm, that whirl inward.
    drawn = float4(0.0)
    gone = 1.0 - smoothstep(0.62, 1.0, age)
    for index in range(7):
        own = rand(seed * 13.0 + index * 1.7)
        angle = seed * TURN + index * 0.898 + own
        reach = (0.12 + 0.6 * ease(age)) * (0.5 + 0.5 * own)
        middle = (float2(cos(angle), sin(angle)) * reach
                  + float2(0.0, 0.25 - 0.6 * age * age))
        whirl = angle + age * 5.5
        middle = mix(middle, float2(cos(whirl), sin(whirl)) * (
            0.78 - 0.5 * age), storm)
        size = max((1.25 + 0.7 * own) * gone * (1.0 + 0.2 * storm), 0.001)
        at = turned(local - middle, angle + age * (own - 0.5) * 16.0) / size
        far = leaf(at) * size
        # Its lower half in shade, and a rib between the halves.
        tone = mix(tint, shade, step(at.y, 0.0) * 0.75)
        tone = mix(tone, shade * 0.7, 1.0 - smoothstep(
            0.004, 0.004 + soft / size, abs(at.y)))
        drawn = inked(drawn, far, tone, shade * 0.5, soft)
    return drawn


def inside(at: float2, half: float2, far: float) -> float:
    # 1 well inside a square, and less within `far` of its edge: light
    # that has no end of its own goes out there.
    return smoothstep(0.0, far, -sdf.sd_box(at, half))


def oval(at: float2, radius: float, flat: float) -> float:
    # How far outside a circle that lies flat, of which `flat` of its
    # depth shows.
    return sdf.sd_ellipse(at, float2(radius, radius * flat))


def mend(at: float2, half: float2, front: float, age: float, seed: float,
         played: float, tint: float3, shade: float3) -> float4:
    # The healing: light alone, round somebody. A circle of neon widens
    # on the ground under him; rings of it rise round him from his feet
    # to over his head, and points of light wind up round him. What of
    # them is behind him is drawn under him, the rest over him.
    feet = at - float2(0.0, FEET - half.y)
    lit = float3(0.0)
    if front < 0.5:
        reach = 22.0 + 28.0 * ease(min(age * 1.6, 1.0))
        far = oval(feet, reach, FLOOR)
        fade = 1.0 - smoothstep(0.55, 1.0, age)
        lit += light.neon(far, tint, 2.4, 4.0) * fade
        lit += light.neon(
            oval(feet, reach * 0.64, FLOOR), shade, 1.4, 3.0) * (fade * 0.6)
        lit += shade * (light.glow_inner(far, reach * 0.45) * 0.3 * fade)
    for index in range(RINGS):
        life = clamp((age - 0.16 * index) / 0.62, 0.0, 1.0)
        middle = feet - float2(0.0, BODY * (0.04 + 1.02 * life))
        shown = smoothstep(0.0, 0.14, life) * (1.0 - smoothstep(0.7, 1.0, life))
        # Its half to the north is the one behind him.
        near = 1.0 - smoothstep(-1.5, 1.5, middle.y)
        lit += light.neon(
            oval(middle, mix(34.0, 24.0, life), ROUND), tint, 2.0, 4.0) * (
            shown * mix((1.0 - near) * 0.7, near, front))
    for index in range(MOTES):
        own = rand(seed * 5.0 + index * 2.3)
        life = clamp((age - own * 0.3) / 0.7, 0.0, 1.0)
        turn = own * TURN + played * (5.0 + 3.0 * own)
        mote = float2(
            cos(turn) * (30.0 - 8.0 * life),
            sin(turn) * 30.0 * ROUND + 6.0
            + (BODY + 12.0) * life * (0.7 + 0.3 * own))
        behind = step(0.0, sin(turn))
        lit += light.led(feet - mote, tint, 1.8, 3.0) * (
            sin(life * 3.1416) * mix(behind, 1.0 - behind, front))
    lit = light.tonemap_exposure(lit, 1.3) * inside(at, half, 16.0)
    return float4(lit, max(lit.r, max(lit.g, lit.b)) * 0.55)


def nearest(stands: list[Stand], pictures: Texture, world: float2) -> float:
    # Of all that stands on the map and shows something at a place, where
    # the one stands that is nearest to the eye: what stands further
    # south than that is before all of them, what stands further north is
    # behind one. Far to the north if nothing shows anything there.
    south = 1.0e6
    for index in range(int(stands[0].foot.y)):
        stand = stands[index + 1]
        part = (world - stand.place.xy) / stand.place.zw
        if (stand.foot.y < south and part.x > 0.0 and part.x < 1.0
                and part.y > 0.0 and part.y < 1.0):
            shown = pictures(float2(
                stand.cell.x + part.x * stand.cell.z,
                1.0 - stand.cell.y - (1.0 - part.y) * stand.cell.w))
            if shown.a > 0.5:
                south = stand.foot.y
    return south


def blaze(at: float2, half: float2, world: float2, way: float, age: float,
          seed: float, played: float, tint: float3, shade: float3, sky: Sky,
          pictures: Texture, stands: list[Stand]) -> float4:
    # The fire spell: a line of ground ahead of him catches fire, from
    # him outward: small fires that lick up side by side, throw sparks
    # and burn down. The line leads east, north, west or south, as `way`
    # is 0 to 3. They burn among what stands on the map: what stands
    # nearer than one hides it.
    upright = step(0.5, mod(way, 2.0))
    low = mix(float2(EDGE - half.x, LOW - half.y),
              float2(0.0, LOW - half.y), upright)
    high = mix(float2(half.x - EDGE, LOW - half.y),
               float2(0.0, half.y - HIGH), upright)
    back = step(1.5, way)
    start = mix(low, high, back)
    end = mix(high, low, back)
    long = length(end - start)
    ahead = (end - start) / long
    aside = float2(ahead.y, -ahead.x)
    along = dot(at - start, ahead)
    # How far the fire has spread.
    head = max(long * ease(min(age / SPREAD, 1.0)), 1.0)
    # How far north something may stand here and not be hidden.
    open = nearest(stands, pictures, world)

    # The air that climbs through all the fires is one.
    lick = torn(at.x, at.y, played, seed)
    sway = pulled(at.x, at.y, played, seed) * ASIDE
    # The fires near here: each catches as the fire comes to it, and
    # burns down in its own time.
    apart = long / float(FIRES)
    nearest = floor((along - 22.0 * ahead.y) / apart - 0.5)
    hot = -10.0
    # The light they throw on the ground at their feet.
    pool = 0.0
    for near in range(4):
        which = nearest - 1.0 + float(near)
        if which > -0.5 and which < float(FIRES) - 0.5:
            own = rand(seed * 7.0 + which * 3.3)
            far = (which + 0.5) * apart
            rel = at - start - ahead * far - aside * ((own - 0.5) * 2.0 * DEEP)
            # None where he stands in front of it himself, and none
            # behind what stands nearer.
            if far > 28.0 * ahead.y and world.y - rel.y <= open:
                begin = SPREAD * (1.0 - sqrt(1.0 - far / long))
                done = 0.66 + 0.3 * rand(own * 5.1)
                size = (smoothstep(begin, begin + 0.1, age)
                        * (1.0 - smoothstep(done - 0.24, done, age))
                        * (0.5 + 0.62 * rand(own * 9.7)))
                pool = max(pool, size * light.falloff_range(
                    length(rel * float2(1.0, 2.6)), 40.0))
                if (size > 0.1 and abs(rel.x) < 32.0 and rel.y > -12.0
                        and rel.y < 64.0):
                    hot = max(hot, tuft(rel, size, lick, sway))
    cover = smoothstep(0.0, 0.16, hot)
    color = fiery(hot, tint, shade)

    lit = float3(0.0)
    # The sparks the fires throw up, each a white-hot point in a halo of
    # their colour that cools as it climbs.
    for index in range(EMBERS):
        own = rand(seed * 3.0 + index * 4.1)
        far = long * rand(own * 6.7)
        cycle = played * (1.1 + 0.8 * own) + own * 7.0
        life = fract(cycle)
        begin = SPREAD * (1.0 - sqrt(1.0 - far / long))
        burns = smoothstep(begin, begin + 0.08, age) * (
            1.0 - smoothstep(0.7, 0.92, age))
        middle = (start + ahead * far + aside * (
            (rand(own * 2.3 + floor(cycle)) - 0.5) * 2.0 * DEEP) + float2(
            9.0 * sin(life * 7.0 + own * 5.0),
            10.0 + (36.0 + 40.0 * own) * life))
        cool = 1.0 - life
        lit += light.led(at - middle, mix(shade, tint, cool),
                         1.6 * cool + 0.4, 2.2) * (cool * burns * step(
            world.y - at.y + start.y + ahead.y * far, open))
    lit = light.tonemap_exposure(lit, 1.4) * inside(at, half, 40.0)
    # The light in the air over the line, while it burns.
    air = light.falloff_range(sdf.sd_segment(
        at - float2(0.0, 16.0), start, start + ahead * head), 56.0)
    haze = (mix(shade, tint, air) * (
        air * smoothstep(0.0, 0.1, age) * (1.0 - smoothstep(0.6, 1.0, age))
        * HALO) + tint * (pool * POOL)) * mix(BY_DAY, 1.0, sky.tone.w)
    # Its light lies on the ground, under everything that stands there.
    haze *= step(1.0e5, open)
    seen = cover * 0.94
    return float4(
        color * cover + (lit + haze) * (1.0 - seen),
        seen + max(lit.r, max(lit.g, lit.b)) * 0.8 * (1.0 - seen))


def bolt(local: float2, age: float, seed: float, tint: float3,
         shade: float3, soft: float) -> float4:
    # Lightning from the top of the square to a place near its foot, which
    # jumps a few times before it goes.
    foot = float2(0.0, -0.72)
    jolt = floor(age * 7.0)
    far = 10.0
    last = float2((rand(seed + jolt) - 0.5) * 0.3, 1.0)
    for index in range(1, 6):
        step_down = float(index) / 5.0
        sideways = (rand(seed * 3.0 + jolt * 7.0 + float(index)) - 0.5) * 0.52
        here = float2(sideways * (1.0 - step(4.5, float(index))),
                      1.0 - 1.72 * step_down)
        far = min(far, dash(local, last, here))
        last = here
    shown = 1.0 - smoothstep(0.5, 1.0, age)
    drawn = over(float4(0.0), shade, fill(far - 0.075 - LINE, soft) * shown)
    drawn = over(drawn, tint, fill(far - 0.075, soft) * shown)
    drawn = over(drawn, WHITE, fill(far - 0.03, soft) * shown)
    # Where it strikes: a ring on the ground and a star.
    flat = float2(local.x, (local.y - foot.y) * 2.2)
    reach = 0.1 + 0.36 * ease(age)
    burst = abs(length(flat) - reach) - 0.045 * (1.0 - age)
    drawn = over(drawn, tint, fill(burst, soft * 2.2) * (1.0 - age))
    star = glint(local - foot, max(0.34 * (1.0 - age), 0.001))
    drawn = inked(drawn, star, WHITE, tint, soft)
    return drawn


def slash(local: float2, age: float, seed: float, tint: float3,
          shade: float3, soft: float) -> float4:
    # A crescent that sweeps round.
    swept = max(3.7 * ease(min(age * 2.2, 1.0)), 0.001)
    angle = mod(atan2(local.y, local.x) - seed * TURN, TURN)
    along = angle / swept
    gone = smoothstep(0.45, 1.0, age)
    thick = 0.17 * sin(clamp(along, 0.0, 1.0) * 3.1416) * (1.0 - gone)
    far = abs(length(local) - 0.66) - thick + 0.006 + gone * LINE * 1.5
    far = mix(far, 1.0, step(1.0, along))
    drawn = inked(float4(0.0), far, tint, shade, soft)
    return over(drawn, WHITE, fill(far + thick * 0.55, soft))


def claw(local: float2, age: float, seed: float, tint: float3,
         shade: float3, soft: float) -> float4:
    # Three scratches, drawn from one end to the other.
    drawn = float4(0.0)
    at = turned(local, 0.95 + (seed - 0.5) * 0.5)
    reach = ease(min(age * 2.6, 1.0))
    shown = 1.0 - smoothstep(0.55, 1.0, age)
    for index in range(3):
        offset = (float(index) - 1.0) * 0.36
        half = 0.78 - 0.16 * abs(float(index) - 1.0)
        along = (at.x + half) / (2.0 * half)
        thick = 0.085 * sin(clamp(along, 0.0, 1.0) * 3.1416) * shown
        far = abs(at.y - offset) - thick + 0.006 + (1.0 - shown) * LINE * 1.5
        far = mix(far, 1.0, step(reach, along))
        far = mix(far, 1.0, step(along, 0.0))
        drawn = inked(drawn, far, tint, shade, soft)
    return drawn


def cloud(at: float2, age: float, seed: float) -> float:
    # How far outside a puff of smoke: balls that part and dwindle.
    grown = ease(min(age * 1.5, 1.0))
    gone = 1.0 - smoothstep(0.45, 1.0, age)
    far = length(at) - 0.3 * gone
    for index in range(6):
        own = rand(seed * 7.0 + index * 3.1)
        angle = index * 1.047 + seed * TURN + own
        middle = (float2(cos(angle), sin(angle) * 0.8) * (0.16 + 0.44 * grown)
                  + float2(0.0, 0.18 * age))
        far = min(far, length(at - middle) - (0.2 + 0.12 * own) * gone)
    return far


def puff(local: float2, age: float, seed: float, tint: float3,
         shade: float3, soft: float) -> float4:
    far = cloud(local, age, seed)
    # Its lower right is what its upper left keeps the light from.
    tone = mix(tint, shade, smoothstep(
        -soft, soft, cloud(local + CUT, age, seed)))
    return inked(float4(0.0), far, tone, shade * 0.6, soft)


def nova(local: float2, age: float, seed: float, tint: float3,
         shade: float3, soft: float) -> float4:
    # A flash, a ring that widens, and rays that fly from it.
    far = length(local)
    reach = 0.16 + 0.56 * ease(age)
    drawn = over(float4(0.0), WHITE, fill(
        far - 0.45 * (1.0 - age * 2.6), soft) * 0.85)
    for index in range(8):
        angle = index * 0.7854 + seed * TURN
        way = float2(cos(angle), sin(angle))
        ray = dash(local, way * (reach + 0.07),
                   way * (reach + 0.07 + 0.3 * (1.0 - age)))
        drawn = inked(drawn, ray - 0.04 * (1.0 - age) + 0.004, tint, shade,
                      soft)
    band = abs(far - reach) - 0.1 * (1.0 - age) + 0.004
    return inked(drawn, band, tint, shade, soft)


def halo(local: float2, age: float, tint: float3, shade: float3,
         sky: Sky) -> float4:
    # The light in the air round what burns or glows: no shape, only
    # light, added to what is under it. Most in its middle, and deeper in
    # colour further out; it comes at once, and goes slowly. The less of
    # it shows the more light the hour has itself.
    power = light.falloff_range(length(local), 1.0)
    shown = smoothstep(0.0, 0.12, age) * (1.0 - smoothstep(0.35, 1.0, age))
    return float4(mix(shade, tint, power) * (
        power * shown * HALO * mix(BY_DAY, 1.0, sky.tone.w)), 0.0)


def fragment(local: float2, at: float2, half: float2, world: float2,
             look: float4, tint: float4, shade: float3, soft: float,
             front: float, sky: Sky, pictures: Texture,
             stands: list[Stand]) -> float4:
    kind = int(look.x + 0.5)
    age = look.y
    seed = look.z
    drawn = float4(0.0)
    match kind:
        case 0:
            drawn = leaves(local, age, seed, tint.rgb, shade, soft, 0.0)
        case 1:
            drawn = mend(at, half, front, age, seed, look.w, tint.rgb, shade)
        case 2:
            drawn = blaze(at, half, world, tint.a, age, seed, look.w,
                          tint.rgb, shade, sky, pictures, stands)
        case 3:
            drawn = leaves(local, age, seed, tint.rgb, shade, soft, 1.0)
        case 4:
            drawn = bolt(local, age, seed, tint.rgb, shade, soft)
        case 5:
            drawn = slash(local, age, seed, tint.rgb, shade, soft)
        case 6:
            drawn = claw(local, age, seed, tint.rgb, shade, soft)
        case 7:
            drawn = puff(local, age, seed, tint.rgb, shade, soft)
        case 8:
            drawn = nova(local, age, seed, tint.rgb, shade, soft)
        case _:
            drawn = halo(local, age, tint.rgb, shade, sky)
    if kind == 0 or kind == 3 or kind == 7:
        # Leaves and smoke give no light: the hour shows them as it
        # shows the land.
        drawn = float4(toned(drawn.rgb, sky), drawn.a)
    return drawn
