import warnings; warnings.filterwarnings("ignore")
import numpy as np
from Bio.PDB import MMCIFParser, Selection
from Bio.PDB.SASA import ShrakeRupley
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1
import copy

MAXASA = {  # Tien et al. 2013, theoretical
 'A':129.0,'R':274.0,'N':195.0,'D':193.0,'C':167.0,'E':223.0,'Q':225.0,'G':104.0,
 'H':224.0,'I':197.0,'L':201.0,'K':236.0,'M':224.0,'F':240.0,'P':159.0,'S':155.0,
 'T':172.0,'W':285.0,'Y':263.0,'V':174.0}

p = MMCIFParser(QUIET=True)
st = p.get_structure("5LJY", "structures/raw/5ljy.cif")
m = st[0]

def protein_only(model, chains):
    s = copy.deepcopy(model)
    for ch in list(s):
        if ch.id not in chains:
            s.detach_child(ch.id)
    for ch in list(s):
        for r in list(ch):
            if not is_aa(r, standard=True):
                ch.detach_child(r.id)
    return s

sr = ShrakeRupley(probe_radius=1.40, n_points=960)

A_alone   = protein_only(m, {"A"})
A_complex = protein_only(m, {"A","H","L"})
sr.compute(A_alone,   level="R")
sr.compute(A_complex, level="R")

sasa_alone = {r.id[1]: r.sasa for r in A_alone["A"]}
sasa_cplx  = {r.id[1]: r.sasa for r in A_complex["A"]}
names      = {r.id[1]: r.resname for r in A_alone["A"]}

# contacts: any heavy/any atom of chain A within 4.5 A of chain H or L
ab_atoms = [a for cid in ("H","L") for r in m[cid] if is_aa(r, standard=True) for a in r]
ab_coord = np.array([a.coord for a in ab_atoms])
ab_owner = [(a.get_parent().get_parent().id, a.get_parent().id[1], a.get_parent().id[2].strip()) for a in ab_atoms]

rows = []
for r in m["A"]:
    if not is_aa(r, standard=True): continue
    ac = np.array([a.coord for a in r])
    dmat = np.linalg.norm(ac[:,None,:] - ab_coord[None,:,:], axis=2)
    mind = dmat.min()
    if mind <= 4.5:
        j = int(np.unravel_index(dmat.argmin(), dmat.shape)[1])
        n = r.id[1]
        bsa = sasa_alone[n] - sasa_cplx[n]
        aa = seq1(r.resname)
        rows.append(dict(num=n, name=r.resname, aa=aa, mind=mind,
                         bsa=bsa, sasa_free=sasa_alone[n],
                         rsa_free=100*sasa_alone[n]/MAXASA.get(aa, np.nan),
                         ncontacts=int((dmat<=4.5).sum()),
                         partner=f"{ab_owner[j][0]}{ab_owner[j][1]}{ab_owner[j][2]}"))

rows.sort(key=lambda x: -x["bsa"])
tot_bsa = sum(r["bsa"] for r in rows)
print(f"5LJY chain A residues with any atom <= 4.5 A of chain H or L: {len(rows)}")
print(f"Total BSA on Gc side (dSASA, A^2): {tot_bsa:.1f}   (interface area ~ {tot_bsa/2:.0f} A^2 per side convention)")
print(f"{'auth':>5} {'UniProt':>8} {'res':>4} {'minD':>6} {'BSA_A2':>8} {'SASAfree':>9} {'RSAfree%':>9} {'ncont':>6}  nearest_Ab_res")
for r in rows:
    print(f"{r['num']:>5} {r['num']+648:>8} {r['name']:>4} {r['mind']:>6.2f} {r['bsa']:>8.1f} "
          f"{r['sasa_free']:>9.1f} {r['rsa_free']:>9.1f} {r['ncontacts']:>6}  {r['partner']}")

print("\nEpitope residues sorted by author number:")
print(sorted(r['num'] for r in rows))
print("Residues with BSA > 10 A^2 (core epitope):", sorted(r['num'] for r in rows if r['bsa']>10))
# contact split by chain
for cid in ("H","L"):
    sub=[r['num'] for r in rows if r['partner'].startswith(cid)]
    print(f"nearest-partner in chain {cid}: {sorted(sub)}")
import json
json.dump(rows, open("structures/raw/_epitope.json","w"), indent=1)
