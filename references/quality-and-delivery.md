# Quality assurance and delivery

## QA dimensions (report separately)

1. Shell geometry: dimensions, wall locations, openings, heights.
2. Topology: room adjacency, shared walls, door/window connections.
3. Inventory: correct object identities and counts.
4. Placement: position, rotation, elevation, spacing, clearances.
5. Form: silhouette, proportions, construction details.
6. Appearance: materials, colour, texture, pattern and direction.
7. Presentation: camera, FOV, exposure, lighting.
8. Technical integrity: native file opens, assets resolve, scene remains editable.

## Matched-view comparison

- Match camera position, heading, pitch, FOV, aspect ratio, and exposure as closely as evidence allows.
- For panoramas, preserve the original panorama viewpoint and crop yaw/pitch/FOV.
- Compare full-room composition and targeted object crops separately.
- If the camera pose is unknown, label the comparison approximate.
- Separate camera/lighting errors from geometry/material errors.
- Image similarity is supporting evidence, never the sole pass/fail criterion.

## Discrepancy record

Every finding includes:
- issue ID and affected object/room/subsystem;
- severity: `BLOCKER`, `MAJOR`, `MINOR`, `INFO`;
- dimension: `identity`, `count`, `position`, `orientation`, `scale`, `form`, `material`, `lighting`, `camera`, `technical`;
- reference source/view;
- observed difference;
- evidence and confidence;
- likely cause;
- smallest proposed correction;
- status: `OPEN`, `IN_PROGRESS`, `VERIFIED`, `ACCEPTED_APPROXIMATION`.

## Severity

- BLOCKER: wrong overall shell/layout, critical missing object, corrupt/unopenable deliverable.
- MAJOR: wrong object identity, obvious proportion/placement error, significant missing feature.
- MINOR: small seam, trim, subtle finish discrepancy.
- INFO: evidence gap or optional refinement.

## Iteration

1. Inspect the saved scene, not just the script.
2. Rank findings by severity and visual/spatial impact.
3. Correct the smallest responsible object/subsystem.
4. Save a checkpoint/version.
5. Re-render the affected view and neighbouring views.
6. Verify no new collision or layout defect was introduced.
7. Close only when the new evidence supports closure.

## Delivery acceptance

Before delivery:
- save a new version and preserve previous versions;
- reopen the saved native scene or run an equivalent integrity check;
- verify external assets and textures;
- verify output files exist;
- report software/version/renderer;
- report measured vs inferred vs approximate elements;
- list unresolved issues and evidence gaps.
