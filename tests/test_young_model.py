"""Les modèles du module de Young se chargent, suivent l'échelle et refusent les courbes invalides."""
import numpy as np
import pytest

from young_model import YoungModel, decrire, lire_csv, preparer

E_REEL = 2000.0


def courbe(n=200):
    """Montée élastique puis plateau progressif, de pente initiale E_REEL."""
    e = np.linspace(0, 0.05, n)
    return e, 40 * np.tanh(E_REEL * e / 40)


@pytest.fixture(scope="module", params=["lightgbm", "tabpfn"])
def modele(request):
    pytest.importorskip(request.param)
    return YoungModel(request.param)


def test_ordre_de_grandeur(modele):
    assert modele.predire(*courbe()) == pytest.approx(E_REEL, rel=0.25)


def test_changement_d_echelle(modele):
    e, s = courbe()
    assert modele.predire(e * 2, s * 10) == pytest.approx(5 * modele.predire(e, s), rel=1e-2)


def test_decharge_et_origine_ignorees():
    e, s = courbe()
    complete = preparer(np.r_[e, e[-2::-1]] + 0.01, np.r_[s, 0.5 * s[-2::-1]])
    np.testing.assert_allclose(decrire(*complete)[0], decrire(e, s)[0], rtol=1e-6)


@pytest.mark.parametrize("e, s", [
    ([0, 1], [0, 1]),
    (np.zeros(20), np.arange(20)),
    (np.arange(20), np.zeros(20)),
    (np.arange(20), np.r_[np.arange(19), np.nan]),
    (np.arange(20), np.arange(19)),
])
def test_courbes_invalides(e, s):
    with pytest.raises(ValueError):
        preparer(e, s)


def test_modele_inconnu():
    with pytest.raises(ValueError):
        YoungModel("autre")


def test_lecture_csv(tmp_path):
    fichier = tmp_path / "essai.csv"
    fichier.write_text("# Nom_essai: A\n#\ntimestamp,etape,position_mm,effort_kg,contrainte_mpa,deformation\n"
                       "0,1,0.1,2,0.5,0.002\n", encoding="utf-8")
    assert lire_csv(fichier) == ([0.002], [0.5])
