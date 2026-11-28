import warnings; warnings.filterwarnings("ignore")
import numpy as np, copy, json, re
from Bio.PDB import MMCIFParser
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB.SASA import ShrakeRupley
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1

MAXASA = {'A':129.0,'R':274.0,'N':195.0,'D':193.0,'C':167.0,'E':223.0,'Q':225.0,'G':104.0,
 'H':224.0,'I':197.0,'L':201.0,'K':236.0,'M':224.0,'F':240.0,'P':159.0,'S':155.0,
 'T':172.0,'W':285.0,'Y':263.0,'V':174.0}
SITES={"SITE-1":[271,272,274,275],"SITE-3":[339,387,391]}
EPI=[78,82,83,84,85,86,93,94,95,96,97,98,100,101,102,135,136,137,138,139,141,232,234,235]
sr=ShrakeRupley(probe_radius=1.40,n_points=960); p=MMCIFParser(QUIET=True)

def prot(model, chains):
    s=copy.deepcopy(model)
    for ch in list(s):
        if ch.id not in chains: s.detach_child(ch.id)
    for ch in list(s):
        for r in list(ch):
            if not is_aa(r,standard=True): ch.detach_child(r.id)
    return s

z=p.get_structure("5LJZ","structures/raw/5ljz.cif")[0]
zA=prot(z,{"A"}); sr.compute(zA,level="R")
rsa_mono={r.id[1]:100*r.sasa/MAXASA[seq1(r.resname)] for r in zA["A"]}
d=MMCIF2Dict("structures/raw/5ljz.cif")
ops=[]
for i,oid in enumerate(d["_pdbx_struct_oper_list.id"]):
    R=np.array([[float(d[f"_pdbx_struct_oper_list.matrix[{r}][{c}]"][i]) for c in (1,2,3)] for r in (1,2,3)])
    t=np.array([float(d[f"_pdbx_struct_oper_list.vector[{r}]"][i]) for r in (1,2,3)])
    ops.append((oid,R,t))
tri=prot(z,{"A"}); base=copy.deepcopy(tri["A"])
for oid,R,t in ops:
    if oid=="1": continue
    nc=copy.deepcopy(base); nc.id="A"+oid; nc.detach_parent()
    for a in nc.get_atoms(): a.set_coord(R@a.coord+t)
    tri.add(nc)
sr.compute(tri,level="R")
rsa_tri={r.id[1]:100*r.sasa/MAXASA[seq1(r.resname)] for r in tri["A"]}

print("A5 EPITOPE ACCESSIBILITY IN THE POST-FUSION STATE (5LJZ)")
print(f"{'auth':>5}{'res':>5}{'RSA_mono%':>11}{'RSA_trimer%':>13}{'occluded_by_trimer':>20}")
occ=0
for n in EPI:
    if n not in rsa_mono: print(f"{n:>5}{'MISSING':>5}"); continue
    dd=rsa_mono[n]-rsa_tri[n]
    flag="YES" if dd>10 else ""
    if dd>10: occ+=1
    print(f"{n:>5}{seq1(zA['A'][n].resname):>5}{rsa_mono[n]:>11.1f}{rsa_tri[n]:>13.1f}{flag:>20}")
ev=[rsa_tri[n] for n in EPI if n in rsa_tri]
print(f"  epitope mean RSA: monomer {np.mean([rsa_mono[n] for n in EPI if n in rsa_mono]):.1f}% "
      f"-> trimer {np.mean(ev):.1f}%; residues losing >10% RSA to trimer contacts: {occ}/{len(EPI)}")
print(f"  epitope residues still exposed (RSA_trimer > 20%): "
      f"{sorted(n for n in EPI if rsa_tri.get(n,0)>20)}")

print("\n" + "="*90)
print("SITE-3 NEIGHBOURHOOD COMPOSITION (why the local fit fails)")
y=p.get_structure("5LJY","structures/raw/5ljy.cif")[0]["A"]
Y={r.id[1]:r for r in y if is_aa(r,standard=True) and "CA" in r}
Z={r.id[1]:r for r in zA["A"] if "CA" in r}
common=sorted(set(Y)&set(Z))
for label,nums in SITES.items():
    cen_post=np.mean([Z[n]["CA"].coord for n in nums],axis=0)
    cen_pre =np.mean([Y[n]["CA"].coord for n in nums],axis=0)
    nb_post=sorted(n for n in common if np.linalg.norm(Z[n]["CA"].coord-cen_post)<12)
    nb_pre =sorted(n for n in common if np.linalg.norm(Y[n]["CA"].coord-cen_pre )<12)
    def segs(ns):
        ns=sorted(ns); out=[]; s=ns[0]; pv=ns[0]
        for q in ns[1:]:
            if q!=pv+1: out.append((s,pv)); s=q
            pv=q
        out.append((s,pv)); return ", ".join(f"{a}-{b}" if a!=b else f"{a}" for a,b in out)
    print(f"\n  {label}")
    print(f"    PRE  (5LJY) neighbours within 12 A: {len(nb_pre)} res -> {segs(nb_pre)}")
    print(f"    POST (5LJZ) neighbours within 12 A: {len(nb_post)} res -> {segs(nb_post)}")
    print(f"    shared neighbours: {len(set(nb_pre)&set(nb_post))} / union {len(set(nb_pre)|set(nb_post))} "
          f"= {100*len(set(nb_pre)&set(nb_post))/len(set(nb_pre)|set(nb_post)):.0f}% environment conserved")
    # does the post neighbourhood include symmetry-mate (other trimer chain) contacts?
    other=[a for cid in ("A2","A3") for r in tri[cid] for a in r]
    oc=np.array([a.coord for a in other])
    for n in nums:
        ac=np.array([a.coord for a in zA["A"][n]])
        md=np.linalg.norm(ac[:,None,:]-oc[None,:,:],axis=2).min()
        print(f"      res {n}: min distance to neighbouring trimer subunit = {md:.1f} A")
