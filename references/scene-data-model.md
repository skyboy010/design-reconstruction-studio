# Canonical scene data model

Use `templates/project.schema.json` as the structural contract. `templates/project.example.json` shows the intended shape.

## Required identity model

IDs must be stable across revisions and software backends:
- `BLD-001`: building
- `LVL-001`: level
- `RM-001`: room/space
- `WALL-001`: wall or structural element
- `OPEN-001`: door/window/opening
- `OBJ-001`: movable/fixed object
- `SRC-001`: source reference
- `VIEW-001`: camera/panorama/video view
- `ISS-001`: discrepancy/issue

Do not derive object IDs from a specific apartment's room count. IDs are project-local and persistent.

## Object record

Each important object should include:
- id, name, category, room_id, level_id;
- source_refs and source_view_refs;
- identity evidence and confidence;
- dimensions (with units and evidence);
- transform (position, rotation, scale);
- geometry fidelity target;
- appearance descriptors/material refs;
- visible/occluded/unknown sides;
- modelling method and asset path if known;
- status, QA findings, revision.

## Canonical geometry

Represent plan geometry in canonical units and coordinates. Prefer shared wall segments referenced by adjacent rooms rather than duplicate slightly-offset walls. Doors and windows must refer to a host wall and connected spaces where known.

Do not create a second independent scene representation for each render or floor plan. All views should derive from the same canonical scene model.

## Application mapping

3ds Max object names/custom attributes and Blender object names/custom properties should store the canonical ID. Maintain a sidecar mapping if the application or imported asset cannot preserve metadata.

## Multi-building support

Buildings, levels, and rooms are collections with IDs, not hard-coded arrays for one apartment. A project can contain multiple buildings, repeated units, site context, landscape, interiors, and external structures.
