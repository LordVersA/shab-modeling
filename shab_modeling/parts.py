"""Finished pieces in the house shape, taken from approved models. `g` pieces go inside a part(); the others make their own nodes.
Fronts face -Y: `y` is the surface a piece sits on, and it grows towards the viewer."""
from math import cos, sin, tau
from mathutils import Vector
from . import joint, part
from .shape import METAL, VARY, WOOD, uneven


def turned(g, x, y, z, profile, mat, sides=14, size=METAL):
    """Rings of (radius, height above the surface), real measures, around an axis that points at the viewer. Studs, plates, knobs."""
    g.loft([[(x+r*size*cos(tau*i/sides), y-h*size, z+r*size*sin(tau*i/sides)) for i in range(sides)] for r, h in profile], mat)


STUD = ((.026, -.004), (.026, .004), (.02, .014), (.008, .019))
PLATE = ((.054, -.002), (.054, .006), (.046, .011), (.021, .013), (.017, .03), (.009, .034))
KNOB = ((.017, -.002), (.012, .006), (.011, .016), (.02, .024), (.022, .032), (.014, .04))


def leaf(hinge, name, side, width, low, high, paint, iron, *, plank=.035*WOOD, rail=.02*WOOD, planks=3, studs=3,
         rails=(.12, .5, .88), battens=(.25, .75), rail_height=.115, inset=.14, size=METAL):
    """A door, shutter or lid of planks with studded rails. Nodes <name>_Wood and <name>_Studs.
    side: it runs from its pins to +x (1) or -x (-1). Its back is at y=0 of the hinge, its planks' front at y=-plank.
    rails, battens: heights as shares of the leaf, front and back. inset: how far battens stay from both edges; near the pins they would hit a frame."""
    shares = uneven(planks, 2*VARY)
    tall = high-low
    zs = [low+tall*s+.15*tall*(u-1) for s, u in zip(rails, uneven(len(rails)))]
    with part(name+'_Wood', hinge) as g:
        x = .004
        for share in shares:
            w = share/sum(shares)*(width-.008)
            drop = .015*abs(share-1)
            g.box((side*(x+w/2), -plank/2, (low+high-drop)/2), (w-.005, plank, tall-drop), paint('boards'))
            x += w
        # a board behind the planks: no light through the joints
        g.box((side*width/2, -.012, (low+high)/2), (width-.02, .012, tall-.02), paint('shelf'), 0)
        for z in zs:
            g.box((side*(width-.025)/2, -plank-rail/2+.002, z), (width-.055, rail+.004, rail_height), paint('shelf'))
        for s in battens:
            g.box((side*width/2, rail/2, low+tall*s), (width-2*inset, rail+.004, .87*rail_height), paint('shelf'))
    with part(name+'_Studs', hinge, smooth_angle=.7) as g:
        for z in zs:
            for i in range(studs):
                turned(g, side*(.07+i*(width-.165)/(studs-1)), -plank-rail, z, STUD, iron, size=size)


def ring(parent, name, x, y, z, mat, *, size=METAL):
    """A plate and a hanging ring: knocker or pull. Returns its pin (swing it with dangle); Grip_<name> is where a hand goes."""
    pin = _pin(parent, name, x, y, z, mat, size)
    big, sides, steps = .055*size, 10, 32
    rings = []
    for t in (tau*i/steps for i in range(steps)):
        r = .0085*size*(1.25-.25*cos(t))      # heavier at the bottom
        rings.append([((big+r*cos(a))*sin(t), r*sin(a), -big+(big+r*cos(a))*cos(t)) for a in (tau*j/sides for j in range(sides))])
    with part(name+'_Knocker', pin, smooth_angle=.8) as g:
        g.loft(rings, mat, closed=True)
    joint('Grip_'+name, pin, (0, 0, -.11*size))
    return pin


def bar(parent, name, x, y, z, mat, *, size=METAL):
    """A plate and a hanging bar. Same nodes as ring()."""
    pin = _pin(parent, name, x, y, z, mat, size)
    with part(name+'_Knocker', pin, smooth_angle=.8) as g:
        g.loft([[(r*size*cos(tau*i/12), r*size*.8*sin(tau*i/12), h*size) for i in range(12)]
                for r, h in ((.008, .012), (.014, .004), (.011, -.02), (.011, -.085), (.019, -.1), (.021, -.122), (.014, -.136))], mat)
    joint('Grip_'+name, pin, (0, 0, -.11*size))
    return pin


def _pin(parent, name, x, y, z, mat, size):
    with part(name+'_Plate', parent, smooth_angle=.6) as g:
        turned(g, x, y, z, PLATE, mat, 24, size)
    return joint('Knocker_'+name, parent, (x, y-.042*size, z))


def strap(g, side, length, y, z, mat, *, size=METAL):
    """An iron strap hinge on the front of a leaf whose pins are at x=0: the knuckle, a strap that narrows, and a round end."""
    t, h = .006*size, .03*size
    g.cylinder((0, y-t/2, z-.75*h), (0, y-t/2, z+.75*h), .011*size, mat)
    ends = [(side*u*length, z+v*h*(1-.45*u), y+d) for u, v, d in ((0, -.5, .002), (1, -.5, .002), (1, .5, .002), (0, .5, .002))]
    back = [(x, d, k) for x, k, d in ends]
    front = [(x, y-t, k) for x, k, d in ends]
    g.loft([back, front], mat)
    turned(g, side*length, y, z, ((.022, -.0015), (.022, .004), (.016, .009)), mat, 16, size)


# For realistic models: real sizes, no METAL factor

def rects(g, rings, mat, closed=False):
    """Rectangles (x0, z0, x1, z1, y) joined up: a pressed panel, or with closed=True a frame with a hole."""
    g.loft([[(a, y, b), (c, y, b), (c, y, d), (a, y, d)] for a, b, c, d, y in rings], mat, closed=closed)


def grow(r, by, y):
    return (r[0]-by, r[1]-by, r[2]+by, r[3]+by, y)


def moulding(g, r, width, y, rise, mat):
    """A raised pressed line around the rectangle r, on a face at y; rise < 0 is towards the street."""
    sunk = y-rise*.4
    rects(g, [grow(r, 0, sunk), grow(r, -.006, y+rise), grow(r, .006-width, y+rise), grow(r, -width, sunk)], mat, True)


def disc(g, at, profile, mat, sides=20, way=-1):
    """Rings (radius, height) around an axis along y. way -1 grows towards the street, 1 into the house."""
    x, y, z = at
    g.loft([[(x+r*cos(tau*i/sides), y+way*h, z+r*sin(tau*i/sides)) for i in range(sides)] for r, h in profile], mat)


def screw(g, x, y, z, mat, way=-1, r=.0045):
    disc(g, (x, y, z), ((r, -.001), (r, .001), (r*.6, .0022)), mat, 8, way)


def tube(g, path, r, mat, sides=10, turn=.05):
    """A bent pipe; corners are rounded with radius `turn`."""
    path = [Vector(p) for p in path]
    line = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        p, q = b+(a-b).normalized()*turn, b+(c-b).normalized()*turn
        line += [(1-t)**2*p+2*t*(1-t)*b+t*t*q for t in (0, .25, .5, .75, 1)]
    line.append(path[-1])
    ways = [(b-a).normalized() for a, b in zip(line, line[1:])]
    u = ways[0].orthogonal().normalized()
    rings = []
    for i, p in enumerate(line):
        w = (ways[max(i-1, 0)]+ways[min(i, len(ways)-1)]).normalized()
        u = (u-w*u.dot(w)).normalized()
        v = w.cross(u)
        rings.append([p+r*(u*cos(tau*k/sides)+v*sin(tau*k/sides)) for k in range(sides)])
    g.loft(rings, mat)
