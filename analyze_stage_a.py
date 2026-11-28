import sys, json
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB import MMCIFParser
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1
import warnings; warnings.filterwarnings("ignore")

uni = "".join(l.strip() for l in open("structures/ref/P08668.fasta") if not l.startswith(">"))
print("UniProt P08668 length:", len(uni))

for cif, pid in (("structures/raw/5ljy.cif","5LJY"), ("structures/raw/5ljz.cif","5LJZ")):
    d = MMCIF2Dict(cif)
    print("\n" + "="*72); print(pid)
    # assemblies
    if "_pdbx_struct_assembly.id" in d:
        for i,a in enumerate(d["_pdbx_struct_assembly.id"]):
            print(f"  assembly {a}: {d['_pdbx_struct_assembly.details'][i]} "
                  f"oligomeric={d['_pdbx_struct_assembly.oligomeric_details'][i]}")
    if "_pdbx_struct_assembly_gen.assembly_id" in d:
        for i,a in enumerate(d["_pdbx_struct_assembly_gen.assembly_id"]):
            print(f"    gen asm {a}: oper={d['_pdbx_struct_assembly_gen.oper_expression'][i]} "
                  f"asym={d['_pdbx_struct_assembly_gen.asym_id_list'][i]}")
    # ref_seq_dif
    if "_struct_ref_seq_dif.align_id" in d:
        n=len(d["_struct_ref_seq_dif.align_id"])
        print("  SEQ DIFFERENCES vs database:")
        for i in range(n):
            print(f"    chain {d['_struct_ref_seq_dif.pdbx_pdb_strand_id'][i]} "
                  f"auth {d['_struct_ref_seq_dif.pdbx_auth_seq_num'][i]} "
                  f"model={d['_struct_ref_seq_dif.mon_id'][i]} db={d['_struct_ref_seq_dif.db_mon_id'][i]} "
                  f"details={d['_struct_ref_seq_dif.details'][i]}")
    else:
        print("  SEQ DIFFERENCES vs database: none recorded")
    # SEQRES per entity
    if "_entity_poly.entity_id" in d:
        for i,e in enumerate(d["_entity_poly.entity_id"]):
            s = d["_entity_poly.pdbx_seq_one_letter_code_can"][i].replace("\n","")
            print(f"  entity {e} strands={d['_entity_poly.pdbx_strand_id'][i]} SEQRES len={len(s)}")
            if e == "1":
                # verify numbering offset by locating SEQRES in UniProt
                idx = uni.find(s)
                print(f"    Gc SEQRES found in UniProt at 1-based position: {idx+1 if idx>=0 else 'NOT EXACT MATCH'}")
                if idx >= 0:
                    print(f"    => UniProt range {idx+1}-{idx+len(s)}; offset (UniProt - author) = {idx+1-1}")
                print(f"    first20={s[:20]} last20={s[-20:]}")

    # modelled residues
    st = MMCIFParser(QUIET=True).get_structure(pid, cif)
    m = st[0]
    total_model = 0
    for ch in m:
        aas = [r for r in ch if is_aa(r, standard=True)]
        het = [r for r in ch if not is_aa(r, standard=True) and r.id[0] != "W"]
        wat = [r for r in ch if r.id[0] == "W"]
        total_model += len(aas)
        if aas:
            nums = [r.id[1] for r in aas]
            print(f"  chain {ch.id}: {len(aas)} aa modelled, auth range {min(nums)}..{max(nums)}, "
                  f"het={len(het)}, waters={len(wat)}")
        else:
            print(f"  chain {ch.id}: 0 aa, het={len(het)} ({sorted(set(r.resname for r in het))}), waters={len(wat)}")
    print(f"  TOTAL amino acids modelled (all chains): {total_model}")
