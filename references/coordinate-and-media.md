# Coordinate and media handling

## Canonical coordinates

Default architectural project convention:
- units: millimetres;
- X/Y: plan plane;
- Z: vertical;
- origin: a stable CAD datum or grid intersection;
- handedness: explicitly declare;
- rotation: degrees in canonical data, converted at the application adapter boundary.

Record source-to-project transforms. Never silently mix millimetres, metres, feet, inches, pixels, or application system units.

## CAD and raster drawings

- Prefer DWG/DXF vector geometry and written dimensions.
- Use `ezdxf` for DXF reading/auditing when available; it does not read arbitrary DWG directly.
- For DWG, use a suitable Autodesk export/automation route (e.g. AutoCAD/RealDWG/ODA conversion) rather than pretending ezdxf parses DWG.
- For PDF/raster, calibrate with at least one known dimension; preferably use two non-parallel dimensions.
- Compare independent scale estimates and record residual error.
- Keep original source and calibration transform immutable.
- Do not treat line colour/layer name as semantic truth until inspected; CAD layers may be inconsistent.

## Panorama

- Identify equirectangular, cubemap, or other projection.
- Equirectangular pixels encode longitude/latitude angles, not flat perspective coordinates.
- Preserve panorama viewpoint ID and crop parameters: yaw, pitch, horizontal FOV, vertical FOV, projection.
- Avoid measuring objects near the poles or seam from raw panorama pixels.
- Use perspective crops for object recognition and matched-view QA.
- A single panorama cannot prove hidden surfaces or metric scale unless anchored.

## Video

- Preserve source video ID, timestamp, frame number, and extraction method.
- Sample scene changes and representative viewpoints; avoid near-duplicate frames.
- Use object tracking/feature matching only when available and appropriate.
- Camera motion alone does not establish metric camera pose or scale.
- If video is a walkthrough, distinguish camera path from actual room geometry.
- A turntable video can help reconstruct an object's sides but may not establish absolute dimensions.

## Still photos and renders

- Record camera/perspective limitations, occlusions, cropping, and whether the image is real or rendered.
- A design render establishes intended appearance, not necessarily as-built dimensions.
- Product images may establish object identity and details, but check whether the shown variant matches the required item.
- Preserve annotations and latest user corrections as explicit requirements.

## Optional helper scripts

- `scripts/extract_video_frames.py`: requires FFmpeg executable available on PATH.
- `scripts/panorama_to_perspective.py`: requires `py360convert` and Pillow.
- `scripts/audit_dxf.py`: requires `ezdxf`.
- Helpers report missing dependencies; do not silently install packages or modify the user's environment.
