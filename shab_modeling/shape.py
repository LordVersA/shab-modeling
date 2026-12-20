"""The approved shape language: chunky and hand cut (door C, 2026-12-20)."""
EDGE = .18     # edge cut, as a share of the thinnest side. g.box and g.bar use it unless told otherwise
WOOD = 1.8     # visible wood, times its real thickness
VARY = .15     # how far repeated pieces differ
METAL = 1.5    # studs, knobs, knockers: size over the real thing. What a hand closes around stays under 35 mm
_UNEVEN = (1, -.8, .4, -.5, .7, -1, .2, -.3)     # written down, not random


def uneven(n, amount=VARY):
    """n factors around 1 for pieces in a row: never two alike side by side."""
    return [1+amount*_UNEVEN[i % len(_UNEVEN)] for i in range(n)]
