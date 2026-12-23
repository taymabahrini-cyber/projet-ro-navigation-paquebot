import json
from datetime import datetime
from getpass import getpass
from neo4j import GraphDatabase

# Les identifiants sont demandés ici, dans le terminal : ils ne sont écrits dans aucun fichier.
uri = input("URI : ").strip()
user = input("Utilisateur : ").strip()
pwd = getpass("Mot de passe (il reste invisible quand tu tapes) : ").strip()

REQUETES = {
    "navire": "MATCH (s:Ship) RETURN properties(s) AS p",
    "ports": "MATCH (p:Port) RETURN p.titre AS nom, p.lat AS lat, p.lon AS lon",
    "zones": """MATCH (z:WeatherZone) RETURN z.titre AS zone, z.lat AS lat,
                z.lon AS lon, z.vague_max AS vague, z.vent_max AS vent""",
    "regles": """MATCH (l:Leg)-[:SUBJECT_TO]->(r:Regulation)
                 RETURN l.titre AS troncon, r.titre AS regle ORDER BY troncon""",
    "noeuds": "MATCH (n) RETURN labels(n)[0] AS type, count(n) AS nombre ORDER BY nombre DESC",
    "relations": "MATCH ()-[r]->() RETURN type(r) AS relation, count(r) AS nombre ORDER BY nombre DESC",
}

driver = GraphDatabase.driver(uri, auth=(user, pwd))
export = {"date_export": datetime.now().strftime("%d/%m/%Y à %H:%M")}
for nom, q in REQUETES.items():
    export[nom] = [r.data() for r in driver.execute_query(q).records]
driver.close()

with open("neo4j_snapshot.json", "w", encoding="utf-8") as f:
    json.dump(export, f, ensure_ascii=False, indent=2, default=str)

print("Export terminé le", export["date_export"])
for nom in REQUETES:
    print(" -", nom, ":", len(export[nom]), "ligne(s)")
print("Nœuds au total :", sum(l["nombre"] for l in export["noeuds"]))
print("Relations au total :", sum(l["nombre"] for l in export["relations"]))