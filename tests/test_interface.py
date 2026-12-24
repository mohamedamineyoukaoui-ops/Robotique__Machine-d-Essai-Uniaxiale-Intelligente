"""La fenêtre pilote un essai simulé complet."""
import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication  # noqa: E402

from demo import creer_fenetre  # noqa: E402


@pytest.fixture(scope="module")
def application():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def erreurs_qt(monkeypatch):
    """Une exception dans un signal Qt doit faire échouer le test."""
    erreurs = []
    monkeypatch.setattr(sys, "excepthook", lambda *e: erreurs.append(e[1]))
    yield
    assert not erreurs, erreurs[0]


def attendre(application, condition, delai=30):
    limite = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < limite, "délai dépassé"
        application.processEvents()
        time.sleep(0.01)
    time.sleep(0.05)
    application.processEvents()


def test_essai_depuis_la_fenetre(application, tmp_path, monkeypatch):
    f = creer_fenetre()
    f.show()
    attendre(application, lambda: f.essai.etat == "pret")
    f.b_demarrer.click()
    attendre(application, lambda: len(f.essai.points) > 5)
    assert not f.b_demarrer.isEnabled() and not f.L0.isEnabled() and f.b_arret.isEnabled()
    attendre(application, lambda: f.essai.etat == "termine")
    assert all(len(z.getData()[0]) for z in f.zones.values()) and len(f.legende.items) == 3
    f.originale.click()
    x, y = f.courbe.getData()
    assert len(x) == len(f.essai.points) and max(y) == f.essai.resultats["Su"]
    assert all(n.isVisible() for n in f.noms.values())
    assert "GPa" in f.valeurs["E"].text() and f.valeurs["materiau"].text() == "Acier"

    monkeypatch.setattr(f, "_chemin", lambda *_: str(tmp_path / "graphique.png"))
    f.png()
    assert (tmp_path / "graphique.png").stat().st_size > 0
    f.theme.click()
    f.close()
    assert not f.essai.connectee


def test_bouton_arret(application):
    f = creer_fenetre()
    f.show()
    attendre(application, lambda: f.essai.etat == "pret")
    f.b_demarrer.click()
    attendre(application, lambda: len(f.essai.points) > 5)
    f.b_arret.click()
    attendre(application, lambda: not f.essai.active)
    assert f.essai.etat == "arret"
    f.close()


def test_glissiere_et_plein_ecran(application):
    f = creer_fenetre()
    f.show()
    attendre(application, lambda: f.essai.etat == "pret")
    assert not f.glissiere.isEnabled()  # position encore inconnue
    f.essai.initialiser("200")
    attendre(application, lambda: not f.essai.active)
    f.glissiere.setSliderDown(True)
    f.glissiere.setValue(800)
    f.glissiere.setSliderDown(False)
    attendre(application, lambda: not f.essai.active)
    assert f.essai.position == pytest.approx(80)
    f.plein_ecran()
    assert f.isFullScreen()
    f.plein_ecran()
    assert not f.isFullScreen()
    f.close()
