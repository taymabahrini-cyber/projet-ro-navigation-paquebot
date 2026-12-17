import ast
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
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p { color: #e8f6fa; }
[data-testid="stSidebar"] [data-testid="stAlert"] * { color: #0b3c5d !important; }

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
try:
    uri = st.secrets["neo4j"]["uri"]
    user = st.secrets["neo4j"]["user"]
    pwd = st.secrets["neo4j"]["password"]
    auto = True
except Exception:
    uri = user = pwd = ""
    auto = False

with st.sidebar:
    st.header("Connexion Neo4j")
    if auto:
        st.success("Connecté à la base Neo4j de l'application.")
    else:
        uri = st.text_input("URI")
        user = st.text_input("Utilisateur")
        pwd = st.text_input("Mot de passe", type="password")

if not (uri and user and pwd):
    st.info("Saisis tes identifiants Neo4j dans le panneau de gauche.")
    st.stop()

@st.cache_resource
def connexion(uri, user, pwd):
    return GraphDatabase.driver(uri, auth=(user, pwd))

driver = connexion(uri.strip(), user.strip(), pwd.strip())

def requete(q):
    return pd.DataFrame([r.data() for r in driver.execute_query(q).records])

legs = pd.read_csv("legs.csv")
plans = pd.read_csv("plans.csv")
scen = pd.read_csv("scenarios.csv")

navire = requete("MATCH (s:Ship) RETURN properties(s) AS p").p.iloc[0]
navire = {k: navire[k] for k in ["name", "imo", "class", "length_m", "beam_m", "draft_m",
          "gross_tonnage", "passengers", "v_service_kn", "v_max_kn"] if k in navire}
ports = requete("MATCH (p:Port) RETURN p.titre AS nom, p.lat AS lat, p.lon AS lon")
zones = requete("""MATCH (z:WeatherZone) RETURN z.titre AS zone, z.lat AS lat,
                   z.lon AS lon, z.vague_max AS vague, z.vent_max AS vent""")
regles = requete("""MATCH (l:Leg)-[:SUBJECT_TO]->(r:Regulation)
                    RETURN l.titre AS troncon, r.titre AS regle ORDER BY troncon""")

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
    st.subheader("Fiche navire")
    st.table(pd.Series(navire, name="valeur").astype(str))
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
