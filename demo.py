"""Démonstration sans matériel : lance l'interface avec une machine simulée.

    python demo.py

L'Arduino est remplacé par un simulateur qui répond au même protocole série que
firmware/machine_essai_compression. La courbe est SYNTHÉTIQUE (acier idéalisé) :
elle illustre le fonctionnement de l'interface, pas un essai réel.
"""

import queue
import threading
import time

import numpy as np

A0_MM2 = 100.0
E_MPA, SY_MPA, TOE = 200_000.0, 350.0, 0.0008
EPS_RUPTURE = 0.03


def contrainte(eps):
    """Contrainte (MPa) : mise en charge, élasticité, écrouissage puis rupture."""
    if eps <= 0:
        return 0.0
    if eps > EPS_RUPTURE:
        return 60.0
    if eps < TOE:
        return E_MPA * eps ** 2 / (2 * TOE)
    elastique = E_MPA * (eps - TOE / 2)
    if elastique <= SY_MPA:
        return elastique
    return SY_MPA + 900.0 * (eps - TOE / 2 - SY_MPA / E_MPA) ** 0.55


class ArduinoSimule:
    """Port série simulé. Les déplacements sont accélérés et s'interrompent avec « S »."""

    def __init__(self, port="SIMULATION", hauteur=30.0, acceleration=100.0):
        self._entree, self._sortie = queue.Queue(), queue.Queue()
        self._hauteur, self._acceleration = hauteur, acceleration
        self._L0, self._deplacement, self._vitesse = 50.0, 0.0, 6.0
        self._bruit = np.random.default_rng(0)
        self.commandes = []
        threading.Thread(target=self._boucle, daemon=True).start()

    # --- Méthodes de serial.Serial utilisées par machine.py ---
    def write(self, donnees):
        for ligne in donnees.decode().splitlines():
            self.commandes.append(ligne)
            self._entree.put(ligne)

    def readline(self):
        try:
            return self._sortie.get(timeout=0.2)
        except queue.Empty:
            return b""

    def reset_input_buffer(self):
        while not self._sortie.empty():
            self._sortie.get_nowait()

    def flush(self):
        pass

    def close(self):
        self._entree.put(None)

    # --- Comportement du firmware ---
    def _repondre(self, texte):
        self._sortie.put((texte + "\n").encode())

    def _boucle(self):
        while (commande := self._entree.get()) is not None:
            nom, _, argument = commande.partition(" ")
            self._executer(nom.upper(), float(argument) if argument else 0.0)

    def _stop_recu(self):
        try:
            commande = self._entree.get_nowait()
        except queue.Empty:
            return False
        if commande and commande.startswith("SPEED "):
            self._vitesse = float(commande[6:])
            self._repondre(f"# SPEED OK (live): {self._vitesse:.1f} mm/min")
        return commande in ("S", "!")

    def _avancer(self, distance):
        """Déplace le plateau jusqu'à la distance, un arrêt ou le fin de course haut."""
        morceaux = max(1, int(abs(distance) / self._vitesse * 60 / self._acceleration / 0.01))
        for i in range(morceaux):
            if self._stop_recu():
                self._repondre("# STOP recu pendant deplacement")
                return distance * i / morceaux, True
            time.sleep(abs(distance) / morceaux / self._vitesse * 60 / self._acceleration)
            self._hauteur += distance / morceaux
            if self._hauteur <= 0:
                self._hauteur = 0.0
                break
        return distance, False

    def _executer(self, nom, valeur):
        if nom == "L0":
            self._L0, self._deplacement = valeur, 0.0
            self._repondre(f"# L0 Configure: {valeur:.2f} mm. Tare Ok.")
        elif nom == "SPEED":
            self._vitesse = valeur
            self._repondre(f"# SPEED OK: V={valeur:.1f} mm/min")
        elif nom == "STATUS":
            self._repondre(f"# STATUS LIMIT={int(self._hauteur <= 0)}")
        elif nom == "CALIB":
            self._calibrer()
        elif nom == "STEP":
            self._deplacement += self._avancer(valeur)[0]
            eps = self._deplacement / self._L0
            force = contrainte(eps) * A0_MM2 / 9.81 + self._bruit.normal(0, 3)
            self._repondre(f"{eps:.6f},{force:.4f}")
        elif nom == "MOVE":
            self._deplacement += self._avancer(valeur)[0]
            if self._hauteur <= 0:
                self._deplacement = 0.0
                self._repondre("# MOVE OK LIMIT. Pos=0.00 mm")
            else:
                self._repondre(f"# MOVE OK. Pos={self._deplacement:.2f} mm")
        elif nom == "HOME":
            if self._avancer(-self._hauteur)[1]:
                self._repondre("# HOME interrompu.")
            else:
                self._hauteur = self._deplacement = 0.0
                self._repondre("# HOME OK. Position zero.")
        elif nom in ("S", "!"):
            self._repondre("# STOP recu - Arret immediat")
        else:
            self._repondre(f"# CMD INCONNUE: {nom}")

    def _calibrer(self):
        for mm in (0.5, 1.0, 1.5, 2.0):
            time.sleep(0.15)
            self._hauteur += 0.5
            if self._stop_recu():
                self._repondre("# CALIB ANNULE")
                return
            self._repondre(f"# CALIB avance: {mm:.2f}mm, delta_force=0.000")
        self._deplacement = 0.0
        self._repondre("# CALIB OK apres 2.0mm")


def creer_fenetre():
    """Crée l'interface réelle, reliée au simulateur."""
    from machine import Machine
    from main_gui import Fenetre

    fenetre = Fenetre(Machine(ArduinoSimule, lambda: ["SIMULATION"], delai_demarrage=0))
    fenetre.setWindowTitle("DÉMONSTRATION - machine simulée, données synthétiques")
    fenetre.nom.setText("Démonstration")
    fenetre.pas.setText("0,005")  # assez de points dans la zone élastique
    fenetre.delai.setText("0,01")
    fenetre.basculer_connexion()
    return fenetre


if __name__ == "__main__":
    from main_gui import lancer

    lancer(creer_fenetre)
