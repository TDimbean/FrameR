"""Persistent scene settings and the 3D View sidebar panel."""

import os

import bpy

from . import framing, render, subject


AXIS_ITEMS = (
    ("POS_X", "+X", "Positive X"), ("NEG_X", "-X", "Negative X"),
    ("POS_Y", "+Y", "Positive Y"), ("NEG_Y", "-Y", "Negative Y"),
    ("POS_Z", "+Z", "Positive Z"), ("NEG_Z", "-Z", "Negative Z"),
)


class FrameRSettings(bpy.types.PropertyGroup):
    subject_mode: bpy.props.EnumProperty(
        name="Subject", items=(("ACTIVE", "Active Object", "Use selected mesh or armature"),
                               ("COLLECTION", "Collection", "Use all meshes in the chosen collection")),
        default="ACTIVE"
    )
    subject_collection: bpy.props.PointerProperty(name="Collection", type=bpy.types.Collection)
    pose_mode: bpy.props.EnumProperty(name="Pose", items=(("CURRENT", "Current", "Evaluated current pose"),
                                                          ("REST", "Rest", "Armature rest position")), default="CURRENT")
    appearance: bpy.props.EnumProperty(name="Appearance", items=(("ORIGINAL", "Original", "Keep original materials"),
                                                                   ("CLAY", "Clay", "Neutral matte material"),
                                                                   ("LIMB", "Limb Contrast", "Colors from assigned vertex groups")), default="ORIGINAL")
    limb_groups: bpy.props.StringProperty(name="Vertex Groups", description="Comma-separated user-assigned region vertex groups")
    front_axis: bpy.props.EnumProperty(name="Front", items=AXIS_ITEMS, default="NEG_Y")
    up_axis: bpy.props.EnumProperty(name="Up", items=AXIS_ITEMS, default="POS_Z")
    projection: bpy.props.EnumProperty(name="Projection", items=(("PERSP", "Perspective", "70 mm perspective"),
                                                                   ("ORTHO", "Orthographic", "Parallel projection")), default="PERSP")
    elevation: bpy.props.FloatProperty(name="Elevation (degrees)", default=0.0, min=-80.0, max=80.0, description="Elevation in degrees for non-top views")
    custom_azimuth: bpy.props.FloatProperty(name="Custom Azimuth", default=0.0, min=-180.0, max=180.0, description="Custom view azimuth in degrees")
    padding: bpy.props.FloatProperty(name="Extra Padding", default=0.0, min=0.0, max=2.0, description="Additional space beyond the 85% safe frame")
    resolution: bpy.props.EnumProperty(name="Resolution", items=(("HD", "1280 x 720", "Landscape"),
                                                                   ("DRAFT", "854 x 480", "Draft"),
                                                                   ("PORTRAIT", "720 x 1280", "Portrait"),
                                                                   ("SQUARE", "1024 x 1024", "Square"),
                                                                   ("CUSTOM", "Custom", "Custom dimensions")), default="HD")
    custom_width: bpy.props.IntProperty(name="Width", default=1280, min=64, max=16384)
    custom_height: bpy.props.IntProperty(name="Height", default=720, min=64, max=16384)
    output_dir: bpy.props.StringProperty(name="Output Folder", subtype="DIR_PATH", default="//framer_output")
    filename_prefix: bpy.props.StringProperty(name="Filename Prefix", description="Blank uses the subject name")
    selected_view: bpy.props.EnumProperty(name="Selected View", items=[(key, label, label) for key, label, _, _ in framing.VIEWS], default="front")
    progress_done: bpy.props.IntProperty(name="Done", default=0)
    progress_total: bpy.props.IntProperty(name="Total", default=0)
    status: bpy.props.StringProperty(name="Status", default="Ready")


for _key, _label, _angle, _top in framing.VIEWS:
    FrameRSettings.__annotations__[f"view_{_key}"] = bpy.props.BoolProperty(
        name=_label, default=_key in {"front", "front_3q", "side"}
    )


class FRAMER_OT_open_folder(bpy.types.Operator):
    bl_idname = "framer.open_folder"
    bl_label = "Open Output Folder"

    def execute(self, context):
        path = bpy.path.abspath(context.scene.framer_settings.output_dir)
        if not os.path.isdir(path):
            self.report({"ERROR"}, "Output folder does not exist yet.")
            return {"CANCELLED"}
        bpy.ops.wm.path_open(filepath=path)
        return {"FINISHED"}


class FRAMER_PT_panel(bpy.types.Panel):
    bl_label = "FrameR"
    bl_idname = "FRAMER_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FrameR"

    def draw(self, context):
        layout = self.layout
        form = layout.column()
        form.enabled = render.ACTIVE is None
        settings = context.scene.framer_settings
        form.prop(settings, "subject_mode")
        if settings.subject_mode == "COLLECTION":
            form.prop(settings, "subject_collection")
        try:
            meshes, rigs, label = subject.resolve(context, settings)
            form.label(text=f"{label}: {len(meshes)} mesh(es), {len(rigs)} rig(s)", icon="OUTLINER_OB_MESH")
        except subject.SubjectError as exc:
            form.label(text=str(exc), icon="ERROR")

        box = form.box()
        box.label(text="Pose and appearance")
        box.prop(settings, "pose_mode")
        box.prop(settings, "appearance")
        if settings.appearance == "LIMB":
            box.prop(settings, "limb_groups")

        box = form.box()
        box.label(text="Camera")
        row = box.row(align=True)
        row.prop(settings, "front_axis")
        row.prop(settings, "up_axis")
        box.prop(settings, "projection")
        box.prop(settings, "elevation")
        box.prop(settings, "padding")
        box.label(text="Views")
        grid = box.grid_flow(columns=2, align=True)
        for key, _, _, _ in framing.VIEWS:
            grid.prop(settings, f"view_{key}")
        if settings.view_custom:
            box.prop(settings, "custom_azimuth")

        box = form.box()
        box.label(text="Output")
        box.prop(settings, "resolution")
        if settings.resolution == "CUSTOM":
            row = box.row(align=True)
            row.prop(settings, "custom_width")
            row.prop(settings, "custom_height")
        box.prop(settings, "output_dir")
        box.prop(settings, "filename_prefix")
        box.prop(settings, "selected_view")
        row = form.row(align=True)
        operator = row.operator("framer.render", text="Preview")
        operator.mode = "PREVIEW"
        operator = row.operator("framer.render", text="Render Selected View")
        operator.mode = "SELECTED"
        operator = form.operator("framer.render", text="Render All Views", icon="RENDER_STILL")
        operator.mode = "ALL"
        form.operator("framer.open_folder", icon="FILE_FOLDER")
        if render.ACTIVE:
            layout.operator("framer.cancel", icon="CANCEL")
        layout.label(text=settings.status)
        if settings.progress_total:
            layout.label(text=f"{settings.progress_done}/{settings.progress_total} views processed")


CLASSES = (FrameRSettings, render.FRAMER_OT_render, render.FRAMER_OT_cancel,
           FRAMER_OT_open_folder, FRAMER_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.framer_settings = bpy.props.PointerProperty(type=FrameRSettings)


def unregister():
    if render.ACTIVE:
        render.ACTIVE.cancel_requested = True
        raise RuntimeError("Wait for the active FrameR render to finish before disabling the extension.")
    del bpy.types.Scene.framer_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
