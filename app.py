import ast
import html
import json
import time
import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from neo4j import GraphDatabase

st.set_page_config(page_title="Aide à la navigation", layout="wide")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, p, label { font-family: 'Poppins', sans-serif; }

.hero {
    background: linear-gradient(120deg, #06233d 0%, #0b3c5d 45%, #1d8fa8 100%);
    color: white; padding: 28px 34px; border-radius: 18px; margin-bottom: 22px;
    box-shadow: 0 8px 24px rgba(6, 35, 61, .35);
}
.hero h1 { color: white; margin: 0; font-size: 2rem; font-weight: 700; border: none; padding: 0; }
.hero p  { color: #bfe6ef; margin: 6px 0 0 0; font-size: 1rem; }
.badge {
    display: inline-block; background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.35);
    border-radius: 20px; padding: 3px 12px; margin: 10px 8px 0 0; font-size: .8rem; color: #fff;
}

[data-testid="stMetric"] {
    background: white; border-radius: 14px; padding: 16px 20px;
    border-top: 5px solid #1d8fa8; box-shadow: 0 4px 14px rgba(11, 60, 93, .12);
    transition: transform .2s ease, box-shadow .2s ease;
}
[data-testid="stMetric"]:hover { transform: translateY(-4px); box-shadow: 0 10px 22px rgba(11, 60, 93, .22); }
[data-testid="stMetricLabel"] { color: #5b7a88; }
[data-testid="stMetricValue"] { color: #06233d; font-weight: 700; }

h2, h3 { color: #0b3c5d; border-left: 6px solid #1d8fa8; padding-left: 12px; margin-top: 1.2rem; }

[data-testid="stSidebar"] { background: linear-gradient(180deg, #06233d, #0b3c5d); }
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p { color: #e8f6fa; }
[data-testid="stSidebar"] h3 { font-size: 1.15rem; margin-top: .6rem; }

.fiche { width: 100%; border-collapse: collapse; font-size: .85rem; margin-bottom: 8px; }
.fiche td { padding: 6px 4px; border-bottom: 1px solid rgba(255,255,255,.18); color: #e8f6fa; }
.fiche td:first-child { color: #8fd3e3; }
.fiche td:last-child { text-align: right; font-weight: 600; }

[data-testid="stAlert"] { border-radius: 12px; }
iframe, [data-testid="stDataFrame"] { border-radius: 14px; }
.block-container { padding-top: 2rem; }
</style>

<div class="hero">
  <h1>🚢 Aide à la navigation d'un paquebot en Méditerranée</h1>
  <p>Optimisation du plan de navigation : coût, CO₂, durée et confort</p>
  <span class="badge">Recherche Opérationnelle · ESSAI</span>
  <span class="badge">Graphe Neo4j</span>
  <span class="badge">Optimisation NetworkX</span>
</div>
""", unsafe_allow_html=True)

# Identifiants : dans les « secrets » en ligne, à saisir à la main en local
try:
    uri = st.secrets["neo4j"]["uri"]
    user = st.secrets["neo4j"]["user"]
    pwd = st.secrets["neo4j"]["password"]
    auto = True
except Exception:
    uri = user = pwd = ""
    auto = False

if not auto:
    rempli = all(st.session_state.get(k) for k in ("uri", "user", "pwd"))
    with st.sidebar.expander("🔌 Connexion Neo4j (test local)", expanded=not rempli):
        uri = st.text_input("URI", key="uri")
        user = st.text_input("Utilisateur", key="user")
        pwd = st.text_input("Mot de passe", type="password", key="pwd")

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

@st.cache_data(ttl=600, show_spinner="Lecture de la base Neo4j…")
def lire_neo4j(uri, user, pwd):
    """Lit les données dans Neo4j. Lève une erreur si la base ne répond pas."""
    drv = GraphDatabase.driver(uri, auth=(user, pwd), connection_timeout=5,
                               connection_acquisition_timeout=5,
                               max_transaction_retry_time=1)
    try:
        res = {nom: [r.data() for r in drv.execute_query(q).records]
               for nom, q in REQUETES.items()}
    finally:
        drv.close()
    if not res["navire"]:
        raise RuntimeError("Base vide ou mauvaise instance")
    return res

def lire_copie():
    """Copie des données exportée depuis Neo4j (neo4j_snapshot.json)."""
    try:
        with open("neo4j_snapshot.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None

# Neo4j en direct si possible, sinon copie exportée de Neo4j
donnees, source, raison = None, "copie", "sans_identifiants"
if uri and user and pwd:
    cle = hash((uri, user, pwd))
    ko = st.session_state.get("ko")
    if ko and ko[0] == cle and ko[1] > time.time():
        raison = "panne"
    else:
        try:
            donnees = lire_neo4j(uri.strip(), user.strip(), pwd.strip())
            source = "direct"
        except Exception:
            st.session_state["ko"] = (cle, time.time() + 60)
            raison = "panne"
if donnees is None:
    donnees = lire_copie()
    if donnees is None:
        st.info("Ouvre « Connexion Neo4j » dans le panneau de gauche et saisis tes identifiants.")
        st.stop()

if source == "direct":
    st.caption("🟢 Données lues en direct dans Neo4j.")
elif raison == "panne":
    st.info("Neo4j ne répond pas pour le moment (l'instance gratuite est probablement en pause). "
            f"Les données affichées viennent de la copie exportée de Neo4j le {donnees.get('date_export', '?')}.")
else:
    st.info("Mode copie : données exportées de Neo4j le "
            f"{donnees.get('date_export', '?')}. Saisis tes identifiants pour lire Neo4j en direct.")

legs = pd.read_csv("legs.csv")
plans = pd.read_csv("plans.csv")
scen = pd.read_csv("scenarios.csv")

navire = donnees["navire"][0]["p"]
navire = {k: navire[k] for k in ["name", "imo", "class", "length_m", "beam_m", "draft_m",
          "gross_tonnage", "passengers", "v_service_kn", "v_max_kn"] if k in navire}
ports = pd.DataFrame(donnees["ports"])
zones = pd.DataFrame(donnees["zones"])
regles = pd.DataFrame(donnees["regles"])
noeuds = pd.DataFrame(donnees["noeuds"])
relations = pd.DataFrame(donnees["relations"])

# ---------- Fenêtre « graphe de connaissances » ----------
@st.dialog("Le graphe de connaissances", width="large")
def fenetre_graphe():
    onglet1, onglet2, onglet3 = st.tabs(["Schéma", "Contenu de la base", "Requêtes Cypher"])
    with onglet1:
        st.image("graphe_neo4j.png", caption="Graphe Neo4j de la croisière : ports, tronçons, zones météo, règlements, route et navire")
        st.markdown("""
- **Violet** : les ports
- **Jaune** : les tronçons L1 à L5
- **Bleu clair** : les zones météo
- **Orange** : les réglementations (limite soufre ECA, quotas CO₂ EU ETS)
- **Turquoise** : la croisière (route)
- **Rouge** : le navire
""")
    with onglet2:
        k1, k2 = st.columns(2)
        k1.metric("Nœuds", int(noeuds.nombre.sum()))
        k2.metric("Relations", int(relations.nombre.sum()))
        col_n, col_r = st.columns(2)
        col_n.caption("Nœuds par type")
        col_n.dataframe(noeuds, hide_index=True)
        col_r.caption("Relations par type")
        col_r.dataframe(relations, hide_index=True)
    with onglet3:
        st.code("""MATCH (s:Ship) RETURN properties(s) AS p

MATCH (p:Port) RETURN p.titre AS nom, p.lat AS lat, p.lon AS lon

MATCH (z:WeatherZone) RETURN z.titre AS zone, z.lat AS lat, z.lon AS lon,
       z.vague_max AS vague, z.vent_max AS vent

MATCH (l:Leg)-[:SUBJECT_TO]->(r:Regulation)
RETURN l.titre AS troncon, r.titre AS regle ORDER BY troncon""", language="sql")

# ---------- Barre latérale : fiche navire + graphe ----------
NOMS = {"name": "Nom", "imo": "IMO", "class": "Classe", "length_m": "Longueur (m)",
        "beam_m": "Largeur (m)", "draft_m": "Tirant d'eau (m)", "gross_tonnage": "Jauge brute",
        "passengers": "Passagers", "v_service_kn": "Vitesse de service (kn)",
        "v_max_kn": "Vitesse max (kn)"}
fiche = "".join(f"<tr><td>{NOMS.get(k, k)}</td><td>{html.escape(str(v))}</td></tr>"
                for k, v in navire.items())
with st.sidebar:
    st.markdown("### 🚢 Fiche navire")
    st.markdown(f'<table class="fiche">{fiche}</table>', unsafe_allow_html=True)
    st.markdown("### 🕸️ Graphe de connaissances")
    st.image("graphe_neo4j.png")
    if st.button("🔍 Agrandir et explorer le graphe"):
        fenetre_graphe()

# ---------- Page principale ----------
choix = st.selectbox("Scénario", scen.scenario)
s = scen[scen.scenario == choix].iloc[0]
c = st.columns(4)
c[0].metric("Coût carburant + ETS", f"{s.cout_eur:,.0f} €".replace(",", " "))
c[1].metric("CO2", f"{s.co2_t:.0f} t")
c[2].metric("Durée totale", f"{s.heures_total:.0f} h")
c[3].metric("Inconfort moyen (m²)", f"{s.inconfort_moyen:.2f}")

gauche, droite = st.columns([2, 1])
with gauche:
    st.subheader("Carte")
    carte = folium.Map(location=[40, 7], zoom_start=6, attr="Tiles © Esri",
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}")
    for leg in legs.itertuples():
        folium.PolyLine(ast.literal_eval(leg.trace), weight=3,
                        tooltip=f"{leg.depart} - {leg.arrivee}").add_to(carte)
    for p in ports.itertuples():
        folium.Marker([p.lat, p.lon], tooltip=p.nom).add_to(carte)
    for z in zones.itertuples():
        folium.CircleMarker([z.lat, z.lon], radius=6, fill=True,
            color="red" if z.vague > 2 or z.vent > 25 else "lightgreen",
            tooltip=f"{z.zone} : vagues {z.vague} m, vent {z.vent} kn").add_to(carte)
    components.html(carte.get_root().render(), height=500)
with droite:
    st.subheader("Alertes météo")
    alertes = zones[(zones.vague > 2) | (zones.vent > 25)]
    for z in alertes.itertuples():
        st.warning(f"{z.zone} : vagues {z.vague} m, vent {z.vent} kn")
    if alertes.empty:
        st.success("Aucune alerte")

st.subheader("Plan de navigation")
plan = plans[plans.scenario == choix].merge(legs[["leg_id", "depart", "arrivee"]],
                                            left_on="leg", right_on="leg_id")
st.dataframe(plan[["leg", "depart", "arrivee", "v", "t0", "duree", "vague_max"]], hide_index=True)

st.subheader("Réglementations par tronçon")
st.dataframe(regles, hide_index=True)

st.subheader("Comparaison des scénarios")
a, b, d = st.columns(3)
for col, champ, titre in [(a, "cout_eur", "Coût (€)"), (b, "heures_total", "Durée (h)"),
                          (d, "inconfort_moyen", "Inconfort moyen (m²)")]:
    col.caption(titre)
    col.bar_chart(scen.set_index("scenario")[champ])