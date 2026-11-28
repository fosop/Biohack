# Tamarind BindCraft settings schema

Fetched on 2026-11-28 via Tamarind MCP `getJobSchema` with `jobType="bindcraft"` and `full=true`.

Tool display name: **BindCraft**
Tool description: **Design de novo binders for your target**

The schema defines the Rosetta enablement flag with this wording:

> Get in touch at info@tamarind.bio if you have a license and would like to use Bindcraft with Rosetta

## Settings

| Setting | Type | Default | Gated behind `rosetta: true`? |
|---|---|---|---|
| `mode` | `task` | `default` | No |
| `pdbFile` | `pdb` | — | No |
| `chains` | `chains` | — | No |
| `hotspotResidues` | `selectMultichainResidues` | — | No |
| `numDesigns` | `numDesigns` | `1` | No |
| `binderLengthRange` | `range` | `{"default": "70,150", "peptide": "10,20"}` | No |
| `binderLength` | `number` | `{"default": 100, "peptide": 15}` | No |
| `bindomeOptimizations` | `boolean` | `false` | No |
| `rosetta` | `rosetta` | `false` | Rosetta enablement flag itself |
| `omitAAs` | `string` | — | No |
| `predictBigBang` | `boolean` | — | No |
| `weightsHelicity` | `number` | — | No |
| `trajectoryOnly` | `boolean` | `false` | No |
| `betasheetAdvancedSettings` | `boolean` | `false` | No |
| `mpnnAdvancedSettings` | `boolean` | `false` | No |
| `flexibleAdvancedSettings` | `boolean` | `false` | No |
| `hardtargetAdvancedSettings` | `boolean` | `false` | No |
| `customAdvancedSettingsFile` | `file` | — | No |
| `filterType` | `dropdown` | `{"default": "default", "peptide": "peptide"}` | No |
| `customFiltersFile` | `file` | — | No |
| `pLDDT` | `number` | `0.8` | No |
| `pTM` | `number` | `0.55` | No |
| `ipTM` | `number` | `0.5` | No |
| `i_pAE` | `number` | `0.35` | No |
| `Surface_Hydrophobicity` | `number` | `0.35` | Yes — schema: “Number from 0 to 1. Only used when filterType is custom and rosetta is true.” |
| `n_InterfaceResidues` | `number` | `7` | Yes — schema: “Whole number. Only used when filterType is custom and rosetta is true.” |
| `n_InterfaceHbonds` | `number` | `3` | Yes — schema: “Whole number. Only used when filterType is custom and rosetta is true.” |
| `Hotspot_RMSD` | `number` | `6` | No |
| `Binder_pLDDT` | `number` | `0.8` | No |
| `Binder_RMSD` | `number` | `3.5` | No |
| `maxRunTime` | `number` | `16` | No |
| `claude_inference_optimization` | `dropdown` | `off` | No |

## Rosetta-gated settings evidence

Exactly three settings carry a machine-readable `activeWhen` condition requiring `rosetta` to be `true`; all three also require `filterType` to be `custom`. Their schema wording is quoted verbatim below.

### `Surface_Hydrophobicity`

- Description: “Surface_Hydrophobicity threshold for filtering designs (upper bound)”
- Constraint text: “Number from 0 to 1. Only used when filterType is custom and rosetta is true.”
- Machine-readable `activeWhen` conditions:
  - `filterType` `equals` `"custom"`
  - `rosetta` `equals` `true`

### `n_InterfaceResidues`

- Description: “n_InterfaceResidues threshold for filtering designs (lower bound)”
- Constraint text: “Whole number. Only used when filterType is custom and rosetta is true.”
- Machine-readable `activeWhen` conditions:
  - `filterType` `equals` `"custom"`
  - `rosetta` `equals` `true`

### `n_InterfaceHbonds`

- Description: “n_InterfaceHbonds threshold for filtering designs (lower bound)”
- Constraint text: “Whole number. Only used when filterType is custom and rosetta is true.”
- Machine-readable `activeWhen` conditions:
  - `filterType` `equals` `"custom"`
  - `rosetta` `equals` `true`

No other BindCraft setting in the fetched schema has a Rosetta `activeWhen` condition.
