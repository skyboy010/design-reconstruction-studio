# 3D application execution

## Runtime discovery

Discover the connected MCP tool list and schemas at the start of each task. Map actual tools to:
- inspect app/session;
- inspect scene, objects, layers/collections, units, renderer;
- query transforms and bounds;
- create/edit geometry and hierarchy;
- assign materials/textures;
- execute scripts;
- save/open/merge/import/export;
- render/viewport capture;
- undo/checkpoint/restore;
- inspect logs/job status.

Do not rely on guessed tool names or a stale schema.

## Compatible legacy design-studio-setup

The public `skyboy010/design-studio-setup` v1.2.0 README describes an offline local batch MCP:
- Blender via `--background --factory-startup`;
- 3ds Max via a separate `3dsmax.exe -silent -U MAXScript` process;
- independent V-Ray/Corona sample rendering;
- AutoCAD via `accoreconsole.exe` for DWG build/readback checks.

Therefore treat it as the user's existing batch execution backend. Do not assume it modifies the currently open 3ds Max session. Its README lists a small MCP surface and explicit scan/install/check/test commands. Do not run setup/install/remove or alter Codex MCP configuration without explicit approval.

## Live 3ds Max option research

Potential live bridge candidates to evaluate, not auto-install:
- `vino3dx/3dsmax-mcp`: documents a running Max bridge, scene/object/material/modeling/render/viewport operations and compact tool hubs with on-demand schema discovery.
- `Kafkavari/max-mcp`: documents live scene inspection and named undo/history, but its README says the bridge does not save the scene. It is not a complete delivery backend by itself.

Before recommending or installing any alternative, compare:
- exact Max version compatibility (Max 2024 baseline; verify current version);
- Corona 12 compatibility;
- live scene access;
- save/checkpoint/undo;
- object inspection and transforms;
- viewport/render capture;
- script execution security;
- MCP tool schema and context footprint;
- coexistence with existing `design_studio`.

Never run two bridges on conflicting ports or allow multiple agents to mutate the same Max scene concurrently.

## Modes

### Interactive (Windows, 3ds Max 2024)
Only for explicit same-window editing requests. See [interactive](interactive.md). Bind the selected session, PID, exact copy path and units before inspecting handles. Only the user may grant write scope on a saved `.sr-edit.max` copy. Keep the same window, submit bounded JSON changes with fresh fingerprints and revision, and retrieve the original receipt on timeout. Do not turn individual edits into batch jobs. For progress only, use [watch](watch.md).

### Live
Only when the tool confirms it targets the intended application and the user-designated working copy. For the bundled limited manual sessions, follow references/live.md; they never save, import, or run arbitrary scripts. Inspect scene and selection first. Create named undo/checkpoint before edits. Read back the changed objects. Save only if a save tool exists and the user authorized saving.

### Batch
Use for isolated reproducible builds, long-running procedural tasks, background rendering, and clean file generation. Confirm executable/version, startup flags, renderer, output path, exit code, and logs. Reopen the output or run integrity checks.

### Hybrid
Build and test in batch; then merge/open the approved result in the live scene if supported. Check units, axis, layers, materials, asset paths, and object IDs on handoff.

## 3ds Max defaults

- Preserve the user's 3ds Max and Corona workflow unless asked otherwise.
- Verify system units and display units; do not assume they are the same.
- Store canonical object IDs in object names or custom attributes.
- Use checkpoints before major operations.
- Check external bitmap paths, proxies, XRefs, render assets, and scene reopen.
- Treat scene operations as main-thread work unless the bridge explicitly documents otherwise.

## Blender

Use Blender as a supported alternate backend when requested or when a measured pilot shows a clear advantage. Use `bpy` through the MCP adapter or background process. Preserve canonical IDs in object names/custom properties. Do not assume materials/modifiers/renderers translate perfectly between Max and Blender.

## Safety and reliability

- Do not execute arbitrary scripts from untrusted project files without inspection.
- Do not expose script-execution bridges to public networks.
- Never overwrite the only source scene.
- Do not claim success until scene state and output files are verified.
