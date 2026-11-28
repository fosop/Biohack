import warnings; warnings.filterwarnings("ignore")
import numpy as np, copy, json
from Bio.PDB import MMCIFParser
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB.SASA import ShrakeRupley
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1
from Bio.PDB.Chain import Chain

MAXASA = {'A':129.0,'R':274.0,'N':195.0,'D':193.0,'C':167.0,'E':223.0,'Q':225.0,'G':104.0,
 'H':224.0,'I':197.0,'L':201.0,'K':236.0,'M':224.0,'F':240.0,'P':159.0,'S':155.0,
 'T':172.0,'W':285.0,'Y':263.0,'V':174.0}
SITES = {"SITE-1":[271,272,274,275], "SITE-3":[339,387,391]}
sr = ShrakeRupley(probe_radius=1.40, n_points=960)
p = MMCIFParser(QUIET=True)

def prot(model, chains):
    s = copy.deepcopy(model)
    for ch in list(s):
        if ch.id not in chains: s.detach_child(ch.id)
    for ch in list(s):
        for r in list(ch):
            if not is_aa(r, standard=True): ch.detach_child(r.id)
    return s

out = {}

# ---------- 5LJY ----------
y = p.get_structure("5LJY","structures/raw/5ljy.cif")[0]
yA = prot(y, {"A"}); sr.compute(yA, level="R")
rsa_y = {r.id[1]: (r.resname, r.sasa, 100*r.sasa/MAXASA[seq1(r.resname)]) for r in yA["A"]}
yAHL = prot(y, {"A","H","L"}); sr.compute(yAHL, level="R")
rsa_y_ab = {r.id[1]: 100*r.sasa/MAXASA[seq1(r.resname)] for r in yAHL["A"]}

# ---------- 5LJZ : monomer and symmetry-generated trimer ----------
z = p.get_structure("5LJZ","structures/raw/5ljz.cif")[0]
zA = prot(z, {"A"}); sr.compute(zA, level="R")
rsa_z = {r.id[1]: (r.resname, r.sasa, 100*r.sasa/MAXASA[seq1(r.resname)]) for r in zA["A"]}

d = MMCIF2Dict("structures/raw/5ljz.cif")
ops = []
for i, oid in enumerate(d["_pdbx_struct_oper_list.id"]):
    R = np.array([[float(d[f"_pdbx_struct_oper_list.matrix[{r}][{c}]"][i]) for c in (1,2,3)] for r in (1,2,3)])
    t = np.array([float(d[f"_pdbx_struct_oper_list.vector[{r}]"][i]) for r in (1,2,3)])
    ops.append((oid, R, t))
print("5LJZ assembly operators:", [o[0] for o in ops])

tri = prot(z, {"A"})
base = copy.deepcopy(tri["A"])
for oid, R, t in ops:
    if oid == "1": continue
    nc = copy.deepcopy(base); nc.id = "A"+oid; nc.detach_parent()
    for a in nc.get_atoms(): a.set_coord(R @ a.coord + t)
    tri.add(nc)
print("trimer chains:", [c.id for c in tri])
sr.compute(tri, level="R")
rsa_z_tri = {r.id[1]: 100*r.sasa/MAXASA[seq1(r.resname)] for r in tri["A"]}

print("\n" + "="*100)
print("CANDIDATE SITE RESIDUES  (author numbering; UniProt = author + 648)")
print(f"{'site':<8}{'auth':>5}{'UniProt':>8}  {'5LJY':<18} {'RSA_free%':>9} {'RSA+A5%':>8} | {'5LJZ':<18} {'RSA_mono%':>9} {'RSA_tri%':>9}")
rec = {}
for sname, nums in SITES.items():
    for n in nums:
        ry = rsa_y.get(n); rz = rsa_z.get(n)
        yname = f"{ry[0]} modelled" if ry else "MISSING"
        zname = f"{rz[0]} modelled" if rz else "MISSING"
        print(f"{sname:<8}{n:>5}{n+648:>8}  {yname:<18} "
              f"{ry[2]:>9.1f}" if ry else f"{sname:<8}{n:>5}{n+648:>8}  {yname:<18} {'--':>9}", end="")
        print(f" {rsa_y_ab.get(n, float('nan')):>8.1f} | {zname:<18} "
              f"{rz[2]:>9.1f} {rsa_z_tri.get(n, float('nan')):>9.1f}" if rz else f" {'--':>8} | {zname:<18} {'--':>9} {'--':>9}")
        rec[n] = dict(site=sname, auth=n, uniprot=n+648,
                      ljy_name=ry[0] if ry else None, ljy_rsa=ry[2] if ry else None,
                      ljy_rsa_with_ab=rsa_y_ab.get(n),
                      ljz_name=rz[0] if rz else None, ljz_rsa=rz[2] if rz else None,
                      ljz_rsa_trimer=rsa_z_tri.get(n))

# ---------- pairwise CA-CA ----------
def camat(chain, nums, label):
    print(f"\n--- pairwise CA-CA distance matrix, {label} (A) ---")
    present = [n for n in nums if n in [r.id[1] for r in chain] ]
    coords = {}
    for r in chain:
        if r.id[1] in nums and "CA" in r: coords[r.id[1]] = r["CA"].coord
    ks = [n for n in nums if n in coords]
    hdr = "      " + "".join(f"{k:>8}" for k in ks); print(hdr)
    mx = 0; worst=None
    for a in ks:
        line = f"{a:>6}"
        for b in ks:
            dd = float(np.linalg.norm(coords[a]-coords[b]))
            line += f"{dd:>8.1f}"
            if dd > mx: mx, worst = dd, (a,b)
        print(line)
    print(f"  max pairwise = {mx:.1f} A  ({worst[0]}-{worst[1]})   "
          f"{'>>> EXCEEDS 25 A: NOT co-targetable by one miniprotein' if mx>25 else 'within 25 A: co-targetable'}")
    return mx, worst

summary_geo = {}
for sname, nums in SITES.items():
    summary_geo[(sname,"5LJY")] = camat(yA["A"], nums, f"{sname} in 5LJY chain A")
    summary_geo[(sname,"5LJZ")] = camat(zA["A"], nums, f"{sname} in 5LJZ chain A")

# cross-site
allnums = SITES["SITE-1"]+SITES["SITE-3"]
camat(yA["A"], allnums, "SITE-1 + SITE-3 combined, 5LJY chain A")

json.dump({str(k): {kk:(float(vv) if isinstance(vv,(np.floating,float)) and vv is not None else vv)
                    for kk,vv in v.items()} for k,v in rec.items()},
          open("structures/raw/_sites.json","w"), indent=1, default=str)
