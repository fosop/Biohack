import warnings; warnings.filterwarnings("ignore")
import numpy as np, copy, json
from Bio.PDB import MMCIFParser, Superimposer
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1

SITES = {"SITE-1":[271,272,274,275], "SITE-3":[339,387,391]}
EPI = [78,82,83,84,85,86,93,94,95,96,97,98,100,101,102,135,136,137,138,139,141,232,234,235]
p = MMCIFParser(QUIET=True)
y = p.get_structure("5LJY","structures/raw/5ljy.cif")[0]["A"]
z = p.get_structure("5LJZ","structures/raw/5ljz.cif")[0]["A"]

def cas(ch):
    return {r.id[1]: r for r in ch if is_aa(r, standard=True) and "CA" in r}
Y, Z = cas(y), cas(z)
common = sorted(set(Y) & set(Z))
print(f"5LJY chain A CAs: {len(Y)}   5LJZ chain A CAs: {len(Z)}   common author numbers: {len(common)}")
print(f"common range {common[0]}..{common[-1]}")
# sequence identity check over common set
mm = [(n, Y[n].resname, Z[n].resname) for n in common if Y[n].resname != Z[n].resname]
print("residue-name mismatches over common set:", mm if mm else "none")

def superpose(ref_nums, label, report_nums=None):
    fixed  = [Z[n]["CA"] for n in ref_nums]
    moving = [Y[n]["CA"] for n in ref_nums]
    sup = Superimposer(); sup.set_atoms(fixed, moving)
    R, t = sup.rotran
    yc = {n: (Y[n]["CA"].coord @ R + t) for n in common}
    disp = {n: float(np.linalg.norm(yc[n] - Z[n]["CA"].coord)) for n in common}
    print(f"\n[{label}]  fitted on {len(ref_nums)} CA pairs -> RMSD = {sup.rms:.2f} A")
    return sup.rms, disp

# ---- global superposition
rms_all, disp_all = superpose(common, "GLOBAL: all common CA (5LJY chain A -> 5LJZ chain A)")
d = np.array([disp_all[n] for n in common])
print(f"  per-residue displacement: median {np.median(d):.1f}  mean {d.mean():.1f}  "
      f"min {d.min():.1f}  max {d.max():.1f} A")
for cut in (2,5,10,20,40):
    print(f"   residues displaced > {cut:>2} A: {int((d>cut).sum()):>3} / {len(d)} ({100*(d>cut).mean():.0f}%)")
# worst / best segments
order = sorted(common, key=lambda n: -disp_all[n])
print("  10 largest displacements:", [(n, round(disp_all[n],1)) for n in order[:10]])
print("  10 smallest displacements:", [(n, round(disp_all[n],1)) for n in order[-10:]])

# ---- iterative-core superposition (reject outliers) to find the invariant core
core = list(common)
for it in range(8):
    rms, disp = superpose(core, f"core iteration {it+1} (n={len(core)})")
    keep = [n for n in core if disp[n] < 3.0]
    if len(keep) == len(core) or len(keep) < 30: break
    core = keep
rms_core, disp_core = superpose(core, f"INVARIANT CORE final (n={len(core)})")
print(f"  invariant core = {len(core)} residues, RMSD {rms_core:.2f} A")
def segs(nums):
    nums=sorted(nums); out=[]; s=nums[0]; pv=nums[0]
    for n in nums[1:]:
        if n != pv+1: out.append((s,pv)); s=n
        pv=n
    out.append((s,pv)); return out
print("  core segments:", ", ".join(f"{a}-{b}" for a,b in segs(core) if b-a>=3))

print("\n" + "="*96)
print("DISPLACEMENT AT PATCHES (after global all-CA superposition, and after invariant-core superposition)")
print(f"{'patch':<8}{'auth':>5}{'res':>5}{'disp_global':>12}{'disp_core':>11}")
patch_rows={}
for label, nums in list(SITES.items()) + [("A5-epi", EPI)]:
    vals_g=[]; vals_c=[]
    for n in nums:
        if n in disp_all:
            print(f"{label:<8}{n:>5}{seq1(Z[n].resname):>5}{disp_all[n]:>12.1f}{disp_core[n]:>11.1f}")
            vals_g.append(disp_all[n]); vals_c.append(disp_core[n])
        else:
            print(f"{label:<8}{n:>5}{'?':>5}{'not in both':>12}{'':>11}")
    print(f"  -> {label}: mean disp_global {np.mean(vals_g):.1f} A (range {min(vals_g):.1f}-{max(vals_g):.1f}); "
          f"mean disp_core {np.mean(vals_c):.1f} A (range {min(vals_c):.1f}-{max(vals_c):.1f})\n")
    patch_rows[label]=dict(n_compared=len(vals_g), mean_global=float(np.mean(vals_g)),
                           max_global=float(max(vals_g)), mean_core=float(np.mean(vals_c)),
                           max_core=float(max(vals_c)))

print("="*96)
print("SUPERPOSITION-FREE TEST: is the patch internally intact? (intra-patch CA-CA distance change pre vs post)")
for label, nums in list(SITES.items()) + [("A5-epi", EPI)]:
    ns=[n for n in nums if n in common]
    diffs=[]
    for i,a in enumerate(ns):
        for b in ns[i+1:]:
            dy=np.linalg.norm(Y[a]["CA"].coord-Y[b]["CA"].coord)
            dz=np.linalg.norm(Z[a]["CA"].coord-Z[b]["CA"].coord)
            diffs.append(abs(dy-dz))
    diffs=np.array(diffs)
    print(f"  {label:<8} n_pairs={len(diffs):>4}  mean|d_pre-d_post| = {diffs.mean():.2f} A  "
          f"max = {diffs.max():.2f} A  -> {'INTACT (rigid patch)' if diffs.max()<2.0 else 'DEFORMED'}")

# local superposition on patch neighbourhood (within 12 A of patch CA centroid)
print("\nLOCAL FIT: superpose on residues whose CA is within 12 A of the patch centroid (post-fusion frame)")
for label, nums in list(SITES.items()) + [("A5-epi", EPI)]:
    ns=[n for n in nums if n in common]
    cen=np.mean([Z[n]["CA"].coord for n in ns], axis=0)
    nb=[n for n in common if np.linalg.norm(Z[n]["CA"].coord-cen)<12.0]
    if len(nb)<4: print(f"  {label}: too few neighbours"); continue
    rms, disp = superpose(nb, f"{label} local neighbourhood (n={len(nb)})")
    print(f"     local RMSD {rms:.2f} A over {len(nb)} residues; "
          f"patch residues then displaced: {[(n, round(disp[n],1)) for n in ns]}")

json.dump(dict(rms_global=float(rms_all), rms_core=float(rms_core), n_core=len(core),
               patches=patch_rows,
               disp_global={str(k): v for k,v in disp_all.items()},
               disp_core={str(k): v for k,v in disp_core.items()}),
          open("structures/raw/_superpose.json","w"), indent=1)
