# FrameR

FrameR is a Blender 5.3 add-on that renders isolated reference images of an existing mesh character or creature. It creates a private render scene, copies the subject into it, frames each view from evaluated geometry, and saves separate RGB PNGs with a JSON manifest. It uses Blender's EEVEE renderer and has no external dependencies.

## Install

In Blender 5.3, open **Edit → Preferences → Get Extensions → Install from Disk**, choose `framer-0.1.0.zip`, and enable FrameR. The prepared ZIP has `blender_manifest.toml` and `__init__.py` at its root. You can also archive the `framer-addon` folder directly; it contains only extension files.

## Use

1. Select a mesh or armature in the 3D View, or set **Subject → Collection** and choose a collection. The panel shows the resolved mesh and rig count.
2. Set front and up axes to match the model. Defaults are front −Y and up +Z. These are world directions.
3. Choose pose, appearance, views, resolution, and output folder. The default enabled views are front, front three-quarter, and side. Each view is fitted independently to the evaluated full-body bounds.
4. Choose **Preview**, **Render Selected View**, or **Render All Views** in the **FrameR** sidebar tab. Preview renders to Blender's Render Result without writing a file.
5. Use **Open Output Folder** to inspect PNGs and the manifest. Repeated renders get a numbered prefix, so existing files are not overwritten.

For **Limb Contrast**, create vertex groups for the regions you want to distinguish, then enter their names separated by commas. FrameR assigns a palette color to each named group and colors each polygon by its strongest summed group weight. This does not infer anatomy from rig names. Polygons crossing two groups receive one color.

The **Cancel FrameR Batch** button stops after the current view. Pressing Esc while Blender renders also requests cancellation of the current render. Completed PNGs are kept and listed in a manifest with `status: "cancelled"` or `"partial"`.

## Output and scene safety

FrameR writes one PNG per view and `<prefix>_manifest.json` to the chosen folder. The manifest contains the subject label, frame, pose, appearance, resolution, projection, orientation, camera angles, successful outputs, and failures. Temporary scenes, copied objects, cameras, lights, materials, and data are removed after the operation. FrameR does not change the original objects, selection, active camera, source frame, or source render settings.

Mesh objects linked to the active rig are included automatically. Collection mode includes its meshes and any rigs they depend on. Geometry must evaluate to a mesh; non-mesh accessories and external objects referenced by modifiers may need to be converted or included in the subject. Material appearance can depend on external textures already linked in the `.blend` file.

## Validation

Static checks were run without installing Blender. A live Blender 5.3 render remains necessary to verify the visual acceptance criteria. In Blender, check a posed humanoid, an asymmetric creature, a long-tailed quadruped, and an unrigged mesh at landscape, portrait, and square resolutions. Also check off-origin and transformed subjects, orientation overrides, clay and original appearances, reruns, cancellation, and scene preservation. Inspect the edges of every PNG for clipped extremities and compare the source scene before and after rendering.
