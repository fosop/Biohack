import sys, os
from Bio.PDB import PDBList
out = sys.argv[1]
pl = PDBList(server="https://files.rcsb.org", verbose=True)
for pdbid in ("5LJY", "5LJZ"):
    for fmt in ("pdb", "mmCif"):
        p = pl.retrieve_pdb_file(pdbid, pdir=out, file_format=fmt, overwrite=True)
        print(pdbid, fmt, p, os.path.getsize(p) if os.path.exists(p) else "MISSING")
