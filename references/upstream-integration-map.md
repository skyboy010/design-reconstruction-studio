# Upstream integration map and reuse decisions

This package adopts design mechanisms, not copied source code. Before any future direct code vendoring, re-check the exact upstream revision and LICENSE and preserve required notices.

## 1. jackie-csu/accurate-floorplan-3d-skill
Inspected the public README and SKILL.md.

Adopted:
- one authoritative plan specification;
- explicit source priority and scale calibration;
- shared-wall and room-adjacency topology;
- door/window host and swing/connection schedules;
- validation before generating 2D/3D outputs;
- geometry checkpoint before furniture placement;
- precision note distinguishing marketing-plan from survey accuracy.

Not copied as-is:
- browser UI is not the required native .max deliverable;
- residential UI assumptions are not universal to offices, retail, public buildings, exteriors, or multi-building sites;
- its coordinate assumptions are translated into this package's canonical scene convention.

## 2. RyanZhang10/interior-design-visualizer
Inspected the public README and SKILL.md.

Adopted:
- classify references by role: edit target, geometry, style, annotation, locked invariant, latest correction;
- separate explicit requirements from agent design decisions;
- preserve locked architectural features and latest user corrections;
- interpret VR/mobile screenshots as camera evidence, not direct flat geometry.

Not copied as-is:
- its final output is image visualization using image generation;
- generated images cannot replace metric, editable geometry or prove exact furniture dimensions;
- residential-only scope is generalized.

## 3. Mhrnqaruni/ai-agent-skill-architectural-concept-design
Inspected the public README and SKILL.md.

Adopted:
- structured design model as central data contract;
- explicit init/check/build/report pattern;
- rule checks and repair loops;
- derive multiple outputs from one model;
- separate design reasoning from deterministic geometry generation.

Not copied as-is:
- its engine outputs DXF and HTML/Three.js, not a native Max scene;
- its concept-stage assumptions are not a universal production modelling system.

## 4. skyboy010/design-studio-setup
Inspected the public v1.2.0 README and repository structure.

Adopted:
- Windows-local offline execution;
- host adapters for Max/Blender/AutoCAD;
- scan/check/test discipline;
- batch process isolation and independent render verification;
- no workstation configuration changes without approval.

Important boundary:
- documented Max/Blender adapters are headless/batch execution paths;
- do not claim they manipulate the user's already-open Max scene;
- the skill does not run install/remove commands automatically.

## 5. vino3dx/3dsmax-mcp
Inspected the public README and documented tool surface.

Adopt conceptually:
- live scene inspection and object-level operations;
- on-demand tool schema discovery;
- checkpoints, viewport feedback, transforms and scene verification.

Boundary:
- optional candidate only; do not replace the current MCP without compatibility testing;
- verify Max version, Corona 12, save/checkpoint, live-session support and coexistence.

## 6. Kafkavari/max-mcp
Inspected the public README.

Adopt conceptually:
- visible operation history;
- named undo records;
- changes attributable to a request.

Boundary:
- README says bridge does not save the scene; it cannot be the only delivery backend.

## 7. COLMAP
Inspected the official repository and documentation.

Adopt as optional reconstruction backend:
- structure-from-motion for camera poses and sparse geometry from overlapping images;
- multi-view stereo for dense point clouds/meshes when coverage is sufficient;
- downsample video frames to reduce redundancy and processing cost.

Boundary:
- COLMAP does not infer design intent or furniture identity;
- it needs sufficient overlap and viewpoint variation; rotating from one camera position is not equivalent to moving around an object;
- output must be scaled/aligned to CAD coordinates and cleaned for editable production use.

## 8. py360convert, FFmpeg, ezdxf
Use as optional preprocessing tools:
- py360convert: equirectangular-to-perspective crops;
- FFmpeg: controlled video frame extraction and scene-change sampling;
- ezdxf: read-only DXF inspection/audit, not DWG parsing or semantic wall recognition.

## Why one orchestrating Skill
The upstream projects solve different subproblems and have incompatible output formats. Installing them all as independent agents risks duplicate project models, inconsistent units, conflicting object IDs, and competing design decisions.

This package therefore uses one orchestrator, one canonical project model, modular references, and optional adapters. The agent selects relevant capabilities per project rather than running every module every time.
