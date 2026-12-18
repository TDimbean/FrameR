"""FrameR Blender extension."""

bl_info = {
    "name": "FrameR",
    "author": "TDimbean",
    "version": (0, 1, 0),
    "blender": (5, 3, 0),
    "location": "View3D > Sidebar > FrameR",
    "description": "Render isolated character reference images",
    "category": "Render",
}

from . import ui


def register():
    ui.register()


def unregister():
    ui.unregister()
