"""Trace les graphiques du README et du rapport (nécessite matplotlib).

    python docs/figures.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
from demo import contrainte  # noqa: E402
from material_analyzer import MaterialAnalyzer  # noqa: E402

BLEU, ORANGE, NOIR, GRIS = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#999999", "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": GRIS,
                     "savefig.dpi": 160, "savefig.bbox": "tight"})


def virgule(axe):
    axe.set_major_formatter(lambda v, _: f"{v:g}".replace(".", ","))


def courbe_v7():
    """Courbe simulée de demo.py et résultat de V7."""
    e = np.arange(1, 302) * 1e-4
    s = np.array([contrainte(x) for x in e]) + np.random.default_rng(0).normal(0, 0.3, len(e))
    r = MaterialAnalyzer.analyze(e, s)
    y = np.array([0, 1.12 * r["Sy"]])
    x = (y - r["intercept"]) / r["E"] + r["strain_sorted"][0]
    k = s.argmax()

    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    for ax in (a, b):
        ax.plot(100 * e, s, color=BLEU, lw=1.8, marker="o" if ax is b else None, ms=3.5)
        ax.plot(100 * x, y, "--", color=NOIR, lw=1)
        ax.plot(100 * (x + 0.002), y, ":", color=GRIS, lw=1.3)
        ax.plot(100 * r["eps_yield"], r["Sy"], "o", color=NOIR, ms=6, zorder=3)
        ax.set_xlabel("Déformation (%)")
        virgule(ax.xaxis)
    a.set_ylabel("Contrainte (MPa)")
    a.set_ylim(0, 520)
    a.plot(100 * e[k], s[k], "o", color=NOIR, ms=6)
    a.annotate("Su", (100 * e[k], s[k]), (0, 7), textcoords="offset points", ha="center")
    a.annotate("Sy", (100 * r["eps_yield"], r["Sy"]), (7, -13), textcoords="offset points")
    b.set(xlim=(0, 0.62), ylim=(0, 440))
    b.plot(100 * r["elastic_strain"], r["elastic_stress"], color=ORANGE, lw=6, alpha=0.45, zorder=0)
    b.annotate("zone élastique", (100 * r["elastic_strain"].mean(), r["elastic_stress"].mean()), (14, -4),
               textcoords="offset points")
    b.annotate("mise en charge", (0.022, 5), (0.075, 20), color=GRIS, arrowprops={"arrowstyle": "-", "color": GRIS})
    b.annotate("pente E", (100 * x[1], y[1]), (-5, -3), textcoords="offset points", ha="right")
    b.annotate("décalée de 0,2 %", (100 * (x[0] + 0.002 + (x[1] - x[0]) * 0.4), 0.4 * y[1]), (8, -3),
               textcoords="offset points", color=GRIS)
    b.annotate("Sy", (100 * r["eps_yield"], r["Sy"]), (7, -13), textcoords="offset points")
    fig.savefig(ICI / "images" / "courbe-v7.png")


def erreur_young():
    """Résultats de « python train_young.py --evaluer »."""
    noms = ["Hêtre ∥", "Bouleau ∥", "PETG imprimé", "Hêtre ⊥", "Bouleau ⊥", "Béton", "Béton caoutchouté"]
    series = [("V7 seul", "D", GRIS, [2.4, 3.1, 0.8, 6.6, 5.8, 3.9, 14.0]),
              ("V7 + LightGBM, matériau jamais vu", "s", ORANGE, [1.8, 2.2, 2.1, 3.1, 4.2, 7.9, 12.1]),
              ("TabPFN v2, matériau connu", "o", BLEU, [0.6, 0.5, 2.7, 1.4, 0.9, 4.5, 5.9])]
    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    y = np.arange(len(noms))[::-1]
    ax.hlines(y, 0, 15, color="#e4e4e4", lw=1, zorder=0)
    for nom, forme, couleur, valeurs in series:
        ax.scatter(valeurs, y, marker=forme, color=couleur, s=48, edgecolor="white", linewidth=0.8, label=nom, zorder=3)
    ax.set(yticks=y, yticklabels=noms, xlim=(0, 15), xlabel="Erreur médiane sur E (%)")
    ax.tick_params(axis="y", length=0, labelcolor=NOIR)
    ax.spines["left"].set_visible(False)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(-0.02, 1), ncols=3, columnspacing=1.4, handletextpad=0.3)
    fig.savefig(ICI / "images" / "erreur-young.png")


def apprentissage():
    """Erreur selon le nombre d'arbres (LightGBM) et d'exemples (TabPFN), découpages de train_young.py."""
    arbres = [1, 2, 3, 5, 8, 12, 17, 25, 35, 50, 70, 100, 130, 160, 200, 250, 300, 400, 500]
    vus = [4.77, 4.66, 4.53, 4.33, 4.03, 3.65, 3.25, 2.75, 2.28, 1.81, 1.53, 1.25, 1.09, 0.99, 0.92, 0.85, 0.79,
           0.71, 0.65]
    series = [5.22, 5.06, 5.02, 4.88, 4.92, 5.26, 5.09, 5.17, 4.92, 5.01, 5.02, 4.86, 4.88, 4.88, 4.87, 4.78, 4.80,
              4.80, 4.79]
    materiaux = [5.28, 5.37, 5.33, 5.30, 5.15, 4.89, 5.14, 5.08, 5.04, 5.11, 4.99, 4.82, 4.57, 4.65, 4.75, 4.77,
                 4.64, 4.94, 5.04]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True, layout="constrained")
    a.plot(arbres, vus, color=GRIS, lw=2, label="essais d'entraînement")
    a.plot(arbres, series, color=BLEU, lw=2, label="nouvelle série")
    a.plot(arbres, materiaux, color=ORANGE, lw=2, label="matériau jamais vu")
    a.axvline(250, ymax=0.86, color="#999999", lw=1, ls=":")
    a.annotate("modèle retenu", (250, 2.6), (6, 0), textcoords="offset points", color=GRIS)
    a.set(title="V7 + LightGBM", xlabel="Nombre d'arbres", ylabel="Erreur médiane sur E (%)", xlim=(0, 500), ylim=(0, 6.5))
    a.legend(frameon=False, loc="upper center", ncols=3, fontsize=8.5, columnspacing=1, handlelength=1.1)
    b.plot([5, 10, 20, 40, 80, 120], [4.36, 3.43, 2.49, 2.59, 2.32, 2.37], "o-", color=BLEU, lw=2, ms=6)
    b.set(title="TabPFN v2, nouvelle série", xlabel="Courbes fournies par matériau", xlim=(0, 125))
    for ax in (a, b):
        ax.grid(axis="y", color="#e4e4e4", lw=0.8)
        ax.set_axisbelow(True)
    fig.savefig(ICI / "images" / "apprentissage.png")


if __name__ == "__main__":
    courbe_v7()
    erreur_young()
    apprentissage()
