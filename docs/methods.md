# Methods: how the values are calculated, and their sources

This page lists the definitions, formulas and limits the toolkit uses, with the published source
of each. It describes the version it comes with: cite that version (see the README).

Lengths are in millimetres. The landmarks are placed by the operator, so every value also depends
on where they were placed. Values are rounded only when a report is written.

## Reference frame

[Align](align.md) uses four landmarks: an anterior, a right posterior and a left posterior point on
the occlusal plane, and a superior point on the midline.

- **Occlusal plane**: the plane through the first three points. It becomes the XY plane, +Z toward
  the upper model.
- **Midline**: the line from the superior point, dropped onto the occlusal plane, to the anterior
  point. It becomes the Y axis, + anterior.
- **Origin**: on the midline, on the occlusal plane, halfway between the front and the back of the
  casts.

## Measurements

The landmarks and the kind of distance (3D, seen from above, along one axis, to a line or to a
plane) of every value are in the table of [Measurements](measurements.md#what-is-measured).

## Analyses

SI = sum of the mesiodistal widths of the four upper incisors.

| Analysis | Calculation | Limits used for the conclusion | Source |
|---|---|---|---|
| Arch perimeter | space available (length of the arch curve, 6 mesial to 6 mesial) - space required (sum of the widths, second premolar to second premolar) | > 0 spacing; down to -2.5 mm minimal; down to -5 mm moderate; below -5 mm severe | [1], [2] |
| Lundström (segments) | for each of 6 segments of two teeth: straight length of the segment - sum of the two widths; then the sum of the 6 differences | the sum: as arch perimeter | [3] |
| Bolton, overall | lower 12 teeth / upper 12 teeth x 100 | 91.3 ± 1.91 % | [4], [5] |
| Bolton, anterior | lower 6 teeth / upper 6 teeth x 100 | 77.2 ± 1.65 % | [4], [5] |
| Howes ("Ashley Howe") | premolar basal arch width / sum of the upper 12 widths x 100; basal arch width compared with premolar diameter | ≤ 37 % extraction; ≥ 44 % non-extraction; between them borderline. Basal arch width larger than premolar diameter: expansion possible | [6] |
| Pont | premolar width = SI x 100 / 80; molar width = SI x 100 / 64 | measured width smaller than calculated: expansion indicated | [7] |
| Linder-Harth | premolar width = SI x 100 / 85; molar width = SI x 100 / 65 | as Pont | [8] |
| Korkhaus, palate | palatal height / posterior arch width x 100 | 42 % | [9] |
| Korkhaus, arch length | upper anterior arch length = SI x 100 / 160; lower = upper - 2 mm | measured length above or below it | [9] |
| Little's irregularity index | sum of the 5 contact point displacements LR3 to LL3, seen from above | < 1 perfect; ≤ 3.5 minimal; ≤ 6.5 moderate; ≤ 9.5 severe; above 9.5 very severe | [10] |
| Peck and Peck | mesiodistal / faciolingual width x 100, lower incisors | central 88 to 92 %; lateral 90 to 95 % | [11], [12] |
| Overjet | front-back distance between the upper and lower landmark | > 4 mm increased; < 0 reverse | limits set by the author |
| Overbite | vertical overlap; also in % of the lower incisor height | > 1/3 of the lower incisor height deep; ≥ 2 mm normal; 0 to 2 mm shallow; < 0 open | limits set by the author |
| Curve of Spee | the deepest of three points below the occlusal plane, on each side, perpendicular to the plane | ≥ 2 mm steep; 0 to 2 mm flat; < 0 reverse | [13], [14]; the 2 mm limit is set by the author |
| Tanaka-Johnston (calculated, not shown in the report) | canine and premolars = half the sum of the lower incisors + 10.5 mm (lower) or + 11 mm (upper) | | [15] |

The published scale of Little's index has whole numbers (1 to 3 minimal, 4 to 6 moderate, 7 to 9
severe, 10 very severe). The toolkit's index has decimals, so its limits lie halfway between two
grades: 3.5, 6.5 and 9.5.

The Lundström sum and the arch perimeter discrepancy measure different things (straight segments of
12 teeth, a curve over 10 teeth) and are not expected to be equal.

The formulas are in `ortho_study_model/core/analyses/`, one file per analysis.

## Changes between timepoints

The change of a value is the value at the later timepoint minus the value at the first one, both not rounded.
It has no conclusion, because the limits above are for one model.

## Superimposition on the palate

[Case (Stages)](case.md) fits an area of the palate of one stage onto the upper model of another
stage.

- **Areas**: A and B are built from landmarks, after two of the areas compared by Vasilakos et al.
  [16]. Each third ruga is taken as the straight line between its two ends. A hand-made area can be
  used instead.
- **Fit**: iterative closest point [17], with the point-to-plane distance [18]. In each round every
  vertex of the moving area is paired with the closest vertex of the whole fixed model, the 10 % of
  pairs with the largest distances are left out, and the rigid movement (no scaling) that makes the
  rest smallest is applied. It stops when it no longer improves, or after 100 rounds.
- **RMS**: the root mean square of the point-to-plane distances of the 90 % of pairs that are kept.
  Other programs may calculate their RMS from other pairs or distances, so compare RMS values
  between programs with care.
- **Start**: the two stages must already be roughly in place, for example both aligned with Align, or
  first fitted on palatal points.
- **Points only**: instead of an area, at least 3 palatal points are fitted by least squares (rigid
  movement, no scaling). Studies have used points of the rugae and the papilla in several
  combinations [19, 20]. The RMS is then of the distances left between the points.

**Tooth movement** (Movement of every tooth) is the rigid movement that fits a tooth's landmarks in the first stage to the
same landmarks in the later stage (at least 3), after the superimposition.

**Canine retraction study**: the user chooses whose palate is the reference, that of the first model after the
superimposition, or that of each model. The full definitions and signs are in
[Case (Stages)](case.md#canine-retraction-study).

| Measurement | Calculation | Source |
|---|---|---|
| Canine to rugae line | distance from the cusp tip to the line at right angles to the raphe, through the midpoint of the medial ends of the third rugae | such distances are reviewed in [19]; the rugae as a reference for front-back movement: [21] |
| Canine rotation | angle, seen from occlusal, between the line through the mesial and distal points and the raphe | [22]; also [20] |
| Canine crown tipping | angle between the crown axis and the perpendicular to the occlusal plane, seen at right angles to the mesiodistal line of the canine | defined for this toolkit |
| Canine straight line movement | 3D distance between the two positions of the cusp tip | [20] |
| First molar to rugae line | the same distance as for the canine, from the mesial contact point of the first molar | the rugae as a reference for molar movement: [21] |
| First molar rotation | angle, seen from occlusal, between the line through the mesiopalatal and distobuccal cusp tips and the raphe | [23] |
| Extraction space | 3D distance from the distal point of the canine to the mesial point of the second premolar | defined for this toolkit |

The raphe is the line through two landmarks, projected onto the occlusal plane. These measurements follow the
published ideas. They do not copy the software used in those studies, so small differences are possible.

On a made-up case with known movements, the measurements were within 0.05 mm and 0.1 degrees of the
expected values with every kind of superimposition: [Validation](validation.md).

On synthetic surfaces with 0.2 mm between vertices, the fit found a known movement to within 0.04
degrees and 0.013 mm (area A) and 0.01 degrees and 0.002 mm (area B). It has not yet been compared
with other software on real models.

## References

1. Nance HN. The limitations of orthodontic treatment; mixed dentition diagnosis and treatment. Am J
   Orthod. 1947;33(4):177-223. doi:10.1016/0096-6347(47)90051-3
2. Carey CW. Linear arch dimension and tooth size; an evaluation of the bone and dental structures in
   cases involving the possible reduction of dental units in treatment. Am J Orthod.
   1949;35(10):762-775. doi:10.1016/0002-9416(49)90148-7
3. Lundström A. An investigation of 202 pairs of twins regarding fundamental factors in the aetiology
   of malocclusion. Dent Rec (London). 1949;69(10):251-264. Reprinted in Eur J Orthod. 2007;29(Suppl
   1):i51-i57.
4. Bolton WA. Disharmony in tooth size and its relation to the analysis and treatment of
   malocclusion. Angle Orthod. 1958;28(3):113-130.
5. Bolton WA. The clinical application of a tooth-size analysis. Am J Orthod. 1962;48(7):504-529.
6. Howes AE. Case analysis and treatment planning based upon the relationship of the tooth material to
   its supporting bone. Am J Orthod Oral Surg. 1947;33(8):499-533.
7. Pont A. Der Zahn-Index in der Orthodontie. Z Zahnärztl Orthop. 1909;3:306-321.
8. Harth (1930) and Linder (1931), who checked Pont's index on a German population. Formulas as given
   in: Baciu ER, Budală DG, Vasluianu RI, et al. A comparative analysis of dental measurements in
   physical and digital orthodontic case study models. Medicina (Kaunas). 2022;58(9):1230.
   doi:10.3390/medicina58091230
9. Korkhaus G. Gebiss-, Kiefer- und Gesichtsorthopädie. In: Bruhn C, editor. Handbuch der
   Zahnheilkunde. Vol 4. 2nd ed. München: Bergmann; 1939.
10. Little RM. The irregularity index: a quantitative score of mandibular anterior alignment. Am J
    Orthod. 1975;68(5):554-563. doi:10.1016/0002-9416(75)90086-x
11. Peck H, Peck S. An index for assessing tooth shape deviations as applied to the mandibular
    incisors. Am J Orthod. 1972;61(4):384-401. doi:10.1016/0002-9416(72)90302-8
12. Peck S, Peck H. Crown dimensions and mandibular incisor alignment. Angle Orthod.
    1972;42(2):148-153.
13. Spee FG. The gliding path of the mandible along the skull (1890). Translated by Biedenbach MA,
    Hotz M, Hitchcock HP. J Am Dent Assoc. 1980;100(5):670-675.
14. Andrews LF. The six keys to normal occlusion. Am J Orthod. 1972;62(3):296-309.
    doi:10.1016/s0002-9416(72)90268-0
15. Tanaka MM, Johnston LE. The prediction of the size of unerupted canines and premolars in a
    contemporary orthodontic population. J Am Dent Assoc. 1974;88(4):798-801.
16. Vasilakos G, Schilling R, Halazonetis D, Gkantidis N. Assessment of different techniques for 3D
    superimposition of serial digital maxillary dental casts on palatal structures. Sci Rep.
    2017;7:5838. doi:10.1038/s41598-017-06013-5
17. Besl PJ, McKay ND. A method for registration of 3-D shapes. IEEE Trans Pattern Anal Mach Intell.
    1992;14(2):239-256. doi:10.1109/34.121791
18. Chen Y, Medioni G. Object modelling by registration of multiple range images. Image Vis Comput.
    1992;10(3):145-155.
19. Nahidh M, Yassir YA. Methods of measuring distal canine movement and rotation: a review. J Orthod
    Sci. 2023;12:25. doi:10.4103/jos.jos_82_22
20. Younes MAA, Albelasy NF, Fouda AM. Comparative evaluation of the efficiency of segmental maxillary
    canine retraction using Burstone T-loops versus elastomeric chains: a split-mouth randomized
    clinical trial. Dental Press J Orthod. 2025;30(2):e2524233. doi:10.1590/2177-6709.30.2.e2524233.oar
21. Hoggan BR, Sadowsky C. The use of palatal rugae for the assessment of anteroposterior tooth
    movements. Am J Orthod Dentofacial Orthop. 2001;119(5):482-488. doi:10.1067/mod.2001.113001
22. Ziegler P, Ingervall B. A clinical study of maxillary canine retraction with a retraction spring
    and with sliding mechanics. Am J Orthod Dentofacial Orthop. 1989;95(2):99-106.
    doi:10.1016/0889-5406(89)90388-0
23. Viganó CO, da Rocha VE, Menezes Junior LR, Paranhos LR, Ramos AL. Rotation of the upper first molar
    in Class I, II, and III patients. Eur J Dent. 2016;10(1):59-63. doi:10.4103/1305-7456.175696
