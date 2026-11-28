import warnings; warnings.filterwarnings("ignore")
import numpy as np, re, copy
from Bio.PDB import MMCIFParser
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1

OFF=648; SITES={"SITE-1":[271,272,274,275],"SITE-3":[339,387,391]}
EPI=[78,82,83,84,85,86,93,94,95,96,97,98,100,101,102,135,136,137,138,139,141,232,234,235]
p=MMCIFParser(QUIET=True)
d=MMCIF2Dict("structures/raw/5ljy.cif")
i=d["_entity_poly.entity_id"].index("1")
seqres=d["_entity_poly.pdbx_seq_one_letter_code_can"][i].replace("\n","")
gc=seqres[:457]

print("N-X-S/T SEQUONS (X != P) in Gc construct, author numbering 1-457")
sequons=[]
for m in re.finditer(r"(?=N[^P][ST])", gc):
    n=m.start()+1
    sequons.append(n)
    print(f"  Asn{n:<4} (UniProt {n+OFF})  motif {gc[n-1:n+2]}")
print(f"  total sequons: {len(sequons)} -> {sequons}")

# modelled sugars
print("\nMODELLED CARBOHYDRATE RESIDUES")
for cif,pid in (("structures/raw/5ljy.cif","5LJY"),("structures/raw/5ljz.cif","5LJZ")):
    st=p.get_structure(pid,cif)[0]
    dd=MMCIF2Dict(cif)
    print(f"  {pid}:")
    sug=[]
    for ch in st:
        for r in ch:
            if r.resname in ("NAG","FUL","FUC","BMA","MAN","NDG"):
                sug.append((ch.id,r))
                print(f"    {r.resname} chain {ch.id} resseq {r.id[1]}  atoms={len(r)}")
    if not sug: print("    none")
    # linkage from struct_conn
    if "_struct_conn.conn_type_id" in dd:
        for k in range(len(dd["_struct_conn.conn_type_id"])):
            if dd["_struct_conn.conn_type_id"][k] in ("covale",):
                a=(dd["_struct_conn.ptnr1_auth_asym_id"][k], dd["_struct_conn.ptnr1_label_comp_id"][k], dd["_struct_conn.ptnr1_auth_seq_id"][k], dd["_struct_conn.ptnr1_label_atom_id"][k])
                b=(dd["_struct_conn.ptnr2_auth_asym_id"][k], dd["_struct_conn.ptnr2_label_comp_id"][k], dd["_struct_conn.ptnr2_auth_seq_id"][k], dd["_struct_conn.ptnr2_label_atom_id"][k])
                print(f"    covalent link: {a[1]}{a[2]}({a[0]}).{a[3]} -- {b[1]}{b[2]}({b[0]}).{b[3]}")

# distances from site residues to sequons and glycans
print("\n" + "="*104)
print("DISTANCE FROM CANDIDATE / EPITOPE RESIDUES TO NEAREST SEQUON AND NEAREST MODELLED GLYCAN")
for cif,pid in (("structures/raw/5ljy.cif","5LJY"),("structures/raw/5ljz.cif","5LJZ")):
    st=p.get_structure(pid,cif)[0]
    A=st["A"]
    res={r.id[1]:r for r in A if is_aa(r,standard=True)}
    seq_present=[n for n in sequons if n in res]
    gly=[r for ch in st for r in ch if r.resname in ("NAG","FUL","FUC","BMA","MAN","NDG")]
    gatoms=np.array([a.coord for aa in gly for a in aa]) if gly else None
    gowner=[f"{aa.resname}{aa.id[1]}" for aa in gly for a in aa] if gly else []
    print(f"\n  --- {pid} chain A --- sequon Asn modelled: {seq_present}; "
          f"sequons NOT modelled: {[n for n in sequons if n not in res]}")
    print(f"  {'patch':<8}{'res':>5}  {'nearest sequon Asn (min heavy-atom dist)':<44}{'nearest modelled glycan atom':<34}")
    for label,nums in list(SITES.items())+[("A5-epi",EPI)]:
        for n in nums:
            if n not in res:
                print(f"  {label:<8}{n:>5}  {'residue not modelled':<44}"); continue
            ac=np.array([a.coord for a in res[n]])
            best=(1e9,None)
            for s in seq_present:
                sc=np.array([a.coord for a in res[s]])
                dmin=float(np.linalg.norm(ac[:,None,:]-sc[None,:,:],axis=2).min())
                if dmin<best[0]: best=(dmin,s)
            gtxt="no glycan modelled"
            if gatoms is not None:
                dm=np.linalg.norm(ac[:,None,:]-gatoms[None,:,:],axis=2)
                j=int(np.unravel_index(dm.argmin(),dm.shape)[1])
                gtxt=f"{gowner[j]} at {dm.min():.1f} A"
            warn=" <-- GLYCAN-PROXIMAL" if best[0]<10 else ""
            print(f"  {label:<8}{n:>5}  Asn{best[1]:<5} {best[0]:>6.1f} A{'':<24}{gtxt:<34}{warn}")
        if label=="A5-epi": break
