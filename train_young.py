"""Entraînement et évaluation des modèles du module de Young.

``python train_young.py``            entraîne les deux modèles sur toutes les courbes
``python train_young.py --evaluer``  mesure l'erreur sur des essais non vus
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.model_selection import StratifiedGroupKFold

from material_analyzer import MaterialAnalyzer
from young_model import FICHIERS, creer_tabpfn, decrire, preparer

DONNEES = Path(__file__).resolve().parent / "data"
LIGNES_PAR_MATERIAU = 120


def charger():
    """Courbes dont E est publié : descriptions, références, E publié, matériaux et séries."""
    table = pd.read_csv(DONNEES / "parametres_publies.csv")
    table = table[table.E_utilisable & table.id_courbe.notna()].reset_index(drop=True)
    courbes = dict(list(pd.read_csv(DONNEES / "courbes.csv.gz").groupby("id")))

    X, base, v7 = [], [], []
    for i in table.id_courbe.astype(int):
        e, s = preparer(courbes[i].strain, courbes[i].stress_MPa)
        description, reference = decrire(e, s)
        X.append(description)
        base.append(reference)
        v7.append(MaterialAnalyzer.analyze(e, s)["E"])
    return (np.array(X), {"tabpfn": np.array(base), "lightgbm": np.array(v7)},
            table.E_MPa.to_numpy(), table.materiau.to_numpy(), table.groupe.to_numpy())


def equilibrer(materiaux):
    """Tire le même nombre de lignes pour chaque matériau."""
    rng = np.random.default_rng(0)
    lignes = []
    for m in np.unique(materiaux):
        i = np.flatnonzero(materiaux == m)
        lignes.append(rng.choice(i, LIGNES_PAR_MATERIAU, replace=len(i) < LIGNES_PAR_MATERIAU))
    return np.concatenate(lignes)


def creer(nom):
    if nom == "tabpfn":
        return creer_tabpfn()
    return LGBMRegressor(objective="mae", n_estimators=250, num_leaves=12, learning_rate=0.05,
                         colsample_bytree=0.6, random_state=0, verbose=-1)


def entrainer(X, references, E, materiaux):
    lignes = equilibrer(materiaux)
    for chemin in FICHIERS.values():
        chemin.parent.mkdir(exist_ok=True)
    # TabPFN n'a pas de phase d'apprentissage : il utilise la table comme contexte.
    np.savez_compressed(FICHIERS["tabpfn"], X=X[lignes], y=np.log(E / references["tabpfn"])[lignes])
    modele = creer("lightgbm").fit(X[lignes], np.log(E / references["lightgbm"])[lignes])
    FICHIERS["lightgbm"].write_text(modele.booster_.model_to_string(), encoding="utf-8", newline="\n")
    print(f"Modèles entraînés sur {len(E)} courbes de {len(np.unique(materiaux))} matériaux.")


def decoupage_series(X, materiaux, series):
    """Quatre parts sans série commune ; chaque matériau reste présent à l'entraînement."""
    for graine in range(200):
        parts = list(StratifiedGroupKFold(4, shuffle=True, random_state=graine).split(X, materiaux, series))
        if all(len(set(materiaux[a])) == len(set(materiaux)) for a, _ in parts):
            return parts
    raise RuntimeError("Aucun découpage ne garde tous les matériaux à l'entraînement.")


def evaluer(X, references, E, materiaux, series):
    """Erreur médiane par matériau, puis moyenne des matériaux."""
    def erreur(prediction):
        return pd.Series(100 * np.abs(prediction / E - 1)).groupby(materiaux).median()

    tests = {
        "nouvelle série": decoupage_series(X, materiaux, series),
        "nouveau matériau": [(np.flatnonzero(materiaux != m), np.flatnonzero(materiaux == m))
                             for m in np.unique(materiaux)],
    }
    resultats = {("V7", ""): erreur(references["lightgbm"])}
    for test, parts in tests.items():
        for nom, reference in references.items():
            y, prediction = np.log(E / reference), np.empty(len(E))
            for a, b in parts:
                lignes = a[equilibrer(materiaux[a])]
                prediction[b] = reference[b] * np.exp(creer(nom).fit(X[lignes], y[lignes]).predict(X[b]))
            resultats[nom, test] = erreur(prediction)
    tableau = pd.DataFrame(resultats)
    tableau.loc["Moyenne"] = tableau.mean()
    print(tableau.T.round(1).to_string())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--evaluer", action="store_true", help="mesurer l'erreur sans modifier les modèles")
    donnees = charger()
    if parser.parse_args().evaluer:
        evaluer(*donnees)
    else:
        entrainer(*donnees[:4])
