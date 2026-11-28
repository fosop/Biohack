import sys
from Bio.PDB.MMCIF2Dict import MMCIF2Dict

for cif in sys.argv[1:]:
    d = MMCIF2Dict(cif)
    print("=" * 70)
    print("FILE:", cif)
    for k in ("_entry.id", "_struct.title", "_exptl.method",
              "_refine.ls_d_res_high", "_reflns.d_resolution_high",
              "_struct_keywords.pdbx_keywords", "_pdbx_database_status.recvd_initial_deposition_date",
              "_symmetry.space_group_name_H-M", "_cell.length_a"):
        if k in d:
            print(f"  {k}: {d[k]}")
    print("  -- citation --")
    for k in ("_citation.title", "_citation.journal_abbrev", "_citation.journal_volume",
              "_citation.page_first", "_citation.year", "_citation.pdbx_database_id_PubMed",
              "_citation.pdbx_database_id_DOI"):
        if k in d:
            print(f"  {k}: {d[k]}")
    if "_citation_author.name" in d:
        print("  authors:", "; ".join(d["_citation_author.name"][:8]))
    print("  -- entities --")
    eids = d.get("_entity.id", [])
    for i, e in enumerate(eids):
        print(f"   entity {e}: type={d['_entity.type'][i]} "
              f"desc={d.get('_entity.pdbx_description',['?']*len(eids))[i]} "
              f"nchains={d.get('_entity.pdbx_number_of_molecules',['?']*len(eids))[i]}")
    print("  -- struct_ref --")
    if "_struct_ref.id" in d:
        for i, r in enumerate(d["_struct_ref.id"]):
            print(f"   ref {r}: db={d['_struct_ref.db_name'][i]} "
                  f"acc={d['_struct_ref.pdbx_db_accession'][i]} "
                  f"entity={d['_struct_ref.entity_id'][i]} "
                  f"seq_align_beg={d.get('_struct_ref.seq_align_beg',['?'])[i] if '_struct_ref.seq_align_beg' in d else '?'}")
    print("  -- struct_ref_seq (author numbering <-> db numbering) --")
    if "_struct_ref_seq.align_id" in d:
        n = len(d["_struct_ref_seq.align_id"])
        for i in range(n):
            print(f"   align {d['_struct_ref_seq.align_id'][i]}: "
                  f"ref={d['_struct_ref_seq.ref_id'][i]} "
                  f"chain={d['_struct_ref_seq.pdbx_strand_id'][i]} "
                  f"auth {d['_struct_ref_seq.pdbx_auth_seq_align_beg'][i]}-{d['_struct_ref_seq.pdbx_auth_seq_align_end'][i]} "
                  f"| label {d['_struct_ref_seq.seq_align_beg'][i]}-{d['_struct_ref_seq.seq_align_end'][i]} "
                  f"| db {d['_struct_ref_seq.db_align_beg'][i]}-{d['_struct_ref_seq.db_align_end'][i]}")
