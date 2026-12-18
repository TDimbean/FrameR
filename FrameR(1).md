# FrameR — Blender Extension Specification

## Purpose

Automatically render clean, consistent reference images of existing 3D characters and creatures for image-to-video generation, as the first stage of a motion-generation pipeline.

**Pipeline:** Blender model → **FrameR reference images** → image-to-video (e.g. ComfyUI) → video-to-motion extraction → retargeting → Blender Action.

FrameR handles reference rendering only. Video generation, motion extraction, rigging and retargeting are outside its scope.

## Core functionality

- Support rigged and unrigged models, humanoids, animals and arbitrary creatures, including extra limbs. No required skeleton or naming convention.
- Resolve the subject from a selected mesh, armature and its associated meshes, or an explicitly selected collection. Show the resolved subject before rendering; exclude unrelated scene objects.
- Preserve the current evaluated pose by default, including deformation and modifiers. Optionally render the rig's rest pose. Do not apply transforms or alter the original model.
- Automatically calculate evaluated world-space subject bounds, including extremities, accessories and deformed geometry. Frame the entire subject independently for every view and aspect ratio.
- Generate all enabled camera views in one operation; allow rendering an individual view without regenerating the others.

## Camera and composition

| Preset | Angle relative to subject front | Default |
| --- | --- | --- |
| Front | 0° | On |
| Front three-quarter | 45° | On |
| Side | 90° | On |
| Opposite three-quarter | −45° | Off |
| Opposite side | −90° | Off |
| Rear | 180° | Off |
| Rear three-quarter | ±135° | Off |
| Top | 90° elevation | Off |

- Default subject orientation: front −Y, up +Z in world space; allow front/up overrides for differently oriented models. Use the same orientation for all views.
- Default camera: low-distortion perspective (70 mm equivalent on a 36 mm sensor), level at the subject's vertical midpoint. Offer orthographic projection and adjustable elevation.
- Fit the projected bounds within 85% of both image dimensions, preserving aspect ratio and leaving room for motion. Never crop feet, tails, wings, horns or other extremities. Keep the subject centered horizontally and composition stable across views.
- Allow additional framing padding and custom azimuth/elevation. The aim is readable anatomy, not cinematic composition.

## Render appearance

- Neutral, opaque, plain background; soft, consistent lighting with sufficient fill to reveal limbs and silhouettes. Optional subtle ground plane/contact shadows; no grid, props, annotations or watermarks.
- **Original** (default): preserve the character's materials and textures.
- **Clay**: temporary neutral matte material to emphasize anatomy.
- **Limb contrast**: optional temporary color overrides for user-assigned body regions to help distinguish overlapping limbs. Do not infer limb anatomy from bone names or require a humanoid rig.
- Use EEVEE by default for fast local rendering. Keep lighting, exposure and color management consistent across the batch. Disable motion blur and depth of field.

## Blender UI

A **FrameR** panel in the 3D Viewport sidebar with:

- Subject selector and resolved-subject summary; pose and appearance presets.
- Camera-view toggles, front/up orientation, projection and padding settings.
- Resolution presets: 1280×720 (default), 854×480 (draft), 720×1280 (portrait), 1024×1024 (square), plus custom width/height.
- Output directory and filename prefix; remember settings between sessions.
- **Preview** (one selected camera), **Render Selected View**, **Render All Views**, and **Open Output Folder**.
- Preview and batch progress, cancellation, and actionable error messages. Show completed outputs if a batch is cancelled.

## Output

- One independent lossless RGB PNG per enabled view, ready for direct image-to-video input. Do not combine views into a contact sheet by default.
- Predictable names, e.g. `Character_front.png`, `Character_front_3q.png`, `Character_side.png`. Never silently overwrite existing files.
- Write a small JSON manifest alongside the images: filenames, subject label, source frame, pose/appearance settings, resolution, camera angles/projection and orientation. Record only successfully completed outputs.

## Implementation constraints

- Native Python Blender extension targeting Blender 5.3 initially; Windows and Linux support. Use Blender's built-in rendering capabilities; no external AI models, network services or mandatory third-party dependencies.
- Isolate temporary cameras, lighting, materials and render settings from the user's working scene. Clean up temporary resources on success, failure and cancellation; preserve selection, active camera, frame, pose, transforms, materials and render settings.
- Keep subject resolution, bounds/framing, scene preparation, rendering, export and UI in separate modules. Use Blender-safe main-thread operations and avoid blocking UI for the entire batch where feasible.
- Validate empty selections, invalid bounds, unwritable destinations and filename conflicts before rendering. Report failures per view; never report an incomplete batch as successful.

## Acceptance criteria

- One action produces usable, consistently lit front, three-quarter and side PNGs from a selected character.
- Verify full-body framing for a posed humanoid, an asymmetric creature with extra limbs, a long-tailed quadruped and an unrigged mesh at landscape, portrait and square resolutions.
- Verify off-origin, rotated, scaled and deformed subjects; orientation overrides; unrelated-object exclusion; original/clay rendering; correct filenames and manifest.
- Verify cancellation, error handling, repeat rendering and preservation of the original Blender scene. No orphaned temporary objects or settings changes.
- Visually inspect outputs: clear anatomy, no cropping, minimal occlusion where possible, no distracting background. Self-occlusion inherent to the selected pose is not automatically corrected.

## Post-MVP (optional)

- Render a reference clip from an existing Action using the same fixed cameras and lighting, for video-conditioned workflows.
- User-saved camera/appearance presets and optional human-proxy references.
- A small headless/batch entry point for future integration with the motion-generation orchestrator.
