# Source authority and evidence

## Evidence labels

Use one label per value/property:
- `MEASURED`: explicit dimension, CAD coordinate, survey, or calibrated scan.
- `DERIVED`: calculated from measured values and documented transforms.
- `INFERRED`: estimated from visual evidence or spatial constraints.
- `APPROXIMATE`: deliberate simplification.
- `UNKNOWN`: not established.

Every important value needs a source ID and rationale. Confidence is not provenance.

## Authority by property

| Property | Default preferred source |
|---|---|
| Plan dimensions and wall/opening positions | dimensioned CAD/DWG/DXF or verified survey |
| Height, ceiling, sill/head, vertical relationships | elevations, sections, schedules |
| Existing as-built geometry | survey, point cloud, measured scan, site photos |
| Proposed design geometry | approved design drawings and explicit user direction |
| Visible object appearance | photographs, video frames, panoramas |
| Product identity/dimensions | model number, manufacturer documents, product sheets |
| Furniture placement | CAD furniture plan, calibrated multi-view evidence, measured anchors |
| Lighting intent | approved renders, site photos, lighting schedule |
| Hidden geometry | sections, product documentation, scans, explicit dimensions |

A source may be authoritative for one property and weak for another. A mood image is not a dimensional source.

## Reference roles

Classify each reference as one or more of:
- `BASE_GEOMETRY`
- `AS_BUILT_EVIDENCE`
- `DESIGN_INTENT`
- `OBJECT_IDENTITY`
- `OBJECT_GEOMETRY`
- `MATERIAL_APPEARANCE`
- `LIGHTING_REFERENCE`
- `CAMERA_VIEW`
- `STYLE_ONLY`
- `ANNOTATION_OR_REQUIREMENT`
- `LOCKED_INVARIANT`
- `LATEST_CORRECTION`

A marked-up or redlined image indicates scope/selection unless the user explicitly says the drawn mark is a physical design element.

## Conflicts

When sources disagree:
1. identify the specific property;
2. check if one source represents existing and another proposed condition;
3. compare authority, recency, scale, and viewpoint;
4. apply explicit latest user correction;
5. record chosen source and reason;
6. ask only if the unresolved conflict materially changes the model.

## Precision claims

- Never call a raster marketing plan construction-accurate unless it is calibrated and sufficiently dimensioned.
- Never claim exact furniture dimensions from one perspective image.
- Never infer hidden sides as facts.
- Report uncertainty ranges where useful.
- Distinguish geometric fidelity from visual fidelity.
