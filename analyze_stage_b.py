import warnings; warnings.filterwarnings("ignore")
from Bio.PDB.MMCIF2Dict import MMCIF2Dict
from Bio.PDB import MMCIFParser
from Bio.PDB.Polypeptide import is_aa
from Bio.SeqUtils import seq1

uni = "".join(l.strip() for l in open("structures/ref/P08668.fasta") if not l.startswith(">"))
OFF = 648  # hypothesis: UniProt = author + 648

for cif, pid in (("structures/raw/5ljy.cif","5LJY"), ("structures/raw/5ljz.cif","5LJZ")):
    d = MMCIF2Dict(cif)
    print("="*72); print(pid)
    i = d["_entity_poly.entity_id"].index("1")
    seqres = d["_entity_poly.pdbx_seq_one_letter_code_can"][i].replace("\n","")
    gc = seqres[:457]
    unigc = uni[OFF:OFF+457]
    print(f"  SEQRES total {len(seqres)}; Gc part (auth 1-457) vs UniProt {OFF+1}-{OFF+457}")
    print(f"  exact match: {gc == unigc}")
    mism = [(k+1, gc[k], unigc[k]) for k in range(457) if gc[k] != unigc[k]]
    print(f"  mismatches: {[(a, f'{b}->{c}') for a,b,c in mism] if mism else 'none'}")
    print(f"  tag (auth 458-{len(seqres)}): {seqres[457:]}")

    st = MMCIFParser(QUIET=True).get_structure(pid, cif)
    for ch in st[0]:
        res = [r for r in ch if is_aa(r, standard=True)]
        if not res: continue
        nums = sorted(r.id[1] for r in res)
        icodes = sorted(set(r.id[2] for r in res))
        print(f"\n  -- chain {ch.id}: {len(res)} residues, {nums[0]}..{nums[-1]}, icodes={icodes}")
        # gaps inside the observed range
        gaps = []
        for a, b in zip(nums, nums[1:]):
            if b - a > 1:
                gaps.append((a+1, b-1))
        if ch.id == "A":
            # unmodelled N/C termini relative to the Gc construct (1-457)
            print(f"     N-term unmodelled: 1..{nums[0]-1}" if nums[0] > 1 else "     N-term: complete from 1")
            print(f"     C-term unmodelled (within Gc 1-457): {nums[-1]+1}..457" if nums[-1] < 457 else "     C-term: Gc complete to 457")
            print(f"     entire expression tag 458-{len(seqres)} unmodelled: "
                  f"{not any(n>=458 for n in nums)}")
        print(f"     internal gaps: {len(gaps)}")
        for g0, g1 in gaps:
            n = g1 - g0 + 1
            sub = gc[g0-1:g1] if ch.id=="A" and g1 <= 457 else ""
            print(f"       {g0}-{g1}  ({n} res)   UniProt {g0+OFF}-{g1+OFF}   seq={sub}")
