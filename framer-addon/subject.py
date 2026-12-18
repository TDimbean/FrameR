"""Subject discovery and evaluated bounds."""

import math

import bpy
from mathutils import Vector


class SubjectError(ValueError):
    pass


def _rig_for(mesh):
    rig = mesh.find_armature()
    if rig:
        return rig
    parent = mesh.parent
    while parent:
        if parent.type == "ARMATURE":
            return parent
        parent = parent.parent
    return None


def resolve(context, settings):
    """Return renderable meshes, needed rigs, and a human-readable label."""
    if settings.subject_mode == "COLLECTION":
        collection = settings.subject_collection
        if collection is None:
            raise SubjectError("Choose a subject collection.")
        candidates = list(collection.all_objects)
        label = collection.name
    else:
        active = context.view_layer.objects.active
        if active is None or active.type not in {"MESH", "ARMATURE"}:
            raise SubjectError("Select a mesh or armature, or choose a collection.")
        if active.type == "ARMATURE":
            rig = active
            label = rig.name
        else:
            rig = _rig_for(active)
            label = rig.name if rig else active.name
        if rig:
            candidates = [rig]
            candidates.extend(
                obj for obj in context.scene.objects
                if obj.type == "MESH" and _rig_for(obj) == rig
            )
        else:
            candidates = [active]

    meshes = list(dict.fromkeys(obj for obj in candidates if obj.type == "MESH"))
    if not meshes:
        raise SubjectError("The resolved subject contains no mesh objects.")
    rigs = list(dict.fromkeys(
        obj for obj in candidates if obj.type == "ARMATURE"
    ))
    for mesh in meshes:
        rig = _rig_for(mesh)
        if rig and rig not in rigs:
            rigs.append(rig)
    return meshes, rigs, label


def evaluated_bounds(scene, meshes):
    """World AABB from every evaluated mesh vertex, including deformation."""
    mins = Vector((math.inf, math.inf, math.inf))
    maxs = Vector((-math.inf, -math.inf, -math.inf))
    count = 0
    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()
        for obj in meshes:
            evaluated = obj.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            if mesh is None:
                continue
            try:
                matrix = evaluated.matrix_world
                for vertex in mesh.vertices:
                    point = matrix @ vertex.co
                    if not all(math.isfinite(value) for value in point):
                        raise SubjectError(f"{obj.name} has non-finite evaluated geometry.")
                    for axis in range(3):
                        mins[axis] = min(mins[axis], point[axis])
                        maxs[axis] = max(maxs[axis], point[axis])
                    count += 1
            finally:
                evaluated.to_mesh_clear()
        for instance in depsgraph.object_instances:
            if not instance.is_instance or instance.object.type != "MESH":
                continue
            matrix = instance.matrix_world
            for corner in instance.object.bound_box:
                point = matrix @ Vector(corner)
                if not all(math.isfinite(value) for value in point):
                    raise SubjectError("A subject instance has non-finite bounds.")
                for axis in range(3):
                    mins[axis] = min(mins[axis], point[axis])
                    maxs[axis] = max(maxs[axis], point[axis])
                count += 1
    if count == 0:
        raise SubjectError("The subject has no evaluated mesh vertices at this frame.")
    if max((maxs[i] - mins[i]) for i in range(3)) < 1e-8:
        raise SubjectError("The evaluated subject has zero size.")
    return mins, maxs
