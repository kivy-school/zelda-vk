from pyspirv import *  # type: ignore
from pyspirv.stdlib.fragment.surface import bump  # type: ignore

# The light of the game, for what leans: the ground by its heights, and
# what stands on it by its body.

# Towards the light, 1 long: from up and to the left, and from above.
SUN = float3(-0.45, 0.45, 0.771)
# What is left of white in the shade: some of its red and green go.
COOL = float3(0.8, 0.87, 0.98)


def lighted(color: float3, rise: float2) -> float3:
    # The colour of a surface that rises by `rise`, to the right and up
    # the screen. A flat one keeps its own; what leans away from the light
    # is deeper and a little cooler, what leans towards it paler.
    reach = dot(bump(float3(0.0, 0.0, 1.0), rise, 1.0), SUN) / SUN.z
    dim = clamp(1.0 - reach, 0.0, 1.0)
    glow = clamp(reach - 1.0, 0.0, 0.3)
    return pow(color, 1.0 + 0.9 * dim - 1.4 * glow) * mix(
        float3(1.0), COOL, dim)
