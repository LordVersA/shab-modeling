"""Follow-through, baked to one key per frame. Fixed steps and no randomness: the same recipe gives the same motion."""
from math import pi, sin
import bpy

STEPS = 16     # per frame
REST = 15      # frames in which the last of a swing dies down


def _bake(node, channel, values):
    for frame, value in values:
        setattr(node, channel, value)
        node.keyframe_insert(data_path=channel, frame=frame)


def glide(node, channel, to, start, end, *, back=0, stiff=14, damp=.55):
    """Move with weight from the present value to `to`: a heavy thing on a spring behind an eased target, so it lags, overshoots and settles.
    back: share of the way it first goes the other way. stiff: 8 heavy, 25 light. damp: 1 no overshoot, .3 wobbly."""
    scene = bpy.context.scene
    if not scene.frame_start <= start < end <= scene.frame_end:
        raise ValueError("Motion outside the scene range")
    a = tuple(getattr(node, channel))
    dt = 1/scene.render.fps/STEPS
    x, v, out = 0, 0, []
    for f in range(scene.frame_start, scene.frame_end+1):
        out.append((f, tuple(p+(q-p)*x for p, q in zip(a, to))))
        for i in range(STEPS):
            u = min(1, max(0, (f+i/STEPS-start)/(end-start)))
            target = u*u*(3-2*u) - (back*sin(pi*u/.3) if u < .3 else 0)
            v += (stiff*stiff*(target-x) - 2*damp*stiff*v)*dt
            x += v*dt
    if abs(x-1) > .02:
        raise ValueError(f"{node.name}: not at rest at the last frame, give it more frames or more damping")
    _bake(node, channel, out)


def dangle(node, *, length, limits=(-1.2, 1.2), gain=1, damp=1.6, bounce=.35):
    """A thing that hangs from its pin (local -Z) and swings around local X because the parent moves. Call it after the parent has its keys.
    length: pin to centre of weight, metres. limits: angles where it hits something. gain: more than 1 exaggerates."""
    scene = bpy.context.scene
    fps = scene.render.fps
    frames = range(scene.frame_start, scene.frame_end+1)
    if not limits[0] <= 0 <= limits[1]:
        raise ValueError("It must be free to hang straight down")
    place = []
    for f in frames:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        m = node.matrix_world.copy()
        place.append((m.translation, (node.parent.matrix_world if node.parent else m).to_3x3().normalized()))
    push = []
    for i, (p, turn) in enumerate(place):
        before, after = place[max(i-1, 0)][0], place[min(i+1, len(place)-1)][0]
        push.append(-(turn.transposed() @ (before+after-2*p)).y*fps*fps*gain)
    dt = 1/fps/STEPS
    x, v, out = 0, 0, []
    for i, f in enumerate(frames):
        left = min(1, (frames[-1]-f)/REST)     # the clip is held after its last frame: be still by then
        out.append((f, (x*left*left*(3-2*left), 0, 0)))
        for k in range(STEPS):
            y = push[i]+(push[min(i+1, len(push)-1)]-push[i])*k/STEPS
            # gravity and the push, along the way the weight can move (small enough angles for the pin's own tilt not to matter)
            v += ((y*(1-x*x/2)-9.81*sin(x))/length-damp*v)*dt
            x += v*dt
            if not limits[0] <= x <= limits[1]:
                x = min(max(x, limits[0]), limits[1])
                v *= -bounce
    scene.frame_set(scene.frame_start)
    _bake(node, 'rotation_euler', out)
    return max(abs(value[0]) for _, value in out)
