"""Parametric rigid components, local Z up, front toward -Y."""
import json
from math import cos, sin
from pathlib import Path
from . import joint, material, part

STYLES = json.loads(Path(__file__).with_name('styles.json').read_text())


def finishes(look):
    cache = {}

    def paint(surface):
        if surface not in cache:
            color, roughness, value = STYLES[look][surface]
            m = material(surface, color, roughness=roughness)
            rgba = (*[c * value for c in m.diffuse_color[:3]], 1)
            m.diffuse_color = rgba
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba
            cache[surface] = m
        return cache[surface]
    return paint


def facade(parent, name, at, paint, width=5, height=3, bays=2, door=1, depth=.2):
    """Open wall bays around a swinging door. No backing wall through openings."""
    if bays < 1 or door < .7 or width-door < bays*.6 or height < 2.45 or depth < .06:
        raise ValueError("Insufficient clearance for door or windows")
    root = joint(name, parent, at)
    left = -width/2
    start = left + .16 + door
    span = (width/2-start-.16)/bays
    with part(name+'_Masonry', root) as g:
        g.box((0,0,(height+2.2)/2),(width,depth,height-2.2),paint('wall'),.012)
        for x in (left+.08,width/2-.08):
            g.box((x,0,1.1),(.16,depth,2.2),paint('wall'),.01)
        g.box((start+bays*span/2,0,.37),(span*bays,depth,.74),paint('wall'),.012)
        for i in range(bays+1):
            x = start+i*span
            g.box((x,0,1.47),(.074,depth+.05,1.46),paint('trim'))
        for z in (.74,2.2):
            g.box((start+span*bays/2,0,z),(span*bays+.1,depth+.12,.07),paint('frame'))
        for i in range(bays*2+2):
            w = width/(bays*2+2)
            g.bar((left+w*(i+.5),-.08,2.43),(left+w*(i+.5),-.73,2.22),
                  w,.055,paint('trim' if i%2 else 'sign'))
    # it opens inward: the pin is on the inner face, so no corner swings into the wall
    t = .055
    hinge = joint(name+'_Hinge',root,(left+.165,(t-depth)/2,0))
    with part(name+'_Door',hinge) as g:
        w = door-.07
        g.box((w/2,-t/2,1.095),(w,t,2.17),paint('trim'))
        for z,h in ((.42,.61),(1.49,1.1)):
            g.panel(lambda x,z,d:(x,-t/2-d,z),w/2,z,w-.16,h,.045,.025,.055,paint('frame'),.015,paint('boards'))
        g.cylinder((w-.09,-t/2-.03,1),(w-.09,-t/2-.115,1),.033,paint('lid'))
    joint(name+'_Grip',hinge,(w-.09,-t/2-.115,1))
    return hinge


def stairs(parent,name,at,paint,rise=1,run=1.6,width=1,steps=6):
    if steps<2 or min(rise,run,width)<=0:
        raise ValueError("Invalid stair dimensions")
    with part(name,parent,at) as g:
        for i in range(steps):
            z = rise*(i+1)/steps
            g.box((0,run*(i+.5)/steps,z/2),(width,run/steps,z),paint('stone'),.008)
            for s in (-1,1):
                x = s*width*.47
                g.cylinder((x,run*i/steps,z),(x,run*i/steps,z+.85),.018,paint('frame'))
        for x in (-width*.47,width*.47):
            g.bar((x,0,rise/steps+.85),(x,run-run/steps,rise+.85),.055,.046,paint('boards'))


def cabinet(parent,name,at,paint,width=1.2,height=.9,depth=.46,drawers=3):
    if drawers<1 or min(width,depth)<.25 or height<.12*drawers+.1:
        raise ValueError("Cabinet too small")
    root = joint(name,parent,at)
    with part(name+'_Frame',root) as g:
        for x in (-width/2+.02,width/2-.02):
            g.box((x,0,height/2),(.04,depth,height),paint('shelf'))
        for z in (.025,height-.025):
            g.box((0,0,z),(width+.04,depth+.04,.05),paint('counter'))
        g.box((0,depth/2-.01,height/2),(width-.08,.02,height-.1),paint('shelf'))
    h = (height-.1)/drawers
    slides = []
    for i in range(drawers):
        slide = joint(f"{name}_Slide_{i}",root,(0,0,.05+(i+.5)*h))
        slide['travel'] = depth*.72
        slides.append(slide)
        with part(f"{name}_Tray_{i}",slide) as g:
            g.box((0,-depth/2,0),(width-.09,.038,h-.01),paint('boards'))
            g.box((0,-.01,-h/2+.026),(width-.1,depth-.06,.02),paint('shelf'))
            for x in (-width/2+.064,width/2-.064):
                g.box((x,0,0),(.022,depth-.08,h-.05),paint('shelf'))
            g.box((0,depth/2-.04,0),(width-.14,.02,h-.05),paint('shelf'))
            g.box((0,-depth/2-.04,0),(.14,.05,.028),paint('lid'))
    return slides


def chassis(parent,name,at,paint,wheelbase=2.3,track=1.5,radius=.36,steer=.3):
    """The deck is narrow enough for the wheels to turn up to steer radians."""
    if radius<=0 or min(wheelbase,track)<3*radius or not 0<=steer<=.6:
        raise ValueError("Wheel clearance")
    base = joint(name,parent,at)
    gap = radius*(sin(steer)+.33*cos(steer)+.02)
    with part(name+'_Deck',base) as g:
        g.box((0,0,radius*1.35),(track-2*gap,wheelbase+radius*2,.24),paint('trim'))
    wheels = []
    for end in (-1,1):
        for side in (-1,1):
            tag = name+('_Front' if end<0 else '_Rear')+('_L' if side<0 else '_R')
            pivot = joint(tag+'_Steer',base,(side*track/2,end*wheelbase/2,radius))
            roll = joint(tag+'_Roll',pivot)
            roll['radius_m'] = radius
            wheels.append((pivot,roll))
            with part(tag+'_Wheel',roll,smooth_angle=.4) as g:
                for r,d,surface in [(1,.29,'frame'),(.61,.3,'lid'),(.25,.33,'trim')]:
                    g.cylinder((-radius*d,0,0),(radius*d,0,0),r*radius,paint(surface),32)
                for k in (-1,1):
                    g.box((side*.31*radius,0,k*.4*radius),(.04*radius,.09*radius,.3*radius),paint('frame'))
    return wheels


def shop(parent,name,at,paint,width=5,depth=2.8,height=3,bays=2,door=1,pitch=.32):
    """Raised floor, open storefront, side gables and two pitched roof planes."""
    if depth < 1 or not .1 <= pitch <= 1:
        raise ValueError("Invalid depth or rise per metre")
    root = joint(name,parent,at)
    hinge = facade(root,name+'_Front',(0,0,0),paint,width,height,bays,door)
    ridge = height+depth*pitch/2
    with part(name+'_Shell',root) as g:
        g.box((0,depth/2,-.08),(width,depth,.16),paint('floor'),.01)
        g.box((0,depth-.08,height/2),(width,.16,height),paint('wall'),.01)
        for side in (-1,1):
            x = side*(width/2-.08)
            g.prism([(0,0),(depth,0),(depth,height),(depth/2,ridge),(0,height)],
                    lambda y,z,d:(x+d,y,z),-.08,.08,paint('wall'))
            y = depth/2 + side*(depth/2+.18)
            g.bar((0,y,height-.18*pitch+.055),(0,depth/2,ridge+.055),
                  width+.36,.11,paint('frame'))
            g.box((0,y,height-.18*pitch),(width+.4,.09,.16),paint('boards'),.012)
        g.cylinder((-width/2-.2,depth/2,ridge+.09),(width/2+.2,depth/2,ridge+.09),.08,paint('trim'))
    return hinge
