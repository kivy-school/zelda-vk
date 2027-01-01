from pyspirv import *  # type: ignore
from pyspirv.stdlib.fragment.noise import fbm, turbulence  # type: ignore
from pyspirv.stdlib.fragment.random import random1  # type: ignore

# Fire, as the fire spell burns on the ground and as what stands in it
# burns with it: small fires side by side, the air that climbs through
# them, which tears them into tongues and pulls them aside, and their
# colours by how hot they are.

# How hot its heart is, and hotter still.
CORE = float3(1.0, 0.95, 0.62)
WHITE = float3(1.0, 1.0, 1.0)
# How fast the air climbs through it, in units a second.
CLIMB = 95.0
# How tall a small fire burns at its most, in units, and how wide at its
# foot.
TALL = 46.0
WIDE = 17.0


def rand(seed: float) -> float:
    # A number from 0 to 1 that goes with `seed`, as different for seeds
    # that are near each other as for any two.
    return random1(seed * 127.1)


def torn(across: float, up: float, seconds: float, seed: float) -> float:
    # How much the climbing air tears at a fire at a place, after so many
    # seconds: in creases, which leave tongues between them.
    return turbulence(float2(
        across * 0.045 + seed * 17.0, (up - seconds * CLIMB) * 0.032), 3)


def pulled(across: float, up: float, seconds: float, seed: float) -> float:
    # How far it pulls the fire aside there: half to either side at most.
    return fbm(float2(
        (up - seconds * CLIMB) * 0.03, across * 0.01 + seed * 9.0), 2) - 0.5


def tuft(rel: float2, size: float, lick: float, sway: float) -> float:
    # How hot one small fire is at a place from its foot: most a little
    # over its foot and in its middle, less the higher and the further
    # out, and nothing at what it comes out of. The air that climbs
    # through it tears it into tongues and pulls it aside, the more the
    # higher.
    up = rel.y / (TALL * size)
    risen = clamp(up, 0.0, 1.3)
    wide = WIDE * (0.3 + 0.7 * size) * (1.0 - 0.6 * min(risen, 1.0))
    across = (rel.x - sway * risen) / wide
    return ((1.0 - across * across) * max(1.2 - up, 0.0)
            * smoothstep(-0.12, 0.2, up)
            - lick * (0.3 + 1.3 * risen) - max(up - 1.2, 0.0) * 4.0)


def fiery(hot: float, tint: float3, shade: float3) -> float3:
    # Fire by how hot it is: its dark side's colour at its edge, its own
    # further in, and white-hot at its heart.
    color = mix(shade * 0.8, tint, smoothstep(0.06, 0.42, hot))
    color = mix(color, CORE, smoothstep(0.4, 0.8, hot))
    return mix(color, WHITE, smoothstep(0.85, 1.25, hot) * 0.6)
