# Landmarks

Landmarks are Empty objects whose **name** says what they mark. Only the name and the
position matter (world position: a landmark may be parented to a cast).

## Tooth landmarks

`<quadrant><tooth>_<point>`, for example `UR6_mesial`, `LL2_facial`.

- quadrant: `UR`, `UL`, `LR`, `LL` (upper right, upper left, lower right, lower left)
- tooth: `1` to `6` (central incisor to first molar)
- point: `mesial`, `distal`, `facial`, `lingual`, `incisal_tip`

The tooth movement report of [Case (Stages)](case.md) also reads teeth 7 and 8, deciduous teeth
(`ULE`) and these points: `cusp_tip` (canine), `buccal_cusp` (premolar), `mesiobuccal_cusp`
(molar). `facial` is the facial gingival point (base of the long axis for tipping).

Files with the old short names (`ur6m`, `lr1b`, ...) are converted when you open them
(the new names are kept when you save). The button **Convert Old Landmark Names** at the
top of the Align panel (Setup tab) does the same by hand. Old name -> new name:

| Old | New |
|---|---|
| `ur6m`, `ur6d` (any quadrant, teeth 1-6) | `UR6_mesial`, `UR6_distal` |
| `lr1b`, `lr1l`, `lr2b`, ... (lower 1 and 2) | `LR1_facial`, `LR1_lingual`, ... |
| `lr1o` | `LR1_incisal_tip` |
| `lr4o`, `lr5o`, `lr6o` | `curveofspee.right.1`, `.2`, `.3` |
| `ll4o`, `ll5o`, `ll6o` | `curveofspee.left.1`, `.2`, `.3` |

## Other landmarks (names unchanged)

| Name | Used by |
|---|---|
| `occlusalplane.anterior`, `occlusalplane.right.posterior`, `occlusalplane.left.posterior` | Align, Occlusal Plane, curve of Spee, units check |
| `occlusalplane.superior` (mid-sagittal, toward the upper model) | Align, curve of Spee |
| `overjet.upper`, `overjet.lower`, `overbite.lower` | overjet, overbite |
| `posteriorarchwidth.right` / `.left` | Posterior arch width, MMV, Palatal height |
| `ur4.pmd` / `ul4.pmd`, `ur4.mpv` / `ul4.mpv`, `pmbawr` / `pmbawl` | PMD, MPV, PMBAW |
| `palatalvault` | Palatal height |
| `upper.anteriorarchlength.anterior` / `.right` / `.left` (and `lower.`) | Available anterior arch length |
| `curveofspee.right.1-3`, `curveofspee.left.1-3` | curve of Spee (free points where they best show the curve) |
| `upperarchperimeter`, `lowerarchperimeter` (curve objects) | Space available |
| `upper.contact.r6distal`, `.r5r4`, `.r3r2`, `.midline`, `.l2l3`, `.l4l5`, `.l6distal` (and `lower.`) | Lundström segments S1 ... S6 (Add Contact Points) |
| `rugae.third.right.medial` / `.lateral`, `rugae.third.left.medial` / `.lateral` | Case: standard rugae areas A and B |
| `UR6_lingual_groove`, `UL6_lingual_groove` | Case: rugae area B |
| vertex groups `rugae_A`, `rugae_B` (made by Make Rugae Areas) or `rugae` (by hand) on the upper model | Case (superimposition) |

The Align panel lets you choose other object names for its four landmarks.
