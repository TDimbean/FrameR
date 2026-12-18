"""Destination checks, unique filenames, and partial-safe manifest writing."""

import json
import os
import re
import tempfile

import bpy


def safe_prefix(value):
    prefix = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._-")
    if not prefix:
        raise ValueError("Enter a filename prefix containing letters or numbers.")
    if prefix.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}:
        prefix = f"subject_{prefix}"
    return prefix


def destination(directory):
    if not directory.strip():
        raise ValueError("Choose an output directory.")
    path = os.path.abspath(bpy.path.abspath(directory))
    os.makedirs(path, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".framer-check-", dir=path):
        pass
    return path


def allocate_paths(folder, prefix, views):
    """Reserve a matching suffix for every PNG and its JSON manifest."""
    for index in range(10000):
        suffix = "" if index == 0 else f"_{index:03d}"
        stem = f"{prefix}{suffix}"
        images = {view: os.path.join(folder, f"{stem}_{view}.png") for view in views}
        manifest = os.path.join(folder, f"{stem}_manifest.json")
        if not any(os.path.exists(path) for path in [*images.values(), manifest]):
            return images, manifest
    raise ValueError("No free output filename suffix remains in this folder.")


def write_manifest(path, content):
    """Write after images; a cancelled run lists only successful images."""
    fd, temporary = tempfile.mkstemp(prefix=".framer-manifest-", suffix=".json", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(content, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.link(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
