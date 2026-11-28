import warnings; warnings.filterwarnings("ignore")
import numpy as np
from Bio.PDB import MMCIFParser
from Bio.PDB.Polypeptide import is_aa
p=MMCIFParser(QUIET=True)
y=p.get_structure("5LJY","structures/raw/5ljy.cif")[0]["A"]
res={r.id[1]:r for r in y if is_aa(r,standard=True)}
GAPS={"1-14 (N-term)":[15],"87-89":[86,90],"108-128":[107,129],"205-206":[204,207],"415-457 (C-term)":[414]}
SITES={"SITE-1":[271,272,274,275],"SITE-3":[339,387,391],
       "A5-epi":[78,82,83,84,85,86,93,94,95,96,97,98,100,101,102,135,136,137,138,139,141,232,234,235]}
print("5LJY chain A: min heavy-atom distance from each patch to the flanks of each unmodelled segment")
print(f"{'patch':<8}" + "".join(f"{g:>20}" for g in GAPS))
for sname,nums in SITES.items():
    line=f"{sname:<8}"
    for g,flanks in GAPS.items():
        best=1e9
        for n in nums:
            if n not in res: continue
            ac=np.array([a.coord for a in res[n]])
            for f in flanks:
                fc=np.array([a.coord for a in res[f]])
                best=min(best,float(np.linalg.norm(ac[:,None,:]-fc[None,:,:],axis=2).min()))
        line+=f"{best:>18.1f} A"
    print(line)
print("\nInterpretation threshold: <12 A means a designed binder footprint could overlap a region with no coordinates.")
