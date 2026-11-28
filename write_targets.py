import warnings; warnings.filterwarnings("ignore")
from Bio.PDB import MMCIFParser, PDBIO, Select
from Bio.PDB.Polypeptide import is_aa

class ChainAProteinOnly(Select):
    def accept_model(self, model): return model.id == 0
    def accept_chain(self, chain): return chain.id == "A"
    def accept_residue(self, residue):
        if residue.id[0] != " ": return 0      # drops waters (W) and all HETATM
        return 1 if is_aa(residue, standard=True) else 0
    def accept_atom(self, atom):
        return 0 if atom.element == "H" else (0 if atom.is_disordered() and atom.get_altloc() not in (" ","A") else 1)

p = MMCIFParser(QUIET=True); io = PDBIO()
for cif, pid, out in (("structures/raw/5ljy.cif","5LJY","structures/target_5ljy_chainA.pdb"),
                      ("structures/raw/5ljz.cif","5LJZ","structures/target_5ljz_chainA.pdb")):
    st = p.get_structure(pid, cif)
    io.set_structure(st)
    io.save(out, select=ChainAProteinOnly(), preserve_atom_numbering=False)
    # verify
    from Bio.PDB import PDBParser
    v = PDBParser(QUIET=True).get_structure("v", out)
    chains = [c.id for c in v[0]]
    res = [r for c in v[0] for r in c]
    aas = [r for r in res if is_aa(r, standard=True)]
    het = [r for r in res if r.id[0] != " "]
    nums = sorted(r.id[1] for r in aas)
    import numpy as np
    print(f"{out}")
    print(f"   chains={chains}  residues={len(aas)}  hetero/water={len(het)}  "
          f"atoms={sum(1 for a in v.get_atoms())}")
    print(f"   author numbering preserved: {nums[0]}..{nums[-1]}   under 750 residues: {len(aas)<750}")
    gaps=[(a+1,b-1) for a,b in zip(nums,nums[1:]) if b-a>1]
    print(f"   gaps retained (numbering unaltered): {gaps}")
