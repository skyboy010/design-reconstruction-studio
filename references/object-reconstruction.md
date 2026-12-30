# Object-level reconstruction

## Why object-level reconstruction matters

A room-level panorama is not a complete 3D asset library. It shows visible surfaces from one camera position and may hide backs, undersides, joints, and exact dimensions. Reconstruct objects independently, then place them in the canonical room model.

## Object evidence packet

For each high-impact object, collect:
- all source images/video frames/panorama crops showing it;
- object bounding box in each view (manual or detected);
- view direction and approximate camera pose;
- known dimensions, product number, or scale anchors;
- visible feature list;
- occluded/unknown feature list;
- expected room placement and orientation;
- target fidelity and priority.

## Identity and geometry

Separate:
- identity: which exact item/model is intended;
- geometry: dimensions, silhouette, construction;
- appearance: colour, fabric, finish, pattern, texture;
- placement: location, orientation, height, neighbouring relationships.

Do not mark an item correct because the category matches. A different chair with similar colour is still an identity mismatch when the reference clearly specifies a distinctive chair.

## Modelling strategy selection

Choose per object:
- reuse exact product/model asset when identity and dimensions match;
- adapt a library model when the differences are limited and measurable;
- procedural modelling for regular/repeated forms;
- custom modelling for distinctive silhouettes or construction;
- photogrammetry/scan-based reconstruction when there is sufficient multi-view coverage and an appropriate pipeline;
- approximate hidden surfaces only when unavoidable, with `INFERRED` status.

Use image-generation systems for concept imagery only, not as proof of metric geometry or as a substitute for an editable native model.

## Placement

Position from:
1. explicit CAD furniture plan or survey coordinates;
2. measured room anchors and known camera pose;
3. multi-view geometric constraints;
4. visual estimate from a single view (lowest confidence).

Record object-to-wall and object-to-object relationships. For example, sofa-to-TV axis, coffee-table offset, dining-chair count and side, rug-to-table centre, appliance-to-wall clearance.

## Completion criteria

An object is complete only when:
- its identity/approximation status is explicit;
- bounding dimensions and transform are recorded;
- distinctive visible features are addressed;
- it is assigned to the correct room/level;
- it passes placement and collision checks;
- at least one relevant reference-matched view has been inspected;
- unresolved hidden geometry is reported.
