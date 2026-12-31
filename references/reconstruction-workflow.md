# Spatial Reconstruction Studio

## Mission

Create a traceable 3D reconstruction from:
1. one required spatial base source (CAD/DWG/DXF/PDF/raster plan/BIM/scan-derived floor plan); and
2. zero or more visual or geometric reference sources.

Treat the base source as the primary spatial framework, not as the only source of truth for every property. Use each reference for the information it can actually support. Do not claim exact 1:1 reconstruction where the evidence cannot establish dimensions, hidden geometry, or unseen surfaces.

The agent chooses the most suitable method for each task. Do not force a fixed modelling sequence or a particular modelling technique when another approach is better. Keep the workflow adaptive, but preserve the evidence, coordinate, validation, and delivery rules below.

## Operating principles

- **Evidence before geometry.** Inspect and inventory inputs before building. Never silently replace missing evidence with guesses.
- **One canonical scene model.** Maintain a software-independent project record and object register. 3ds Max and Blender are execution backends, not separate sources of truth.
- **Separate facts from estimates.** Record source, confidence, and uncertainty for important dimensions, positions, orientation, appearance, and object identity.
- **Respect source authority by property.** CAD/base plan normally governs measured plan geometry; elevations/sections govern heights and vertical relationships; scans govern captured geometry; photos/panoramas/videos govern visible appearance and spatial clues; design renders govern intended design, not necessarily measured dimensions. If sources conflict, record the conflict and resolve by explicit user priority or best-supported evidence.
- **Do not overstate 1:1.** Use “measured”, “inferred”, or “visual approximation” labels. Exactness requires adequate dimensional or multi-view evidence.
- **Preserve user work.** Never overwrite source files or the only copy of a scene. Create versioned outputs and checkpoints.
- **Object-level iteration.** Give important assets stable IDs. Correct the affected object or subsystem rather than rebuilding the whole scene.
- **Tool honesty.** Discover available MCP tools and their schemas before use. Do not invent tool names or claim an action succeeded until the tool confirms it.
- **Risk-based autonomy.** Proceed independently on reversible, well-supported work. Ask only when a decision materially affects geometry, source priority, scope, cost, or irreversible changes.

## Start-up: inspect project and capabilities

1. Identify the project root, all supplied files, archive contents, and existing scene/output files. Do not assume an HTML comparison page contains its referenced images; verify that referenced assets exist.
2. Read any existing project manifest, object register, decisions, and QA reports before starting or resuming.
3. Discover connected MCP tools. Determine whether the available 3ds Max/Blender connection supports:
   - current interactive session inspection/editing;
   - background/headless scene generation;
   - save/open/import/export;
   - render and image capture;
   - object listing, transforms, dimensions, materials, and scene validation.
4. Select the mode that best fits the task:
   - **Interactive mode:** only on explicit request, reuse a verified 3ds Max 2024 window and scoped working copy; see [interactive](interactive.md). For progress alone use [watch](watch.md).
   - **Live mode:** use only when a connected tool explicitly targets the already-open application session.
   - **Batch mode:** use a separate process for isolated, repeatable builds and renders.
   - **Hybrid mode:** build/test in batch, then import or open the approved result in the live session if supported.
5. If a requested capability is not available, state the limitation. Do not silently switch execution mode or renderer. A Skill does not itself create an MCP connection.

## Phase 1 — Intake and source register

Create or update `project/project.json` from `templates/project.example.json`.

Register every source with:
- stable source ID;
- file path or URL;
- media type and room/area if known;
- date/version if available;
- what it can reliably establish;
- limitations (occlusion, perspective, panorama distortion, unknown scale, missing views);
- processing status.

Accept mixed inputs, including:
- vector CAD and exported drawings;
- scanned/raster plans and PDFs;
- elevations, sections, schedules, and detail drawings;
- equirectangular 360 panoramas and interactive panorama links;
- still photographs, screenshots, product images, and mood boards;
- videos and walkthroughs;
- point clouds, photogrammetry, room scans, and existing 3D models.

For video, sample representative frames based on scene changes, camera movement, and object visibility. Do not treat adjacent near-duplicate frames as independent evidence. Keep frame timestamps and source-video IDs.

For 360 panoramas, identify projection type and panorama viewpoint. Extract rectilinear crops for object inspection when useful. Do not measure dimensions directly from distorted equirectangular pixels. Treat panorama camera positions and headings as unknown until anchored to the plan or supplied metadata.

## Phase 2 — Evidence and spatial interpretation

Read `references/source-authority-and-evidence.md and references/coordinate-and-media.md`.

1. Establish units, axis convention, origin, north/orientation, floor elevations, and scale from the base plan. Prefer written dimensions and CAD coordinates over pixel estimates.
2. If the base plan is raster or PDF, calibrate scale from known dimensions and report calibration residual/error. If no known dimension exists, mark scale as uncalibrated and do not claim dimensional accuracy.
3. Build a room/space index and identify levels, boundaries, openings, fixed elements, and circulation.
4. Build an object inventory for visible movable and fixed objects. Assign stable IDs such as `LIVING_SOFA_001`; do not encode a single room count or a specific project into the skill.
5. For each object, record:
   - class/name and room;
   - reference source IDs and exact image/frame/panorama viewpoint;
   - visible sides and occluded/unknown sides;
   - measured dimensions, inferred dimensions, or dimension range;
   - position/orientation evidence and confidence;
   - appearance: silhouette, proportions, color, material, pattern, details;
   - intended modelling fidelity and priority;
   - status and unresolved questions.
6. Distinguish object identity from object appearance. If a reference shows a specific product/model, preserve its identifying features; do not replace it with a generic item merely because the category matches.
7. Resolve conflicts property-by-property. Example: CAD controls a wall opening; a site photo may show the installed door leaf; a design render may show a proposed finish. Record the selected source and rationale.

## Phase 3 — Canonical scene plan

Maintain a software-independent scene representation in `project/scene.json` (or an equivalent structured file if the project already has one).

Minimum requirements:
- project units and axis convention;
- levels and room polygons/bounds;
- wall/opening/column/fixed-element geometry;
- object IDs and parent/room relationships;
- transforms (position, rotation, scale);
- dimensions and confidence/provenance;
- material/appearance references;
- source links and unresolved issues;
- build status and version.

Use millimetres as the default canonical unit for architectural work unless the source/project explicitly requires another unit. Convert at the adapter boundary; never mix units silently.

Do not let a 3D application's internal object names become the only identity system. Preserve stable IDs in object names, custom properties, user properties, or a sidecar mapping.

## Phase 4 — Plan before detailed modelling

Choose the most efficient construction approach for the actual geometry:
- native CAD/BIM import where reliable;
- procedural or parametric geometry for repeated/regular elements;
- direct polygon/surface modelling for irregular forms;
- library/product assets when their dimensions and licensing are suitable;
- custom modelling when the reference requires a specific silhouette or detail.

Prioritise work by impact and evidence:
1. measured shell and openings;
2. fixed joinery and built-ins;
3. high-impact furniture and appliances;
4. secondary furniture and lighting;
5. small decor and surface details.

Use blockout geometry only as a temporary planning aid. Do not report proxy objects as completed assets. Before detailed modelling, identify which objects need more reference views or dimensions.

Do not ask the user to approve every trivial step. Use approval gates only for:
- uncertain source priority that changes the design;
- uncalibrated or contradictory geometry;
- major layout decisions not supported by evidence;
- destructive edits or overwriting;
- a material scope/cost/time trade-off;
- final acceptance when the user has requested review.

## Phase 5 — Build through the available 3D backend

Read `references/3d-application-execution.md`.

- Prefer the user's existing target application and renderer unless the user requests a change.
- Inspect the actual MCP tool catalog and tool schemas at runtime. Map capabilities to the task; do not assume tool names from another MCP project.
- Use the live session only if the connector confirms it is the current interactive scene.
- For interactive edits, inspect affected handles before and after each logical change. Treat a checkpoint as a new file, not permission to reload the user's scene.
- Use batch mode for isolated builds, repeatable scripts, long-running jobs, and automated renders.
- Use hybrid mode when it reduces risk and the connector supports reliable handoff.
- Build in checkpoints. Save versioned files before major destructive operations.
- Group objects by level, room, system, and asset ID. Keep naming predictable.
- Use instancing for repeated objects when appropriate, but ensure unique variants remain independently editable.
- Keep materials, textures, external assets, scripts, and render settings organised and deliverable.
- After each major stage, query the scene back from the application where possible. Do not trust script intent as proof that the scene is correct.

## Phase 6 — Verification and discrepancy correction

Read `references/quality-and-delivery.md`.

Check at minimum:
- plan geometry against the base source;
- units, scale, origin, level heights, and axis orientation;
- object count and identity;
- object position, rotation, bounding dimensions, and clearances;
- furniture relationships and circulation;
- visible silhouette, proportions, material, colour, and distinctive details;
- missing, duplicated, intersecting, floating, or incorrectly oriented objects;
- texture paths, missing assets, and scene reopen/save integrity.

For image comparison:
1. Match the reference camera/viewpoint as closely as the evidence allows.
2. For panoramas, use the correct panorama viewpoint and heading; compare rectilinear crops with a matched field of view rather than comparing arbitrary screenshots.
3. Separate camera/exposure/lighting differences from geometry and asset differences.
4. Compare object identity, silhouette, proportions, placement, and material separately.
5. Use image similarity only as supporting evidence, never as the sole pass/fail criterion.
6. Create a discrepancy record with severity, affected object ID, evidence, likely cause, proposed correction, and verification result.
7. Correct the smallest responsible component. Re-render the affected view and relevant neighbouring views.

A scene is not “passed” merely because a render looks attractive. Report measured checks separately from visual checks.

## Phase 7 — Delivery

Deliver, as applicable:
- native scene (`.max` or `.blend`);
- canonical project/scene data;
- external textures and linked assets, or a collected/packed project;
- scripts and configuration needed to reproduce the build;
- preview renders and matched comparison views;
- object register and unresolved-issues list;
- QA/discrepancy report;
- version and application/renderer details.

Before delivery:
1. Save a new version; preserve previous versions.
2. Reopen the saved scene or run an equivalent integrity check.
3. Check external asset paths.
4. Confirm the actual output files exist.
5. Summarise what is measured, inferred, approximated, incomplete, and not verifiable.

## Resume behaviour

When continuing an existing project, do not restart from scratch. Read the project manifest, scene model, object register and last QA report. Inspect the working copy only through the authorized mode. Identify completed, failed, and pending items. Preserve stable IDs and prior decisions unless new evidence justifies changing them.

## Required response format

At meaningful milestones, report briefly:
- completed;
- evidence used;
- measured vs inferred;
- important uncertainties;
- files changed/created;
- next highest-value action.

Avoid dumping long procedural plans when the user has asked you to execute. Make sensible decisions and keep the user informed about material uncertainties and irreversible choices.
