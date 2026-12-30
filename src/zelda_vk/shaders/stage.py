from pyspirv import *  # type: ignore
from light import lighted  # type: ignore

# Everything that stands on the map, drawn in one go: each is a rectangle of
# the world that shows a rectangle of the sheet Skia drew the pictures on.
# The first of the list is not one of them: it is what the camera shows and
# how large the sheet is.
#
# What has a body has a second picture on the sheet, of how it leans: red
# is how much it rises to the right, green how much up the picture, HALF
# of either is flat. The light falls on its colours by that.
HALF = 0.50196
# How much it rises where the picture says all it can.
STEEP = 2.5

QUAD = [float2(0.0, 0.0), float2(1.0, 0.0), float2(1.0, 1.0),
        float2(0.0, 0.0), float2(1.0, 1.0), float2(0.0, 1.0)]


class Stand:
    place: float4   # left, bottom, width, height, in units of the world
    cell: float4    # left, top, width, height of its picture, 0 to 1
    relief: float4  # the same of the picture of how it leans; no width: it has none


class Seen:
    position: float4
    at: float2
    lean: float2    # where in the picture of how it leans
    leans: float    # 1 where there is one


def vertex(vertex_index: int, instance_index: int, resolution: float2,
           stands: list[Stand]) -> Seen:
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
    return Seen(float4(spot / resolution * 2.0 - 1.0, 0.0, 1.0),
                at=float2(texel.x / sheet.x, 1.0 - texel.y / sheet.y),
                lean=float2(lean.x / sheet.x, 1.0 - lean.y / sheet.y),
                leans=step(1.0e-6, stand.relief.z))


def fragment(at: float2, lean: float2, leans: float,
             pictures: Texture) -> float4:
    color = pictures(at)
    way = pictures(lean)
    if leans > 0.5 and color.a > 0.004:
        rise = (way.rg - HALF * way.a) * STEEP
        color = float4(lighted(color.rgb / color.a, rise) * color.a, color.a)
    return color
