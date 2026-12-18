"""Private render scene, temporary resources, and appearance."""

import bpy


PALETTE = (
    (0.90, 0.30, 0.25, 1.0),
    (0.22, 0.51, 0.91, 1.0),
    (0.96, 0.72, 0.23, 1.0),
    (0.35, 0.75, 0.47, 1.0),
    (0.71, 0.39, 0.79, 1.0),
    (0.95, 0.49, 0.20, 1.0),
)


class TemporaryScene:
    def __init__(self, source_scene, meshes, rigs, settings, width, height):
        self.scene = bpy.data.scenes.new("FrameR Temporary")
        self.objects = []
        self.data = []
        self.materials = []
        self.world = None
        self.meshes = []
        self.lights = []
        self.camera = None
        try:
            self._build(source_scene, meshes, rigs, settings, width, height)
        except Exception:
            self.close()
            raise

    def _new_material(self, name, color):
        material = bpy.data.materials.new(name)
        self.materials.append(material)
        material.diffuse_color = color
        material.use_nodes = True
        node = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if node:
            node.inputs["Base Color"].default_value = color
            node.inputs["Roughness"].default_value = 0.82
        return material

    def _limb_contrast(self, obj, group_names):
        base = self._new_material("FrameR neutral body", (0.53, 0.56, 0.59, 1.0))
        mesh = obj.data
        mesh.materials.clear()
        mesh.materials.append(base)
        mapping = {}
        for palette_index, name in enumerate(group_names):
            group = obj.vertex_groups.get(name)
            if group is None:
                continue
            color = PALETTE[palette_index % len(PALETTE)]
            mapping[group.index] = len(mesh.materials)
            mesh.materials.append(self._new_material(f"FrameR {name}", color))
        if not mapping:
            return False
        for polygon in mesh.polygons:
            scores = {index: 0.0 for index in mapping}
            for vertex_index in polygon.vertices:
                for weight in mesh.vertices[vertex_index].groups:
                    if weight.group in scores:
                        scores[weight.group] += weight.weight
            winner = max(scores, key=scores.get)
            polygon.material_index = mapping[winner] if scores[winner] > 0 else 0
        return True

    def _build(self, source, meshes, rigs, settings, width, height):
        scene = self.scene
        scene.frame_set(source.frame_current)
        scene.render.engine = "BLENDER_EEVEE"
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.resolution_percentage = 100
        scene.render.pixel_aspect_x = 1.0
        scene.render.pixel_aspect_y = 1.0
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = "8"
        scene.render.image_settings.compression = 15
        scene.render.use_file_extension = True
        scene.render.film_transparent = False
        scene.render.use_border = False
        if hasattr(scene.render, "use_compositing"):
            scene.render.use_compositing = False
        if hasattr(scene.render, "use_motion_blur"):
            scene.render.use_motion_blur = False
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "use_motion_blur"):
            scene.eevee.use_motion_blur = False
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0

        self.world = bpy.data.worlds.new("FrameR World")
        self.world.use_nodes = True
        background = self.world.node_tree.nodes.get("Background")
        background.inputs["Color"].default_value = (0.42, 0.43, 0.45, 1.0)
        background.inputs["Strength"].default_value = 0.75
        scene.world = self.world

        originals = list(dict.fromkeys([*rigs, *meshes]))
        copies = {}
        for original in originals:
            duplicate = original.copy()
            if original.data:
                duplicate.data = original.data.copy()
                self.data.append(duplicate.data)
            scene.collection.objects.link(duplicate)
            duplicate.hide_render = False
            duplicate.hide_viewport = False
            self.objects.append(duplicate)
            copies[original] = duplicate
            if original in meshes:
                self.meshes.append(duplicate)
        for original, duplicate in copies.items():
            if original.parent:
                duplicate.parent = copies.get(original.parent)
                if duplicate.parent:
                    duplicate.matrix_parent_inverse = original.matrix_parent_inverse.copy()
                duplicate.matrix_world = original.matrix_world.copy()
            for modifier in duplicate.modifiers:
                modifier.show_viewport = modifier.show_render
                if modifier.type == "SUBSURF":
                    modifier.levels = modifier.render_levels
                if hasattr(modifier, "object") and modifier.object in copies:
                    modifier.object = copies[modifier.object]
            for constraint in duplicate.constraints:
                if hasattr(constraint, "target") and constraint.target in copies:
                    constraint.target = copies[constraint.target]
        if settings.pose_mode == "REST":
            for rig in rigs:
                copies[rig].data.pose_position = "REST"
        if settings.appearance == "CLAY":
            material = self._new_material("FrameR clay", (0.62, 0.65, 0.68, 1.0))
            scene.view_layers[0].material_override = material
        elif settings.appearance == "LIMB":
            groups = [part.strip() for part in settings.limb_groups.split(",") if part.strip()]
            if not groups:
                raise ValueError("Enter comma-separated vertex group names for limb contrast.")
            found = [self._limb_contrast(obj, groups) for obj in self.meshes]
            if not any(found):
                raise ValueError("None of the named vertex groups exist on the subject meshes.")

        camera_data = bpy.data.cameras.new("FrameR Camera")
        self.data.append(camera_data)
        self.camera = bpy.data.objects.new("FrameR Camera", camera_data)
        scene.collection.objects.link(self.camera)
        self.objects.append(self.camera)
        scene.camera = self.camera
        for name, energy, size in (
            ("Key", 900.0, 5.0),
            ("Fill", 500.0, 6.0),
            ("Rim", 650.0, 4.0),
        ):
            data = bpy.data.lights.new(f"FrameR {name}", "AREA")
            data.energy = energy
            data.shape = "DISK"
            data.size = size
            obj = bpy.data.objects.new(f"FrameR {name}", data)
            scene.collection.objects.link(obj)
            self.data.append(data)
            self.objects.append(obj)
            self.lights.append(obj)
        scene.frame_set(source.frame_current)

    def place_lights(self, center, viewdir, right, up, distance, bounds):
        span = max((bounds[1][i] - bounds[0][i]) for i in range(3))
        radius = max(span * 1.6, distance * 0.55, 1.0)
        offsets = (
            viewdir * radius + right * radius * 0.75 + up * radius * 0.9,
            viewdir * radius - right * radius * 0.85 + up * radius * 0.2,
            -viewdir * radius - right * radius * 0.35 + up * radius * 0.75,
        )
        for light, offset, base_energy in zip(self.lights, offsets, (900.0, 500.0, 650.0)):
            light.location = center + offset
            direction = center - light.location
            light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            light.data.size = max(span * 1.5, 0.2)
            light.data.energy = base_energy * max(span / 2.0, 0.5) ** 2

    def close(self):
        for obj in reversed(self.objects):
            if obj.name in bpy.data.objects:
                bpy.data.objects.remove(obj, do_unlink=True)
        self.objects.clear()
        for data in self.data:
            if data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Armature):
                    bpy.data.armatures.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
        self.data.clear()
        if self.scene and self.scene.name in bpy.data.scenes:
            bpy.data.scenes.remove(self.scene)
        if self.world and self.world.users == 0:
            bpy.data.worlds.remove(self.world)
        for material in self.materials:
            if material.users == 0:
                bpy.data.materials.remove(material)
        self.materials.clear()
