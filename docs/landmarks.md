# Landmarks

Landmarks are Empty objects whose **name** says what they mark. Only the name and the
position matter (world position: a landmark may be parented to a cast).

## Tooth landmarks

`<quadrant><tooth>_<point>`, for example `UR6_mesial`, `LL2_facial`.

- quadrant: `UR`, `UL`, `LR`, `LL` (upper right, upper left, lower right, lower left)
- tooth: `1` to `6` (central incisor to first molar)
- point: `mesial`, `distal`, `facial`, `lingual`, `incisal_tip`

**Movement of every tooth** in [Case (Stages)](case.md) also reads teeth 7 and 8, deciduous teeth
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
| `rugae.third.right.medial` / `.lateral`, `rugae.third.left.medial` / `.lateral` | Case: standard rugae areas A and B; placed in the case file, where the name of the stage comes first (`T4 rugae.third.right.medial`) |
| `UR6_lingual_groove`, `UL6_lingual_groove` | Case: rugae area B; placed in the case file |
| vertex group `rugae` (by hand), or `rugae_A`, `rugae_B` (in files of older versions) on the upper model | Case (superimposition) |

## Canine retraction points

For the methods of [Canine retraction](case.md#canine-retraction). **Add Measurement Points** adds the tooth
points your methods need in the timepoint file; the raphe and rugae points are placed in the case file. All are on
the upper model. `UR3` = right canine; the left one is `UL3`.

| Name | Where |
|---|---|
| `raphe.anterior`, `raphe.posterior` | two points on the mid-palatal raphe, as far apart as the raphe can be seen clearly |
| `rugae.third.right.medial`, `rugae.third.left.medial` | medial ends of the third rugae, as for the rugae areas |
| `UR3_cusp_tip` | cusp tip of the canine |
| `UR3_cervical_midpoint` | middle of the facial cervical margin of the canine |
| `UR3_mesial`, `UR3_distal` | contact points of the canine |
| `UR3_mesial_marginal_ridge`, `UR3_distal_marginal_ridge` | middle of each marginal ridge of the canine |
| `UR6_mesiobuccal_cusp` | mesiobuccal cusp tip of the first molar |
| `rugae.first.right.medial`, `rugae.first.left.medial`, `incisive_papilla` | only for a superimposition on points |

## Tooth position points

For each tooth you choose in [Tooth position](case.md#tooth-position): `mesial`, `distal`, `facial` and the
crown tip: `incisal_tip` (incisors), `cusp_tip` (canine), `buccal_cusp` (premolars) or
`mesiobuccal_cusp` (first molar).

The Align panel lets you choose other object names for its four landmarks.
