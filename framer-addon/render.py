"""Main-thread modal rendering, progress, cancellation, and cleanup."""

import os

import bpy

from . import export, framing, scene_setup, subject


ACTIVE = None


def resolution(settings):
    presets = {
        "HD": (1280, 720),
        "DRAFT": (854, 480),
        "PORTRAIT": (720, 1280),
        "SQUARE": (1024, 1024),
    }
    return presets.get(settings.resolution, (settings.custom_width, settings.custom_height))


class FRAMER_OT_render(bpy.types.Operator):
    bl_idname = "framer.render"
    bl_label = "Render FrameR Views"
    bl_description = "Render isolated reference views"
    bl_options = {"REGISTER"}

    mode: bpy.props.EnumProperty(items=(
        ("PREVIEW", "Preview", "Render one view to Blender's Render Result"),
        ("SELECTED", "Selected View", "Save the selected view"),
        ("ALL", "All Enabled Views", "Save all enabled views"),
    ))

    @classmethod
    def poll(cls, context):
        return context.window is not None and ACTIVE is None

    def execute(self, context):
        return self.invoke(context, None)

    def invoke(self, context, event):
        global ACTIVE
        settings = context.scene.framer_settings
        self.source_scene = context.scene
        self.settings = settings
        self.temporary = None
        self.timer = None
        self.completed = []
        self.failures = []
        self.index = 0
        self.running = False
        self.written = False
        self.render_done = False
        self.render_cancelled = False
        self.cancel_requested = False
        self.current_view = None
        self.paths = {}
        self.manifest_path = None
        try:
            meshes, rigs, self.label = subject.resolve(context, settings)
            self.front, self.up = framing.orientation(settings.front_axis, settings.up_axis)
            self.views = ([key for key, _, _, _ in framing.VIEWS if getattr(settings, f"view_{key}")]
                          if self.mode == "ALL" else [settings.selected_view])
            if not self.views:
                raise ValueError("Enable at least one camera view.")
            self.width, self.height = resolution(settings)
            if self.mode != "PREVIEW":
                self.folder = export.destination(settings.output_dir)
                prefix = export.safe_prefix(settings.filename_prefix or self.label)
                self.paths, self.manifest_path = export.allocate_paths(self.folder, prefix, self.views)
            self.temporary = scene_setup.TemporaryScene(
                self.source_scene, meshes, rigs, settings, self.width, self.height
            )
            copied_bounds = subject.evaluated_bounds(self.temporary.scene, self.temporary.meshes)
            self.bounds = copied_bounds
            self.frame = self.source_scene.frame_current
            settings.progress_total = len(self.views)
            settings.progress_done = 0
            settings.status = "Preparing render"
            bpy.app.handlers.render_write.append(self._on_write)
            bpy.app.handlers.render_complete.append(self._on_complete)
            bpy.app.handlers.render_cancel.append(self._on_cancel)
            self.timer = context.window_manager.event_timer_add(0.2, window=context.window)
            context.window_manager.modal_handler_add(self)
            ACTIVE = self
            return {"RUNNING_MODAL"}
        except Exception as exc:
            self._cleanup(context)
            settings.status = f"FrameR error: {exc}"
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}

    def _on_write(self, scene):
        if self.temporary and scene == self.temporary.scene:
            self.written = True

    def _on_complete(self, scene):
        if self.temporary and scene == self.temporary.scene:
            self.render_done = True

    def _on_cancel(self, scene):
        if self.temporary and scene == self.temporary.scene:
            self.render_cancelled = True

    def _start_view(self):
        view = self.views[self.index]
        self.current_view = view
        self.written = False
        self.render_done = False
        self.render_cancelled = False
        self.settings.status = f"Rendering {view} ({self.index + 1}/{len(self.views)})"
        azimuth, elevation = framing.view_angles(view, self.settings)
        center, viewdir, right, up, distance = framing.place_camera(
            self.temporary.camera, self.bounds, self.width, self.height,
            self.settings.padding, self.settings.projection, self.front, self.up,
            azimuth, elevation
        )
        self.temporary.place_lights(center, viewdir, right, up, distance, self.bounds)
        if self.mode == "PREVIEW":
            self.temporary.scene.render.filepath = ""
        else:
            path = self.paths[view]
            if os.path.exists(path):
                raise FileExistsError(f"Output appeared while rendering: {path}")
            self.temporary.scene.render.filepath = path
        self.running = True
        result = bpy.ops.render.render(
            "INVOKE_DEFAULT", scene=self.temporary.scene.name,
            write_still=self.mode != "PREVIEW"
        )
        if "CANCELLED" in result:
            self.render_cancelled = True
        elif "FINISHED" in result:
            self.render_done = True

    def _record_view(self):
        view = self.current_view
        self.running = False
        self.index += 1
        self.settings.progress_done = self.index
        if self.mode == "PREVIEW":
            return
        path = self.paths[view]
        if (self.written or self.render_done) and os.path.isfile(path) and os.path.getsize(path) > 0:
            azimuth, elevation = framing.view_angles(view, self.settings)
            self.completed.append({
                "view": view,
                "filename": os.path.basename(path),
                "azimuth_degrees": azimuth,
                "elevation_degrees": elevation,
            })
        else:
            if os.path.exists(path):
                os.remove(path)
            self.failures.append({"view": view, "error": "Render cancelled or PNG was not written"})

    def modal(self, context, event):
        if event.type == "ESC":
            self.cancel_requested = True
            self.settings.status = "Cancelling after current render"
            if self.running:
                return {"PASS_THROUGH"}
            return self._finish(context, cancelled=True)
        if event.type != "TIMER" or event.timer != self.timer:
            return {"PASS_THROUGH"}
        try:
            if self.running:
                if self.render_cancelled:
                    self._record_view()
                    self.cancel_requested = True
                elif self.render_done:
                    self._record_view()
            if self.cancel_requested:
                if not self.running:
                    return self._finish(context, cancelled=True)
                return {"RUNNING_MODAL"}
            if not self.running:
                if self.index >= len(self.views):
                    return self._finish(context, cancelled=False)
                try:
                    self._start_view()
                except Exception as exc:
                    self.running = False
                    self.failures.append({"view": self.views[self.index], "error": str(exc)})
                    self.index += 1
                    self.settings.progress_done = self.index
            return {"RUNNING_MODAL"}
        except Exception as exc:
            self.failures.append({"view": self.current_view or "setup", "error": str(exc)})
            return self._finish(context, cancelled=True)

    def _manifest(self, cancelled):
        return {
            "format_version": 1,
            "subject": self.label,
            "source_frame": self.frame,
            "pose": self.settings.pose_mode.lower(),
            "appearance": self.settings.appearance.lower(),
            "limb_groups": [s.strip() for s in self.settings.limb_groups.split(",") if s.strip()]
                if self.settings.appearance == "LIMB" else [],
            "resolution": {"width": self.width, "height": self.height},
            "projection": self.settings.projection.lower(),
            "orientation": {"front": self.settings.front_axis, "up": self.settings.up_axis},
            "padding": self.settings.padding,
            "status": "cancelled" if cancelled else "partial" if self.failures else "complete",
            "outputs": self.completed,
            "failures": self.failures,
        }

    def _finish(self, context, cancelled):
        global ACTIVE
        manifest_error = None
        if self.mode != "PREVIEW" and self.manifest_path:
            try:
                export.write_manifest(self.manifest_path, self._manifest(cancelled))
            except Exception as exc:
                manifest_error = str(exc)
                self.failures.append({"view": "manifest", "error": str(exc)})
        count = len(self.completed)
        total = len(self.views)
        if manifest_error:
            message = f"{count}/{total} PNGs saved; manifest failed: {manifest_error}"
        elif self.mode == "PREVIEW" and not cancelled and not self.failures:
            message = "Preview complete in Render Result"
        elif cancelled:
            message = f"Cancelled: {count}/{total} PNGs saved"
        elif self.failures:
            message = f"Partial: {count}/{total} PNGs saved; see manifest"
        else:
            message = f"Complete: {count}/{total} PNGs saved"
        self._cleanup(context)
        self.settings.status = message
        if cancelled or self.failures:
            self.report({"WARNING"}, message)
            return {"CANCELLED"}
        self.report({"INFO"}, message)
        return {"FINISHED"}

    def _cleanup(self, context):
        global ACTIVE
        for handler, callback in (
            (bpy.app.handlers.render_write, self._on_write),
            (bpy.app.handlers.render_complete, self._on_complete),
            (bpy.app.handlers.render_cancel, self._on_cancel),
        ):
            if callback in handler:
                handler.remove(callback)
        if self.timer:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        if self.temporary:
            self.temporary.close()
            self.temporary = None
        if ACTIVE is self:
            ACTIVE = None


class FRAMER_OT_cancel(bpy.types.Operator):
    bl_idname = "framer.cancel"
    bl_label = "Cancel FrameR Batch"

    @classmethod
    def poll(cls, context):
        return ACTIVE is not None

    def execute(self, context):
        ACTIVE.cancel_requested = True
        ACTIVE.settings.status = "Cancelling after current render"
        return {"FINISHED"}
