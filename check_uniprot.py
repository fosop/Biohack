import json
j=json.load(open("structures/ref/P08668_features.json"))
print("UniProt:", j["primaryAccession"], j.get("uniProtkbId"), "length", j["sequence"]["length"])
for f in j.get("features", []):
    loc=f["location"]; s=loc["start"]["value"]; e=loc["end"]["value"]
    if f["type"] in ("Chain","Carbohydrate","Transmembrane","Topological domain"):
        desc=f.get("description","")
        inGc = (649 <= s <= 1105)
        print(f"  {f['type']:<20} {s}-{e}  {desc[:60]:<60} {'[in Gc 649-1105]' if inGc else ''}")
