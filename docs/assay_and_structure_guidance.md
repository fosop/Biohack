# Structural-state and assay guidance from Tudor @adaptyv

Recorded 28 November 2026 from a direct message quoted by the user. This is organiser guidance supplied to the team, not an independent reproduction of the cited literature or the laboratory measurements.

## Correction to the brief

The brief was wrong to describe both deposited structures as post-fusion.

| Entry | Current interpretation | Evidence status |
|---|---|---|
| **5LJY** | Gc monomer bound to scFv A5, crystallised near neutral pH. Guardado-Calvo et al. 2016 described it as pre-fusion, but Tudor reports that Serris et al. 2020 reinterpreted it as an **extended intermediate with domain III displaced**, because genuine pre-fusion Gc requires Gn and the Gc stem. It is **not established as genuine pre-fusion Gc**. | Chain composition and crystallisation pH 7.5 are present in the deposited mmCIF. The extended-intermediate interpretation and Serris citation are Tudor-reported. |
| **5LJZ** | **Post-fusion trimer**, crystallised at pH 6.5, with the W115H substitution. The crystallographic trimer is generated from the one deposited Gc chain using assembly operators 1, 2, and 3. | pH 6.5, the W115H conflict, and assembly operators are present in the deposited mmCIF. |
| **Neither entry** | Neither should be treated as a genuine pre-fusion Gc structure containing the physiological Gn/Gc-stem context. | Structural-state interpretation supplied by Tudor; no new crystallographic analysis is claimed here. |

## Validation assay context supplied by Tudor

- Target: Gc ectodomain alone, UniProt P08668 residues **649–1105**, with a His tag and **no Gn**.
- Target production: **HEK293** cells.
- Measurement: in solution at **pH 7.4**.
- Tudor reports a clean **HPLC-SEC** readout for this construct.
- Tudor reports that the literature finds the soluble ectodomain to be monomeric at neutral and acidic pH; the practical expectation is therefore a **monomer**.
- The construct's conformation has **not been characterised experimentally** and remains open.

The brief's cell-free expression requirement concerns production of the submitted binders; HEK293 refers here to production of the Gc target used for validation.

## Assay orientation and tag constructs

Additional Adaptyv guidance quoted by the user clarifies that the target His-tag is at the **C-terminus**, but the Gc target is **not immobilized**. The binder/design is immobilized and soluble Gc target is flowed over it. Therefore no face of Gc is blocked by the sensor surface. Separately, the guidance says it is still prudent to avoid epitopes at the Gc C-terminus; this is a design caution, not evidence of sensor occlusion and not a new computational filter applied here.

The official [Adaptyv Construct & Tag Design documentation](https://docs.adaptyvbio.com/wiki/technologies/construct-tag-design) states:

- Binders are submitted as **bare sequences without tags**.
- By default Adaptyv appends this **64-residue construct** to the **binder C-terminus** through flexible GGGS linkers:

```text
GGGSGGGSRDHMVLHEYVNAAGITGGGSGGGSGGSAWSHPQFEKGGGSGGGSGGSAWSHPQFEK
```

- `RDHMVLHEYVNAAGIT` is **split-GFP11**, used for expression quantification.
- The tandem Strep-tag II copies form the **Twin-Strep-tag**, used for purification and immobilization on a Strep-Tactin BLI/SPR surface.
- The Twin-Strep-tagged binder is the immobilized ligand; Gc is delivered in solution as the analyte for association/dissociation kinetics.
- Tags are not cleaved. C-terminal placement is the default, but N-terminal placement can be requested at submission when the binder C-terminus is functionally important.

The target C-terminal His-tag and the binder C-terminal split-GFP11/Twin-Strep construct are distinct and must not be conflated.

## Consequences for the analysis and pitch

1. **5LJY is the closer model for this assay**, according to Tudor, because the assay uses a Gc-only ectodomain near neutral pH. This is not a claim that 5LJY is genuine pre-fusion or that its conformation is identical to the assay construct.
2. **Domain-level epitopes present in both structures are the safer choice**, according to Tudor. The team must still make the epitope and campaign decision.
3. Comparisons between 5LJY and 5LJZ remain useful as cross-conformational geometric checks, but must not be described as comparisons with a genuine pre-fusion state.
4. The pitch must state **which epitopes were designed against**, disclose conformational uncertainty, avoid claiming experimental knowledge of the assay construct's conformation, and address the guidance to avoid C-terminal epitopes.
5. The assay-orientation clarification removes the hypothesis that the target His-tag or sensor surface sterically blocks a Gc face. It does not remove the separate C-terminal-epitope caution.
6. Existing RSA, RMSD, distance, and patch-contact calculations are unchanged. Only their biological interpretation and wording are corrected here.
