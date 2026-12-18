"""Camera directions and conservative full-body framing."""

import math
from itertools import product

from mathutils import Matrix, Vector


AXES = {
    "POS_X": Vector((1, 0, 0)),
    "NEG_X": Vector((-1, 0, 0)),
    "POS_Y": Vector((0, 1, 0)),
    "NEG_Y": Vector((0, -1, 0)),
    "POS_Z": Vector((0, 0, 1)),
    "NEG_Z": Vector((0, 0, -1)),
}

VIEWS = (
    ("front", "Front", 0.0, False),
    ("front_3q", "Front three-quarter", 45.0, False),
    ("side", "Side", 90.0, False),
    ("opposite_3q", "Opposite three-quarter", -45.0, False),
    ("opposite_side", "Opposite side", -90.0, False),
    ("rear", "Rear", 180.0, False),
    ("rear_3q", "Rear three-quarter", 135.0, False),
    ("top", "Top", 0.0, True),
    ("custom", "Custom", None, False),
)


def orientation(front_key, up_key):
    front, up = AXES[front_key], AXES[up_key]
    if abs(front.dot(up)) > 1e-6:
        raise ValueError("Front and up axes must be perpendicular.")
    return front, up


def view_angles(view, settings):
    view_info = next(item for item in VIEWS if item[0] == view)
    azimuth = settings.custom_azimuth if view == "custom" else view_info[2]
    elevation = 90.0 if view_info[3] else settings.elevation
    return azimuth, elevation


def basis(front, up, azimuth, elevation):
    side = up.cross(front).normalized()
    az = math.radians(azimuth)
    el = math.radians(elevation)
    horizontal = (front * math.cos(az) + side * math.sin(az)).normalized()
    viewdir = (horizontal * math.cos(el) + up * math.sin(el)).normalized()
    right = up.cross(viewdir)
    if right.length < 1e-5:
        right = horizontal.cross(up)
    right.normalize()
    camera_up = viewdir.cross(right).normalized()
    rotation = Matrix((right, camera_up, viewdir)).transposed().to_quaternion()
    return viewdir, right, camera_up, rotation


def bounds_corners(bounds):
    lo, hi = bounds
    return [Vector(coords) for coords in product(*zip(lo, hi))]


def place_camera(camera_obj, bounds, width, height, padding, projection,
                 front, up, azimuth, elevation):
    """Fit all AABB corners inside the safe image region for this view."""
    viewdir, right, camera_up, rotation = basis(front, up, azimuth, elevation)
    center = (bounds[0] + bounds[1]) * 0.5
    points = [point - center for point in bounds_corners(bounds)]
    occupancy = 0.85 / (1.0 + padding)
    aspect = width / height
    coords = [(p.dot(right), p.dot(camera_up), p.dot(viewdir)) for p in points]
    camera = camera_obj.data
    camera.sensor_fit = "HORIZONTAL"
    if projection == "ORTHO":
        camera.type = "ORTHO"
        span_x = max(x for x, _, _ in coords) - min(x for x, _, _ in coords)
        span_y = max(y for _, y, _ in coords) - min(y for _, y, _ in coords)
        camera.ortho_scale = max(span_x, span_y * aspect, 1e-5) / occupancy
        depth = max(z for _, _, z in coords) - min(z for _, _, z in coords)
        distance = max(depth * 2.0, camera.ortho_scale, 1.0)
    else:
        camera.type = "PERSP"
        camera.lens = 70.0
        camera.sensor_width = 36.0
        tan_x = camera.sensor_width / (2.0 * camera.lens)
        tan_y = tan_x / aspect
        distance = max(
            z + max(abs(x) / (tan_x * occupancy), abs(y) / (tan_y * occupancy))
            for x, y, z in coords
        )
        distance = max(distance * 1.02, 0.1)
    camera_obj.location = center + viewdir * distance
    camera_obj.rotation_mode = "QUATERNION"
    camera_obj.rotation_quaternion = rotation
    camera.clip_start = max(0.001, distance * 0.0001)
    camera.clip_end = max(100.0, distance * 10.0)
    camera.dof.use_dof = False
    return center, viewdir, right, camera_up, distance
