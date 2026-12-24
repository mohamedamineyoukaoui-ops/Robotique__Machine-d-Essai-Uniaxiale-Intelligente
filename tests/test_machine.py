"""Pilotage de la machine avec l'Arduino simulé : essais, arrêts, déplacements et fichiers."""
import csv
import time

import pytest

from demo import ArduinoSimule
from machine import Machine, nombre
from young_model import lire_csv


def attendre(condition, delai=20):
    limite = time.monotonic() + delai
    while not condition():
        assert time.monotonic() < limite, "délai dépassé"
        time.sleep(0.005)


@pytest.fixture
def machine():
    m = Machine(ArduinoSimule, lambda: ["SIMULATION"], delai_demarrage=0)
    m.connecter("SIMULATION")
    attendre(lambda: not m.active)
    assert m.etat == "pret"
    yield m
    m.quitter()


def demarrer(m, auto=True, delai="0"):
    m.demarrer("Essai A/1", "50", "100", "0,005", delai, "6", auto)


def aucun_mouvement_apres_arret(m):
    commandes = m._port.commandes
    premier = commandes.index("S")
    return not [c for c in commandes[premier:] if c.split()[0] in ("STEP", "MOVE", "HOME", "CALIB")]


def test_essai_automatique_et_fichiers(machine, tmp_path):
    demarrer(machine)
    attendre(lambda: not machine.active)
    assert machine.etat == "termine"
    assert machine.resultats["E"] == pytest.approx(200_000, rel=0.02)
    assert machine.materiau == "acier"

    machine.exporter_csv(tmp_path / "essai.csv")
    deformation, contrainte = lire_csv(tmp_path / "essai.csv")
    assert deformation == [p[1] for p in machine.points]
    assert contrainte == [p[3] for p in machine.points]

    for _ in range(2):  # un essai n'est ajouté qu'une fois
        machine.ajouter_historique(tmp_path / "historique.csv")
    lignes = list(csv.reader(open(tmp_path / "historique.csv", encoding="utf-8")))
    assert lignes[0] == ["timestamp", "E", "Sy", "Su", "prediction"] and len(lignes) == 2


def test_arret_pendant_essai_analyse_les_mesures(machine):
    demarrer(machine)
    attendre(lambda: len(machine.points) > 60)
    machine.urgence()
    attendre(lambda: not machine.active)
    assert machine.etat == "arret" and machine.resultats is not None
    assert aucun_mouvement_apres_arret(machine)


def test_arret_pendant_la_recherche_du_contact(machine):
    demarrer(machine)
    attendre(lambda: "CALIB" in machine._port.commandes)
    machine.urgence()
    attendre(lambda: not machine.active)
    assert machine.etat == "arret" and not machine.points and machine.position is None
    assert aucun_mouvement_apres_arret(machine)


def test_arret_pendant_un_deplacement(machine):
    machine.initialiser("6")
    attendre(lambda: "HOME" in machine._port.commandes)
    machine.urgence()
    attendre(lambda: not machine.active)
    assert machine.etat == "arret" and machine.position is None
    assert aucun_mouvement_apres_arret(machine)


def test_arrets_repetes_a_tout_instant(machine):
    for i in range(12):
        machine._port.commandes.clear()
        demarrer(machine)
        time.sleep(0.09 * i)
        machine.urgence()
        machine.urgence()
        attendre(lambda: not machine.active)
        assert machine.etat in ("arret", "termine")
        assert aucun_mouvement_apres_arret(machine)


def test_mode_manuel(machine):
    demarrer(machine, auto=False)
    attendre(lambda: machine.etat == "essai" and not machine._fil_actif())
    for n in range(1, 13):
        machine.incrementer()
        attendre(lambda: not machine._fil_actif())
        assert len(machine.points) == n
    machine.terminer()
    attendre(lambda: not machine.active)
    assert machine.etat == "termine"


def test_position(machine):
    assert machine.position is None
    machine.initialiser("200")
    attendre(lambda: not machine.active)
    assert machine.position == pytest.approx(50)
    machine.deplacer("-10", "200")
    attendre(lambda: not machine.active)
    assert machine.position == pytest.approx(40)
    with pytest.raises(ValueError):
        machine.deplacer("120", "200")
    machine.deplacer("-60", "200")  # arrêté par le fin de course
    attendre(lambda: not machine.active)
    assert machine.position == 0


def test_liaison_perdue_pendant_essai(machine):
    demarrer(machine)
    attendre(lambda: len(machine.points) > 20)

    def coupure(*_):
        raise OSError("câble débranché")
    machine._port.readline = machine._port.write = coupure
    attendre(lambda: not machine.active)
    assert machine.etat == "deconnecte" and "Liaison perdue" in machine.message
    assert machine.resultats is not None


def test_connexion_impossible():
    def ouvrir(_):
        raise OSError("port occupé")
    m = Machine(ouvrir, lambda: [])
    with pytest.raises(ValueError):
        m.connecter("")
    m.connecter("COM9")
    attendre(lambda: not m.active)
    assert m.etat == "deconnecte" and "port occupé" in m.message


@pytest.mark.parametrize("champ, valeur", [(1, "0"), (2, "abc"), (3, "-1"), (4, "-1"), (5, "0,1"), (5, "nan")])
def test_reglages_refuses(machine, champ, valeur):
    reglages = ["", "50", "100", "0,1", "1", "6"]
    reglages[champ] = valeur
    with pytest.raises(ValueError):
        machine.demarrer(*reglages, True)
    assert not machine.active


def test_nombre_accepte_la_virgule():
    assert nombre("0,5", "x") == 0.5


def initialiser(m):
    m.initialiser("200")
    attendre(lambda: not m.active)


def test_nouvelle_cible_pendant_un_deplacement(machine):
    with pytest.raises(ValueError):
        machine.aller_a("20", "6")  # position inconnue
    initialiser(machine)
    machine.aller_a("140", "20")
    attendre(lambda: machine.position_estimee > 50.1)
    machine.aller_a("30", "20")
    attendre(lambda: not machine.active)
    assert machine.etat == "pret" and machine.position == pytest.approx(30, abs=0.1)


def test_cibles_successives_rapides(machine):
    initialiser(machine)
    for cible in (100, 20, 90, 60):
        machine.aller_a(cible, "100")
        time.sleep(0.03)
    attendre(lambda: not machine.active)
    assert machine.position == pytest.approx(60, abs=0.1)


def test_arret_apres_nouvelle_cible(machine):
    initialiser(machine)
    machine.aller_a("140", "20")
    time.sleep(0.1)
    machine.aller_a("30", "20")
    machine._port.commandes.clear()
    machine.urgence()
    attendre(lambda: not machine.active)
    assert machine.etat == "arret" and machine.position is not None
    assert aucun_mouvement_apres_arret(machine)


def test_reglages_modifies_pendant_essai(machine):
    demarrer(machine, delai="0,02")
    attendre(lambda: len(machine.points) > 5)
    machine.modifier_essai("0,01", "0")
    machine.changer_vitesse("12")
    with pytest.raises(ValueError):
        machine.modifier_essai("0", "0")
    attendre(lambda: not machine.active)
    assert machine.etat == "termine"
    assert "STEP 0.01" in machine._port.commandes and "SPEED 12" in machine._port.commandes
