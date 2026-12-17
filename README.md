# Aide à la navigation d'un paquebot en Méditerranée

Projet de Recherche Opérationnelle, ESSAI (Université de Carthage), 2026-2027.
Auteure : Tayma Bahrini.

Tableau de bord Streamlit pour arbitrer **coût, émissions de CO2, durée et confort**
d'une croisière en Méditerranée (navire : MSC Splendida), à partir d'un graphe de
connaissances **Neo4j Aura** et d'une optimisation **NetworkX**.

## Itinéraire

Marseille → Barcelone → Palma → La Goulette → Naples → Marseille (5 tronçons, 5 ports).

## Scénarios optimisés

| Scénario | Coût carburant + ETS | CO2 | Durée |
|---|---|---|---|
| Économique | 357 410 € | 1 186 t | 135 h |
| Rapide | 761 322 € | 2 530 t | 102 h |
| Confortable | 725 720 € | 2 419 t | 116 h |

Les indicateurs d'inconfort et de vague maximale sont affichés dans le tableau de bord.

## Hypothèses

- Carburant : 750 €/t ; CO2 : 80 €/t.
- EU ETS : 100 % entre ports de l'UE, 50 % vers ou depuis La Goulette.
- Consommation **estimée** : 250 t/jour à 21 nœuds, proportionnelle à v³,
  sans charge hôtelière (pas de données MRV).

## Contenu du dépôt

- `app.py` : tableau de bord Streamlit
- `legs.csv`, `plans.csv`, `scenarios.csv` : résultats de l'optimisation
- `projet_RO_final.ipynb` : notebook qui construit le graphe et produit les résultats
- `requirements.txt` : bibliothèques Python

## Lancer le tableau de bord

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Dans la barre latérale, saisir l'URI, l'utilisateur et le mot de passe de l'instance
Neo4j Aura. Les identifiants ne sont jamais enregistrés dans le dépôt.