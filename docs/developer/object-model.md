# Dental object model (core/model)

Teeth, arches, study models and cases as plain data, so later tools (tooth
segmentation, CBCT superimposition, aligner staging, appliance design) can build on
them.

    core/model/
      geometry.py      Plane, Line, Frame (frozen values), angles, rigid_fit, rotation_angle
      anatomy.py       ToothId (UR6, ULE, UR2S; FDI 16 <-> UR6), tooth types, landmark names
      tooth.py         Tooth: landmarks (world coordinates), pose, attachments, transform()
      arch.py          Arch: teeth in arch order, perimeter curve edges
      model.py         StudyModel: upper + lower + frame (+ extra points, e.g. occlusalplane.anterior)
      case.py          Case: StudyModels per stage, tooth movement between stages
      registration.py  point-to-plane ICP (rugae superimposition)
      rugae_area.py    standard areas A and B (Vasilakos 2017) from landmarks
      measures/        tooth_angles (rotation, tipping)
    blender/model_io.py     read_study_model(): snapshot of the scene (never creates/moves anything)
    blender/case_stages.py  link stage files into a case file, superimpose on the rugae

## Rules

- A model is a **snapshot of numbers**, read from the scene once. Measurements never
  create, move or delete Blender objects. A missing landmark raises an error naming it
  (`Missing landmark: UR6_distal`), never a point at the origin.
- Landmark positions are **world coordinates**. The reference frame is the world axes
  by default, which is right once the scene is aligned with the Align tool
  (+X = patient's right, +Y = anterior, +Z = superior).
  `Frame.from_axes(*compute_occlusal_frame(a, r, l, s))` gives it for an unaligned scene.
- Old landmark names (ur6m ...) are read through `core/landmark_names.new_name`.
- Values are not rounded; reports round to 2 decimals.
- `mathutils` is single precision (about 7 digits): tests compare with tolerances.

## Clinical definitions

| Measure | Definition | Sign |
|---|---|---|
| Rotation | Seen from occlusal: angle from the anterior direction of the midsagittal line to the distal->mesial contact line | Increase = more mesial-in. 0 = parallel to the midline, ~90 for central incisors: compare over time or with the antimere, not with 0 |
| Tipping | Long axis = `facial` (gingival point) -> crown tip (molar `mesiobuccal_cusp`, premolar `buccal_cusp`, canine `cusp_tip`, incisor `incisal_tip`), seen in the tooth's mesiodistal plane, against the perpendicular to the occlusal plane | + = crown tipped mesially; 0 = upright |
| Movement between stages | Rigid fit to the tooth's common landmarks; centre movement | transverse + = buccal (away from the midline), anteroposterior + = anterior, vertical + = extrusion; rotation / tipping change as above |

All signs are mirrored so a value means the same on right and left, upper and lower.

## Stages and superimposition

- One normal .blend per stage (T0, T1, aligner steps) with standard landmark names.
- A case file **links** the stages (`case_stages.link_stage`): each stage is a collection
  shown by one collection-instance empty named after the stage. Moving that empty
  moves the stage; the superimposition is stored there. Same-named landmarks in
  different stage files don't clash (no `.001`). Landmarks are edited in the stage file.
- Rugae superimposition: vertex group `rugae_A` / `rugae_B` (standard areas,
  chosen per case) or `rugae` (manual) on each stage's upper
  model; point-to-plane ICP of the moving stage's area onto the fixed stage's WHOLE upper
  model (area-onto-area was pulled by the area edges), optionally after a rough
  3-point-pair fit. Area and RMS (mm) are stored on the stage empty.
  Synthetic test: at scan-like density (0.2 mm) area A within 0.04 degrees / 0.013 mm,
  area B within 0.01 degrees / 0.002 mm; at 0.5 mm vertex spacing area A was 0.15 degrees off.
  Not yet compared with a CloudCompare result on a real case.
