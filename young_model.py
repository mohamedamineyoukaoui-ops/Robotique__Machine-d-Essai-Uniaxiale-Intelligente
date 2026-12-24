"""Estimation du module de Young à partir d'une courbe de compression.

Deux modèles sont disponibles :

* ``lightgbm`` : corrige le module donné par V7. À utiliser pour un matériau
  absent des données d'entraînement.
* ``tabpfn`` : à utiliser pour un matériau présent dans les données
  d'entraînement (bois de hêtre ou de bouleau, béton, PETG imprimé).

Les modèles ne voient que la forme de la courbe, normalisée par la contrainte
maximale et par la déformation à mi-hauteur. Changer l'échelle de la contrainte
ou de la déformation change donc E dans le même rapport.

Exemple : ``python young_model.py exports/csv/essai.csv --modele lightgbm``
"""

import argparse
import csv
import os
from pathlib import Path

import numpy as np

from material_analyzer import MaterialAnalyzer

DOSSIER = Path(__file__).resolve().parent / "models"
FICHIERS = {"lightgbm": DOSSIER / "young_lightgbm.txt", "tabpfn": DOSSIER / "young_tabpfn.npz"}

NIVEAUX = np.r_[0.02, 0.05, np.arange(0.1, 1, 0.1), 0.95, 0.99]
MULTIPLES = np.array([0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1, 1.5, 2, 3, 5, 8, 12, 20, 40])


def preparer(deformation, contrainte):
    """Vérifie la courbe, garde la partie en charge et recentre la déformation."""
    e = np.asarray(deformation, dtype=float)
    s = np.asarray(contrainte, dtype=float)
    if e.ndim != 1 or e.shape != s.shape:
        raise ValueError("Déformation et contrainte doivent avoir la même longueur.")
    if len(e) < 10:
        raise ValueError("L'analyse nécessite au moins 10 points.")
    if not (np.isfinite(e).all() and np.isfinite(s).all()):
        raise ValueError("Les mesures contiennent des valeurs non numériques.")
    if np.ptp(e) == 0 or s.max() <= 0:
        raise ValueError("La courbe ne contient pas de montée en compression.")
    e, s = MaterialAnalyzer._partie_en_charge(e, s)
    ordre = np.argsort(e, kind="stable")
    return e[ordre] - e[ordre][0], s[ordre]


def _franchissement(e, s, niveaux):
    """Première déformation à laquelle la courbe atteint chaque niveau de contrainte."""
    enveloppe = np.maximum.accumulate(s)
    enveloppe = enveloppe + np.arange(len(s)) * 1e-12 * enveloppe[-1]
    return np.interp(niveaux, enveloppe, e)


def decrire(e, s):
    """Retourne la description sans échelle de la courbe et sa raideur de référence (MPa)."""
    s_max = s.max()
    k = int(np.argmax(s >= 0.5 * s_max))
    e50 = np.interp(0.5 * s_max, s[k - 1:k + 1], e[k - 1:k + 1]) if k else e[0]
    e50 = max(e50, 1e-7)

    e_niveaux = _franchissement(e, s, NIVEAUX * s_max) / e50
    pentes = np.diff(NIVEAUX) / np.maximum(np.diff(e_niveaux), 1e-6)
    description = np.r_[
        np.log(np.maximum(e_niveaux, 1e-9 / e50)).clip(-8, 8),
        np.interp(MULTIPLES * e50, e, s) / s_max,
        np.log(np.maximum(pentes, 1e-6)),
        np.log(e[-1] / e50),
        np.log(max(e[s.argmax()], 1e-9) / e50),
        s[0] / s_max,
        np.trapezoid(s, e) / (s_max * e[-1]),
    ]
    return description, s_max / e50


def creer_tabpfn():
    """TabPFN v2 ; les poids sont téléchargés à la première utilisation."""
    os.environ.setdefault("TABPFN_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    from tabpfn import TabPFNRegressor
    from tabpfn.constants import ModelVersion

    return TabPFNRegressor.create_default_for_version(
        ModelVersion.V2, n_estimators=4, random_state=0)


class YoungModel:
    """Prédit E (MPa) à partir de la déformation (sans unité) et de la contrainte (MPa)."""

    def __init__(self, modele="lightgbm"):
        if modele not in FICHIERS:
            raise ValueError(f"Modèle inconnu : {modele}. Choix possibles : {', '.join(FICHIERS)}.")
        self.modele = modele
        if modele == "lightgbm":
            import lightgbm
            self._regresseur = lightgbm.Booster(model_str=FICHIERS[modele].read_text(encoding="utf-8"))
        else:
            with np.load(FICHIERS[modele]) as table:
                self._regresseur = creer_tabpfn().fit(table["X"], table["y"])

    def predire(self, deformation, contrainte):
        e, s = preparer(deformation, contrainte)
        description, reference = decrire(e, s)
        if self.modele == "lightgbm":
            reference = MaterialAnalyzer.analyze(e, s)["E"]
        return float(reference * np.exp(self._regresseur.predict(description[None])[0]))


def lire_csv(chemin):
    """Lit un essai exporté par l'application (colonnes deformation et contrainte_mpa)."""
    with open(chemin, newline="", encoding="utf-8") as f:
        lignes = list(csv.DictReader(ligne for ligne in f if not ligne.startswith("#")))
    return ([float(ligne["deformation"]) for ligne in lignes],
            [float(ligne["contrainte_mpa"]) for ligne in lignes])


def main():
    parser = argparse.ArgumentParser(description="Module de Young d'un essai de compression.")
    parser.add_argument("fichier", help="CSV exporté par l'application")
    parser.add_argument("--modele", choices=list(FICHIERS), default="lightgbm")
    args = parser.parse_args()

    deformation, contrainte = lire_csv(args.fichier)
    v7 = MaterialAnalyzer.analyze(deformation, contrainte)
    print(f"E ({args.modele}) : {YoungModel(args.modele).predire(deformation, contrainte):.4g} MPa")
    print(f"E (V7) : {v7['E']:.4g} MPa")
    print(f"Sy : {v7['Sy']:.4g} MPa")
    print(f"Su : {v7['Su']:.4g} MPa")


if __name__ == "__main__":
    main()
