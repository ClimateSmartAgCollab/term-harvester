# NRCS Field Book (field description enumerations)

The USDA NRCS *Field Book for Describing and Sampling Soils* (Ver. 4, November 2024)
defines the categorical vocabularies used when recording soil observations.
`source_nrcs.py` parses selected tables from the PDF into LinkML enums.

Auto-detection via `-a` is not yet implemented for this source.  Add it to
`config.yaml` manually, then run `-c` and `-b`:

```yaml
# config.yaml — add this entry under sources:
NRCSSoilFieldBook:
  title: NRCS Field Book for Describing and Sampling Soils Ver. 4
  content_type: NRCSSoilFieldBook
  file_format: pdf
  version: "Ver. 4 November 2024"
  reachable_from:
    source_ontology: https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf
```

```bash
# Download the PDF and generate sources/NRCSSoilFieldBook.yaml
python term_harvester.py -c NRCSSoilFieldBook

# Add enums to schema.yaml
python term_harvester.py -b
```

Each enum's `see_also` field is set to a deep PDF link (`{url}#page=N`) that
opens directly to the source table.

## Available enumerations (35)

| Enum key | Title | PDF page(s) |
|---|---|---|
| `NRCSSoilFieldBook_WeatherConditions` | Weather Conditions | 19 |
| `NRCSSoilFieldBook_DrainagePattern` | Drainage Pattern | 27–28 |
| `NRCSSoilFieldBook_DrainageClass` | Drainage Class | 28 |
| `NRCSSoilFieldBook_FloodingFrequency` | Flooding Frequency | 30 |
| `NRCSSoilFieldBook_PondingFrequency` | Ponding Frequency | 31 |
| `NRCSSoilFieldBook_BedrockWeatheringClass` | Bedrock Weathering Class | 42 |
| `NRCSSoilFieldBook_HorizonBoundaryDistinctness` | Horizon Boundary Distinctness | 56 |
| `NRCSSoilFieldBook_HorizonBoundaryTopography` | Horizon Boundary Topography | 57 |
| `NRCSSoilFieldBook_ColorMoistureState` | Color Moisture State | 59 |
| `NRCSSoilFieldBook_ColorLocationCondition` | Color Location or Condition | 59 |
| `NRCSSoilFieldBook_ConcentrationShape` | Concentration Shape | 74 |
| `NRCSSoilFieldBook_ConcentrationLocation` | Concentration Location | 75–76 |
| `NRCSSoilFieldBook_ConcentrationBoundary` | Concentration Boundary | 76 |
| `NRCSSoilFieldBook_FragmentRoundness` | Fragment Roundness | 99 |
| `NRCSSoilFieldBook_ArtifactShape` | Artifact Shape | 101 |
| `NRCSSoilFieldBook_ArtifactRoundness` | Artifact Roundness | 101 |
| `NRCSSoilFieldBook_ArtifactCohesion` | Artifact Cohesion | 102 |
| `NRCSSoilFieldBook_ArtifactPenetrability` | Artifact Penetrability | 102 |
| `NRCSSoilFieldBook_ArtifactPersistence` | Artifact Persistence | 102 |
| `NRCSSoilFieldBook_ArtifactSafety` | Artifact Safety | 102 |
| `NRCSSoilFieldBook_StructureGrade` | Structure Grade | 105 |
| `NRCSSoilFieldBook_SurfaceCrustRuptureResistance` | Surface Crust Rupture Resistance | 115 |
| `NRCSSoilFieldBook_CementingAgentKind` | Cementing Agent Kind | 115 |
| `NRCSSoilFieldBook_PenetrationResistanceClass` | Penetration Resistance Class | 119 |
| `NRCSSoilFieldBook_PenetrationOrientation` | Penetration Orientation | 119 |
| `NRCSSoilFieldBook_ExcavationDifficulty` | Excavation Difficulty | 119–120 |
| `NRCSSoilFieldBook_PoreShape` | Pore Shape | 125 |
| `NRCSSoilFieldBook_SoilCrustsKind` | Soil Crusts Kind | 131 |
| `NRCSSoilFieldBook_PermeabilityClass` | Permeability Class | 137 |
| `NRCSSoilFieldBook_ReactionPH` | Reaction (pH) | 137–138 |
| `NRCSSoilFieldBook_EffervescenceClass` | Effervescence Class | 139 |
| `NRCSSoilFieldBook_SalinityClass` | Salinity Class | 141 |
| `NRCSSoilFieldBook_OdorKind` | Odor Kind | 142 |
| `NRCSSoilFieldBook_OdorIntensity` | Odor Intensity | 142 |
| `NRCSSoilFieldBook_ObservationMethod` | Observation Method | 154 |

## To-do — enumerations requiring specialized parsers (18)

The generic `_parse_generic` table parser covers standard two- and three-column
layouts.  The following enumerations need hand-written parsers in
`sources/source_nrcs.py` due to unusual PDF layout.

**Alternative: extract via FreeText.**  Because these tables exist in a PDF that
is already downloaded locally, the `FreeText` source type with a PDF file input
is a practical workaround while the dedicated parsers are pending.  Point
`--free_text` at the relevant page range excerpt or supply the table text
inline.  Example for the three Manner of Failure tables on page 116:

```bash
# Step 1 — add a FreeText source citing the Field Book PDF
python term_harvester.py \
  -a "https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf#page=116" \
  --free_text "Manner of Failure classifications for soil consistence: brittleness, fluidity, and smeariness scales from the NRCS Field Book Ver. 4 page 116"

# Step 2 — if the initial extraction used Claude's knowledge rather than the PDF,
# download the PDF and re-extract from it:
python term_harvester.py -f MannerOfFailure   # downloads PDF to sources/MannerOfFailure.pdf
python term_harvester.py -c MannerOfFailure   # re-extracts from actual PDF text

# Step 3 — build schema.yaml
python term_harvester.py -b
```

The source key is derived from the `--free_text` topic string (e.g.
`"Manner Of Failure Brittleness"` → `MannerOfFailureBrittleness`).  Review the extracted YAML in
`sources/{key}.yaml` — Claude may need the text pasted inline for tables whose
pypdf extraction is fragmented.  To supply text inline, paste the relevant table
rows directly as the `--free_text` argument instead of a topic string:

```bash
python term_harvester.py \
  -a "https://www.nrcs.usda.gov/sites/default/files/2025-05/Field-Book-for-Describing-and-Sampling-Soils-Ver4.pdf#page=116" \
  --free_text "Manner of Failure – Brittleness: Non-brittle NB, Slightly brittle SB, Brittle B"
```

| Enum key | Title | Pages | Parsing challenge |
|---|---|---|---|
| `NRCSSoilFieldBook_FloodingDuration` | Flooding Duration | 30 | Dual code columns (Conv. + NASIS); codes differ for "brief" |
| `NRCSSoilFieldBook_PondingDuration` | Ponding Duration | 31 | Dual code columns (Conv. + NASIS) |
| `NRCSSoilFieldBook_ErosionKind` | Erosion Kind | 42 | Hierarchical: `water: —` parent with `sheet/rill/gully/tunnel` sub-entries |
| `NRCSSoilFieldBook_ErosionDegreeClass` | Erosion Degree Class | 42–43 | Numeric codes in `None 0 / 1 1 / 2 2 …` format; table spans page break |
| `NRCSSoilFieldBook_RedoxContrastClass` | Redox Contrast Class | 64 | Criteria expressed as Munsell delta expressions (Δh, Δv, Δc) |
| `NRCSSoilFieldBook_StructureType` | Structure Type | 103–104 | Dual code columns (Conv. + NASIS); spans two pages |
| `NRCSSoilFieldBook_MannerOfFailureBrittleness` | Manner of Failure – Brittleness | 116 | Three sub-tables share one page; sub-section anchoring required |
| `NRCSSoilFieldBook_MannerOfFailureFluidity` | Manner of Failure – Fluidity | 116 | Compound table; title wraps across lines (`moderately \nfluid MF`) |
| `NRCSSoilFieldBook_MannerOfFailureSmeariness` | Manner of Failure – Smeariness | 116 | Compound table; footnote superscripts inside title text |
| `NRCSSoilFieldBook_RootPoreQuantity` | Root and Pore Quantity | 120 | `#` NASIS codes (record actual count); Conv. codes are `1/2/3` but with optional subclasses |
| `NRCSSoilFieldBook_PoreVerticalContinuity` | Pore Vertical Continuity | 125 | Conv. code column is `—` (no formal codes); only NASIS codes present |
| `NRCSSoilFieldBook_CrackKind` | Crack Kind | 128 | Title fragments across 4 lines in PDF column layout |
| `NRCSSoilFieldBook_SpecialFeaturesKind` | Special Features Kind | 132 | Title severely fragmented across multiple lines |
| `NRCSSoilFieldBook_KsatClass` | Ksat Class | 136 | Multi-column table; each cell on its own line in pypdf output |
| `NRCSSoilFieldBook_pHMethod` | pH Method | 138 | Grouped sub-tables; titles include pH ranges; mixed-case method names |
| `NRCSSoilFieldBook_EffervescenceAgent` | Effervescence Agent | 139–140 | Chemical notation (`HCl (1N)`) starts uppercase; grouped sub-headers |
| `NRCSSoilFieldBook_ReducedConditions` | Reduced Conditions | 140 | Row title starts with Greek letter α |
| `NRCSSoilFieldBook_FluidityClass` | Fluidity Class | 160 | Title wraps mid-word across two lines (`moderately \nfluid MF`) |

---


← [Back to README](../../README.md)

