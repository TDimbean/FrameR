# FrameR knowledge graph

```mermaid
flowchart LR
    Spec[FrameR specification] --> UI[ui.py]
    UI --> Runner[render.py]
    Runner --> Subject[subject.py]
    Runner --> Scene[scene_setup.py]
    Runner --> Framing[framing.py]
    Runner --> Export[export.py]
    Subject --> Bounds[Evaluated subject bounds]
    Scene --> Copies[Private scene and subject copies]
    Bounds --> Framing
    Framing --> Camera[Per-view camera]
    Copies --> Camera
    Camera --> PNG[RGB PNG per view]
    PNG --> Export
    Export --> Manifest[JSON manifest]
```

The panel stores settings on the source scene. The modal renderer owns the temporary scene and per-view render state. Subject resolution and evaluated bounds feed conservative framing. The export module allocates unique names and writes a manifest containing completed outputs.
