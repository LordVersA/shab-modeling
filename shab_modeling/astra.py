"""Adapted from astra-pickup-truck.py. Source record: PROVENANCE.md."""
import bpy
import bmesh
from math import sin, cos, pi, radians
from mathutils import Vector
from .shape import EDGE


def linear_channel(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def material(name, color, metallic=0.0, roughness=0.4, coat=0.0, emission=0.0):
    color = color.lstrip("#")
    rgba = tuple(linear_channel(int(color[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba
    mat.metallic = metallic
    mat.roughness = roughness
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        if shader.inputs.get("Coat Weight") is not None:
            shader.inputs["Coat Weight"].default_value = coat
        if shader.inputs.get("Coat Roughness") is not None:
            shader.inputs["Coat Roughness"].default_value = 0.23
        if emission:
            if shader.inputs.get("Emission Color") is not None:
                shader.inputs["Emission Color"].default_value = rgba
            if shader.inputs.get("Emission Strength") is not None:
                shader.inputs["Emission Strength"].default_value = emission
    return mat


class Geometry:
    def __init__(self, bevel_segments=2):
        if not 1 <= bevel_segments <= 8:
            raise ValueError("Expected 1 to 8 bevel segments")
        self.bevel_segments = bevel_segments
        self.work = bmesh.new()
        self.slots = []

    def mat_index(self, mat):
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)


    def solid(self, vertices, faces, mats, bevel=0.0):
        verts = [self.work.verts.new(tuple(p)) for p in vertices]
        made = []
        multiple = isinstance(mats, (list, tuple))
        for i, indices in enumerate(faces):
            face = self.work.faces.new([verts[j] for j in indices])
            face.material_index = self.mat_index(mats[i] if multiple else mats)
            face.smooth = False
            made.append(face)
        if bevel > 0:
            bmesh.ops.recalc_face_normals(self.work, faces=made)
            edges = list({e for f in made for e in f.edges})
            bmesh.ops.bevel(
                self.work,
                geom=edges,
                offset=bevel,
                segments=self.bevel_segments,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
                material=made[0].material_index,
            )


    def loft(self, sections, mats, caps=None, closed=False):
        if len(sections) < (3 if closed else 2) or len(sections[0]) < 3 or any(len(r) != len(sections[0]) for r in sections):
            raise ValueError("Loft requires matching rings of at least three points")
        n = len(sections[0])
        count = len(sections)
        verts = [p for section in sections for p in section]
        faces = []
        finishes = []
        multi = isinstance(mats, (list, tuple))
        for i in range(count if closed else count - 1):
            ni = (i + 1) % count
            for j in range(n):
                k = (j + 1) % n
                faces.append((i * n + j, i * n + k, ni * n + k, ni * n + j))
                finishes.append(mats[j] if multi else mats)
        if not closed:
            capmat = caps if caps is not None else (mats[0] if multi else mats)
            if isinstance(capmat, (tuple, list)):
                c0, c1 = capmat
            else:
                c0 = c1 = capmat
            faces.append(tuple(reversed(range(n))))
            faces.append(tuple((count - 1) * n + j for j in range(n)))
            finishes.extend((c0, c1))
        self.solid(verts, faces, finishes)


    def box(self, center, size, mat, bevel=None):
        """bevel: the house edge cut unless given; 0 for pieces that must join flush."""
        if bevel is None: bevel = EDGE*min(size)
        if min(size) <= 0: raise ValueError("Box dimensions must be positive")
        x, y, z = center
        a, b, c = (v * 0.5 for v in size)
        verts = [
            (x - a, y - b, z - c),
            (x + a, y - b, z - c),
            (x + a, y + b, z - c),
            (x - a, y + b, z - c),
            (x - a, y - b, z + c),
            (x + a, y - b, z + c),
            (x + a, y + b, z + c),
            (x - a, y + b, z + c),
        ]
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5),
            (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        self.solid(verts, faces, mat, min(bevel, a * 0.95, b * 0.95, c * 0.95))


    def basis(self, a, b):
        if Vector(a) == Vector(b): raise ValueError("Endpoints coincide")
        direction = (Vector(b) - Vector(a)).normalized()
        ref = Vector((0, 0, 1)) if abs(direction.z) < 0.93 else Vector((0, 1, 0))
        u = direction.cross(ref).normalized()
        v = direction.cross(u).normalized()
        return u, v


    def bar(self, a, b, width, height, mat, bevel=None):
        u, v = self.basis(a, b)
        u *= width * 0.5
        v *= height * 0.5
        verts = [q for p in (Vector(a), Vector(b)) for q in (p - u - v, p + u - v, p + u + v, p - u + v)]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(j, (j + 1) % 4, (j + 1) % 4 + 4, j + 4) for j in range(4)]
        self.solid(verts, faces, mat, EDGE * min(width, height) if bevel is None else bevel)


    def cylinder(self, a, b, radius, mat, segments=12, radius_end=None):
        if radius_end is None:
            radius_end = radius
        if min(radius, radius_end) <= 0 or segments < 3: raise ValueError("Invalid cylinder")
        u, v = self.basis(a, b)
        sections = []
        for center, r in ((Vector(a), radius), (Vector(b), radius_end)):
            sections.append([
                center + r * (u * cos(2 * pi * i / segments) + v * sin(2 * pi * i / segments))
                for i in range(segments)
            ])
        self.loft(sections, mat)


    def rect(self, cx, cy, w, h, cut=0.0):
        a = w * 0.5
        b = h * 0.5
        c = min(cut, a * 0.94, b * 0.94)
        if c <= 0:
            return [
                (cx - a, cy - b), (cx + a, cy - b),
                (cx + a, cy + b), (cx - a, cy + b),
            ]
        return [
            (cx - a + c, cy - b), (cx + a - c, cy - b),
            (cx + a, cy - b + c), (cx + a, cy + b - c),
            (cx + a - c, cy + b), (cx - a + c, cy + b),
            (cx - a, cy + b - c), (cx - a, cy - b + c),
        ]


    def prism(self, poly, mapping, d0, d1, mat):
        self.loft([[mapping(u, v, d) for u, v in poly] for d in (d0, d1)], mat)


    def inset(self, poly, amount):
        result = []
        for i, p in enumerate(poly):
            a = Vector(poly[i - 1])
            b = Vector(p)
            c = Vector(poly[(i + 1) % len(poly)])
            u = (b - a).normalized()
            v = (c - b).normalized()
            n1 = Vector((-u.y, u.x))
            n2 = Vector((-v.y, v.x))
            q = b + (n1 + n2) * (amount / max(0.02, 1.0 + n1.dot(n2)))
            result.append((q.x, q.y))
        return result


    def panel(self, mapping, u, v, width, height, cut, d0, d1, mat, bevel=0.0, face=None):
        outline = self.rect(u, v, width, height, cut)
        sections = [[mapping(a, b, d0) for a, b in outline]]
        if bevel > 0:
            b = min(bevel, (d1 - d0) * 0.85, width * 0.18, height * 0.18)
            sections.append([mapping(a, c, d1 - b) for a, c in outline])
            sections.append([mapping(a, c, d1) for a, c in self.inset(outline, b)])
        else:
            sections.append([mapping(a, b, d1) for a, b in outline])
        self.loft(sections, mat, (mat, face if face is not None else mat))
