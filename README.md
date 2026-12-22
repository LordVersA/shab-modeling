# Shab Modeling

[![Models made with it](https://img.shields.io/badge/see_the_models-in_3D-d9a94e)](https://lordversa.github.io/shab-models/)
[![Blender 5.3](https://img.shields.io/badge/Blender-5.3-256461?logo=blender&logoColor=white)](https://www.blender.org)
[![Language: Python](https://img.shields.io/badge/Python-recipes-256461?logo=python&logoColor=white)](examples)
[![Exports GLB](https://img.shields.io/badge/exports-GLB-256461)](https://www.khronos.org/gltf/)
[![License: MIT](https://img.shields.io/github/license/LordVersA/shab-modeling?color=174543)](LICENSE)

Make animated 3D models from Python code in Blender, and export them as GLB for three.js, Godot and Unity. A model is one short recipe: it shapes the parts, hangs them on real pins, bakes motion with weight and cloth, and fails the build if a piece floats or parts start to clip in any frame.

**[See the models made with it, in 3D](https://lordversa.github.io/shab-models/)**, or download them from [Shab Models](https://github.com/LordVersA/shab-models), the free library of finished models.

![A door and a cupboard, each built and animated by one Blender Python recipe](docs/preview.jpg)

## What it does

- **Props, furniture, vehicles and modular sets** from boxes, bars, lathes, lofts and ready parts such as plank doors, knockers and hinges.
- **Motion with weight:** doors that overshoot and settle, knockers that swing because the door moved, curtains in the wind.
- **Checks in every frame:** parts that pass through each other, pieces that hang in the air, surfaces that flicker.
- **Skeletons and faces:** skinned bodies, blinks and smiles in the same clip.
- **Standard pictures:** one studio for every model, so a library looks like one library.

Tested with Blender 5.3.0. The core runs offline. Optional integrations require a one-time download. See [source and rights](PROVENANCE.md).

## Build

Run from this directory. Use trusted Python recipes only. The runner starts an empty background scene. Each destination must be new.

```sh
blender -b --factory-startup --python-exit-code 1 -P build.py -- examples/chest.py out/new-chest
blender -b --factory-startup --python-exit-code 1 -P build.py -- examples/jar.py out/new-jar
blender -b --factory-startup --python-exit-code 1 -P test_geometry.py
./check.sh out/fresh-run
```

check.sh uses a fresh directory, rebuilds every demo, imports the resulting GLBs and renders previews. To check an earlier run without rendering, use `blender -b --factory-startup --python-exit-code 1 -P verify.py -- --root out/fresh-run`. Preview rendering replaces only the named preview PNGs. The GLB is the runtime asset. source.blend is the editable scene. report.json lists dimensions at the first pose in Blender XYZ metres, parents, mesh and material counts, triangles and file size.

## One command for a new model

```sh
./make.sh old_door
```

Builds `examples/old_door.py` into `out/make/old_door/<time>/`, and checks the GLB. A name that is not in `examples/` is looked up in a checkout of [Shab Models](https://github.com/LordVersA/shab-models) beside this folder: finished models keep their recipes there, and this repository only has the few that show or test the toolkit. The contact sheets come from a three.js review stage that is not part of this repository (`../3d/future/review/review.mjs`); without it make.sh stops after the checks. With it: `review/looks.jpg` has the three looks, whole and close, and grey at phone size; `review/form.jpg` has front, side, back, scale, motion and outline; `review/motion.mp4` plays the model's own motion, whole and close. An empty called `Closeup` sets the close shot, with an optional `hh` property for half the height shown in metres.

`hero.py` takes the standard picture, 2048 x 2048, in a studio that is the same for every model. It needs only Blender and ffmpeg, and a model without motion also gets a turntable video:

```sh
blender -b --factory-startup --python-exit-code 1 -P hero.py -- model.glb folder
```

To publish a finished model, add it to [Shab Models](https://github.com/LordVersA/shab-models): its [rules](https://github.com/LordVersA/shab-models/blob/main/RULES.md) say what each folder holds.

## Create a model

Create a recipe with a build(directory) function. Define one named root at the ground contact. Z is up and the examples face negative Y. GLB export converts to Y up. Use local coordinates and real dimensions. This example makes a swing door with its origin on the hinge line.

```python
from math import radians
from shab_modeling import joint, part, material, animate, export

def build(directory):
    root = joint("DoorAssembly")
    hinge = joint("Hinge", root, (-.45,0,0))
    paint = material("Teal", "#378681", roughness=.42)
    with part("Leaf", hinge) as g:
        g.box((.45,0,1), (.9,.045,2), paint, .008)
    joint("HandleAnchor", hinge, (.82,-.05,1))
    animate(hinge, "rotation_euler", [(0,(0,0,0)), (60,(0,0,radians(88)))])
    export(root, directory, animated=True)
```

## Geometry and finish

- Use one part per rigid assembly. Each context batches disconnected solids and reuses material slots. This does not boolean-union overlapping solids. Each material can still cost a draw call.
- g.box(center,size,mat,bevel=None), g.bar(a,b,width,height,mat,bevel=None) and g.cylinder(a,b,radius,mat,segments=12,radius_end=None) cover basic forms and tapered rods. Without a bevel both take the house edge cut from `shab_modeling/shape.py`; pass 0 for pieces that join flush. Use segments on part for bevel resolution. Choose small radii relative to thickness.
- g.solid(vertices,faces,mats,bevel=0) accepts indexed faces and a single finish or one per face. g.loft(sections,mats,caps=None,closed=False) connects equal-length rings in corresponding order. For closed loops omit the duplicate last ring. Use lathe(g,profile,mat,sides) for bottles and turned shapes.
- g.rect, g.inset, g.prism and g.panel construct trim and recessed details. Use simple convex outlines and conservative inset distances. Mapping functions convert (u,v,depth) to local XYZ. See test_geometry.py.
- Default shading is faceted. Set smooth_angle in radians on part for rounded forms. Faces across sharper edges stay split. Use a silhouette test before increasing tessellation.
- material(name,hex,metallic,roughness,coat,emission) uses sRGB hex. Share material instances across parts. texture(mat,color=path,roughness=path,normal=path) packs images. Use sRGB albedo, linear roughness and tangent-space OpenGL normal maps. Use white base for unmodified image color. Exporters can repack channels. Inspect the exported GLB.
- Smart UV islands are packed per mesh, with a fractional margin of .008. Separate parts may share UV space until packed with finish.atlas. For lettering, grain or unique baking, pass unwrap=False, then author UVs on bpy.data.objects[name].data before export. Check seams with a checker, align grain and keep consistent texel density. Export rejects absent, nonfinite or collapsed UV triangles. It does not detect island overlaps or stretch.

## Motion and delivery

Use joints at real rotation centers. Nest wheel spin under steering, or grip anchors under a moving handle. Named empties survive the tested Blender round trip. Names with spaces or any of `[].:/` are rejected because three.js rewrites them on load. Kit parts are named like `Cart_Front_L_Roll`. At 30 fps frames 0 through 60 span two seconds. Set the scene range explicitly for other durations. animate accepts location, rotation_euler in radians or scale. Check extremes, intermediate clearance and loop closure. To drive movement entirely from Three.js, omit keyframes and export static hierarchy. Verify node names after any downstream optimizer.

Author to the budget. The default is 50,000 triangles, matching Shab's target. Use much less for repeated props. Geometry checks cover closed edges, small faces and degenerate triangles. Apply modifiers first except for a live armature inside the export hierarchy. Export does not simplify or discard detail silently. Inspect the report, material count, silhouette, UVs and shadows from the intended camera. Review in the target renderer before accepting an asset.

## Production style and components

The bundled styles.json contains Shab's three sets of surface colors, roughness and linear brightness multipliers. Refresh from the trusted production module with `node sync-style.mjs ../3d/future/style.js`. Blender builds use the snapshot and do not require Node. No production files are written. Runtime lighting, fog and grading remain in the renderer.

See examples/block.py. Create one paint function per look with `finishes("street_night")`, `finishes("shop_night")` or `finishes("room_morning")`. Share it across builders. Every builder accepts parent, unique name, local position and paint first.

| Builder | Controls | Animation |
|---|---|---|
| facade | Width, height, bay count, doorway width, wall thickness | Returns the hinge with grip child |
| shop | Facade plus depth and roof pitch, measured as rise per metre | Returns the entrance hinge |
| stairs | Total rise, run, width, step count | Static mesh with handrails |
| cabinet | Width, height, depth, drawer count | Slide objects with travel in metres along negative Y |
| chassis | Wheelbase, track, radius and steer, the largest steering angle the deck clears (.3 rad by default) | Front then rear pairs of steering and roll nodes. Steer around Z and roll around X |

The cart demo exercises joints in place. For travel, key the chassis parent and derive wheel rotation from signed distance divided by radius. Use intermediate keys for full turns. verify.py looks at every frame, skins included, and fails if parts start to cross or parts that touch at rest press more than 3 mm deeper. It also checks the first pose: a piece of a part that touches nothing fails. With --model it lists whole parts that touch nothing (LOOSE), two materials in one plane (FLICKER), and what changed since the previous build of that recipe (CHANGED). Recipes add their own with `export(checks=[...])`: see `shab_modeling/checks.py`. `shab_modeling/motion.py` bakes follow-through, `shab_modeling/cloth.py` hanging cloth. `shab_modeling/parts.py` holds finished pieces: plank leaves, knockers, pulls, strap hinges, studs, pipes, pressed panels. `shab_modeling/paint.py` paints worn surfaces as pictures for realistic models, and `shab_modeling/brick.py` has yellow brick, mortar and cement. Test clearances when changing dimensions. These are building blocks, not a collision solver.

## Deformation and facial controls

See examples/puppet.py. Supply skeleton() with ordered bone names, parent names and head/tail coordinates. bind() computes up to four normalized rest-space influences by distance to bone segments. Restrict bones per garment, rigid head or accessory to avoid weighting nearby unrelated parts. Higher softness broadens transitions. The example uses a three-bone spine and combines bone rotations with Blink and Smile shape keys in one clip. expression() accepts a local vertex offset function so each topology can have custom visemes, brows and eyelids.

This approach requires authored bone placement, suitable edge loops and weight inspection for human joints. It does not infer a skeleton from arbitrary characters. Avoid remeshing after making shapes. Deformers remain live during GLB export. Bounds in report.json describe the starting pose.

## Textures and level of detail

See examples/atlas.py. Pass unique meshes to atlas() for a second shared UV layer with area normalization, rotation and pixel padding. bake_color() already calls atlas(). It uses Cycles diffuse color on nonmetallic Principled surfaces, packs an sRGB image and assigns it via the Atlas UV layer on copied materials. Keep the primary UVs for other maps. The example also writes albedo.png. Check seams and mip bleed on small islands. Metallic, normal and roughness baking are outside this helper.

Call lods() after the base export. Each ratio starts from the original rigid meshes. The function restores originals and creates separate lod1 and lod2 directories. No runtime switching is installed. Small meshes below 80 triangles stay intact. Decimation can change seams, roundness and thin features. Inspect all distances and keep the high version for closeups. Skinned, shape-keyed and modifier-bearing meshes are rejected rather than losing rig data.

## Optional upstream integrations

Run from shab-modeling on macOS with Git, Git LFS, uv and Blender 5.3 on PATH. The core stays independent. Install all extras with `./setup-extras.sh` or name just one of `xatlas`, `blenderproc`, `unirig`. Installations stay in .deps. This installs the UniRig checkout and examples, not CUDA or checkpoints. See PROVENANCE.md for revisions. All commands below require fresh output directories. test_extras.py needs the outputs of the xatlas, BlenderProc and UniRig commands below, at the paths shown.

### xatlas

```sh
SHAB_UV=xatlas blender -b --factory-startup --python-exit-code 1 -P build.py -- examples/atlas.py out/native
SHAB_UV=xatlas ./check.sh out/another-run
```

In a recipe, pass backend="xatlas" to finish.atlas or finish.bake_color. The original Blender path remains the default. The native extension must match Blender's Python ABI (3.13 here). xatlas triangulates the selected base meshes before packing, retains UV0 for source images and writes per-corner coordinates to Atlas. Run before shape keys, skinning or modifiers on unique meshes. The packer treats resolution as a target. Check the final bake for thin-island bleed.

### BlenderProc

```sh
.deps/proc/bin/python proc_views.py out/native/asset.glb out/proc-cpu --views 4
```

The pinned BlenderProc source runs with a separate bpy 4.2 environment. Use the specified interpreter. This renders static inspection views with Cycles CPU, two lights and an orbit derived from mesh bounds. cameras.json contains camera-to-world transforms in Blender coordinates and the intrinsic matrix in pixels. Use 1–32 views. This does not evaluate motion or replace Shab lighting. First import may take several minutes. On this Mac the Python bpy module required running outside the restricted sandbox.

### UniRig on the Mac

```sh
blender -b --factory-startup --python-exit-code 1 -P bind_fbx.py -- .deps/UniRig/examples/skeleton/giraffe.fbx out/giraffe
python3 test_extras.py
```

Use a skeleton-only FBX containing its aligned mesh. This route uses the supplied skeleton, Shab distance weights and an automatic UV layer if absent. It does not reconstruct missing materials or predict bones. The script re-imports the GLB and checks normalized weights. The test verifies both UV channels, distinct rendered views and the supplied giraffe rig. It mocks the GPU subprocesses only.

### UniRig prediction on a CUDA machine

Use the [upstream instructions](https://github.com/VAST-AI-Research/UniRig/tree/6793c6640ff01c8fb389f3993434124bb43d2933) to provision a separate Python 3.11 CUDA environment matching its PyTorch, spconv, torch-scatter, torch-cluster and flash-attn dependencies. Use their checkpoints and check the license for your use case. Run from this directory after activating that environment. No automatic uploads or remote services.

```sh
./setup-extras.sh unirig
python unirig.py .deps/UniRig/examples/giraffe.glb out/predicted --seed 42
```

Pass a self-contained unrigged GLB. Use --repo PATH for an existing upstream checkout. The activated environment must provide python and pip. Upstream extraction can install psutil and the model loader may download weights. The runner stages safe relative filenames, calls the original generate_skeleton.sh, generate_skin.sh and merge.sh, keeps both FBXs and checks for a weighted mesh in asset.glb. Inspect poses before production. Full neural inference has not been run on this Apple Silicon host.

## License

[MIT](LICENSE). Where the geometry builder came from, and the separate licenses of the optional tools: [PROVENANCE.md](PROVENANCE.md).
