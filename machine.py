"""Pilotage de la machine d'essai et analyse des mesures, sans interface graphique.

Chaque opération (connexion, déplacement, essai) s'exécute dans un fil séparé.
L'interface lit périodiquement les attributs publics de ``Machine``.
"""

import csv
import re
import threading
import time
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import serial
import serial.tools.list_ports

from material_analyzer import MaterialAnalyzer

DOSSIER = Path(__file__).resolve().parent
EXPORTS = DOSSIER / "exports"
BAUDS = 115200
COURSE_MM = 150.0
DESCENTE_INITIALE_MM = 50.0
# Au-dessous de 0,8 mm/min, la temporisation du moteur sort de la plage de l'Arduino.
VITESSE_MIN, VITESSE_MAX = 0.8, 250.0
CHUTE_RUPTURE = 0.20

ETATS = {
    "deconnecte": "Déconnecté", "connexion": "Connexion", "pret": "Prêt", "mouvement": "Déplacement",
    "contact": "Recherche du contact", "essai": "Essai en cours", "arret_en_cours": "Arrêt en cours",
    "analyse": "Analyse", "termine": "Essai terminé", "arret": "Arrêté",
}
ACTIFS = {"connexion", "mouvement", "contact", "essai", "arret_en_cours", "analyse"}
MODELES = {"V7": None, "V7 + LightGBM": "lightgbm", "TabPFN v2": "tabpfn"}


class ErreurMachine(Exception):
    """La machine n'a pas répondu ou a refusé une commande."""


def nombre(texte, nom, mini=0.0, maxi=None, inclus=False):
    """Convertit une saisie (virgule ou point) et vérifie ses bornes."""
    try:
        valeur = float(str(texte).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nom} : nombre attendu.") from None
    if not np.isfinite(valeur) or valeur < mini or (valeur == mini and not inclus):
        raise ValueError(f"{nom} : valeur trop petite (minimum {mini:g}).")
    if maxi is not None and valeur > maxi:
        raise ValueError(f"{nom} : valeur trop grande (maximum {maxi:g}).")
    return valeur


def ports_disponibles():
    return [p.device for p in serial.tools.list_ports.comports()]


def ouvrir_port(nom):
    return serial.Serial(nom, BAUDS, timeout=0.2, write_timeout=1)


class Machine:
    def __init__(self, ouvrir=ouvrir_port, ports=ports_disponibles, delai_demarrage=2.0):
        self._ouvrir, self.ports, self._delai_demarrage = ouvrir, ports, delai_demarrage
        self._port, self._tampon = None, b""
        self._ecriture = threading.RLock()
        self._stop = threading.Event()
        self._fil = None
        self._foret = joblib.load(DOSSIER / "rf_material_classifier.pkl")["rf_model"]
        self._young = {}
        self.etat, self.message = "deconnecte", ""
        self.position = None  # mm depuis le fin de course haut ; None si inconnue
        self._cible = None  # position demandée pendant un déplacement
        self._suivi = False  # True si la cible peut être changée en route
        self._trajet = None  # départ, distance, vitesse et heure du déplacement en cours
        self._limite = 0.0
        self._deplacement = 0.0  # déplacement cumulé connu de l'Arduino
        self._effacer()

    def _effacer(self):
        self.reglages, self.points, self.resultats, self.materiau = {}, [], None, ""
        self.modules, self.calcul, self._fin_normale, self.enregistre = {}, None, False, False

    @property
    def connectee(self):
        return self._port is not None

    @property
    def active(self):
        return self.etat in ACTIFS or self._fil_actif()

    @property
    def suivi(self):
        """True si la cible du déplacement en cours peut être changée."""
        return self._suivi and self.etat == "mouvement"

    # --- Liaison série ---
    def _commande(self, texte, mouvement=False):
        """Envoie une commande. Un mouvement n'est jamais envoyé après une demande d'arrêt."""
        with self._ecriture:
            if mouvement and self._stop.is_set():
                return False
            if self._port is None:
                raise ErreurMachine("Machine non connectée.")
            self._port.write((texte + "\n").encode())
            self._port.flush()
            return True

    def _ligne(self):
        """Lit une ligne complète, ou None si elle n'est pas encore arrivée en entier."""
        self._tampon += self._port.readline()
        if not self._tampon.endswith(b"\n"):
            return None
        ligne, self._tampon = self._tampon.decode(errors="ignore").strip(), b""
        return ligne

    def _attendre(self, attendus, delai, progres=None):
        """Attend une réponse contenant un des textes attendus ('' : une mesure)."""
        self._limite = time.monotonic() + delai
        while time.monotonic() < self._limite:
            ligne = self._ligne()
            if not ligne:
                continue
            if ligne.startswith("# ERREUR"):
                self.message = ligne[2:]
            if progres and progres(ligne):
                self._limite = time.monotonic() + delai
            for texte in attendus:
                if (texte and texte in ligne) or (not texte and re.fullmatch(r"-?[\d.]+,-?[\d.]+", ligne)):
                    return ligne
        raise ErreurMachine("La machine ne répond pas. Vérifier la liaison et l'alimentation.")

    def _vider(self):
        self._tampon = b""
        self._port.reset_input_buffer()

    def _lancer(self, tache, etat):
        self.etat, self.message = etat, ""
        self._stop.clear()

        def executer():
            try:
                tache()
            except (ErreurMachine, serial.SerialException, OSError) as erreur:
                self._echec(erreur)
        self._fil = threading.Thread(target=executer, daemon=True)
        self._fil.start()

    def _echec(self, erreur):
        self._stop.set()
        self.position = self._trajet = None
        self.message = str(erreur) if isinstance(erreur, ErreurMachine) else f"Liaison perdue : {erreur}"
        try:
            self._commande("S")
        except (ErreurMachine, serial.SerialException, OSError):
            self._fermer()
        if len(self.points) >= 10 and self.resultats is None:
            self._analyser()
        self.etat = "arret" if self.connectee else "deconnecte"

    def _fermer(self):
        port, self._port, self.position = self._port, None, None
        if port is not None:
            try:
                port.close()
            except (serial.SerialException, OSError):
                pass

    def connecter(self, nom):
        if self.active or self.connectee:
            return
        if not nom:
            raise ValueError("Aucun port série sélectionné.")
        self._effacer()
        self._lancer(lambda: self._connecter(nom), "connexion")

    def _connecter(self, nom):
        try:
            self._port = self._ouvrir(nom)
        except (serial.SerialException, OSError) as erreur:
            raise ErreurMachine(f"Connexion impossible à {nom} : {erreur}") from None
        time.sleep(self._delai_demarrage)  # l'Arduino redémarre à l'ouverture du port
        self._vider()
        for essai in range(6):
            self._commande("STATUS")
            try:
                reponse = self._attendre(["STATUS LIMIT="], 1.5)
                break
            except ErreurMachine:
                if essai == 5:
                    self._fermer()
                    raise
        self._deplacement = 0.0
        self.position = 0.0 if "LIMIT=1" in reponse else None
        self.etat = "pret"

    def deconnecter(self):
        if not self.active:
            self._fermer()
            self.etat, self.message = "deconnecte", ""

    def quitter(self):
        """Arrête le moteur avant de fermer la liaison."""
        if self.connectee:
            self.urgence()
            if self._fil:
                self._fil.join(3)
            self._fermer()

    # --- Déplacements ---
    def _repos(self):
        self.etat = "termine" if self.resultats else "pret"

    def _regler_vitesse(self, vitesse):
        self._commande(f"SPEED {vitesse:g}")
        self._attendre(["SPEED OK"], 5)

    def changer_vitesse(self, vitesse):
        """Change la vitesse pendant un déplacement ou un essai."""
        vitesse = nombre(vitesse, "Vitesse", VITESSE_MIN, VITESSE_MAX, inclus=True)
        if self.etat not in ("mouvement", "contact", "essai"):
            return
        if self._trajet:
            depart, distance, _, _ = self._trajet
            actuelle = self.position_estimee
            self._trajet = (actuelle, depart + distance - actuelle, vitesse, time.monotonic())
        if "vitesse" in self.reglages and self.etat != "mouvement":
            self.reglages["vitesse"] = vitesse
        self._limite = max(self._limite, time.monotonic() + 30 + 180 * COURSE_MM / vitesse)
        try:
            self._commande(f"SPEED {vitesse:g}")
        except (ErreurMachine, serial.SerialException, OSError) as erreur:
            self.message = f"Vitesse non transmise : {erreur}"

    @property
    def position_estimee(self):
        """Position affichée : calculée avec la vitesse pendant un déplacement."""
        trajet = self._trajet
        if trajet is None:
            return self.position
        depart, distance, vitesse, debut = trajet
        parcouru = min(abs(distance), vitesse / 60 * (time.monotonic() - debut))
        return min(COURSE_MM, max(0.0, depart + (parcouru if distance > 0 else -parcouru)))

    def _aller(self, distance, vitesse):
        if not self._commande(f"MOVE {distance:.2f}", mouvement=True):
            return
        if self.position is not None:
            self._trajet = (self.position, distance, vitesse, time.monotonic())
        reponse = self._attendre(["MOVE OK"], 15 + 180 * abs(distance) / vitesse)
        self._arrivee(reponse)

    def _arrivee(self, reponse):
        self._trajet = None
        position = float(re.search(r"Pos=(-?[\d.]+)", reponse).group(1))
        if "LIMIT" in reponse:
            self.position = 0.0
        elif self.position is not None:
            self.position += position - self._deplacement
        self._deplacement = position

    def deplacer(self, distance, vitesse):
        """Déplacement relatif en mm : positif vers le bas."""
        distance = nombre(distance, "Déplacement", -COURSE_MM, COURSE_MM, inclus=True)
        vitesse = nombre(vitesse, "Vitesse", VITESSE_MIN, VITESSE_MAX, inclus=True)
        if self.active or not self.connectee or not distance:
            return
        if self.position is not None and self.position + distance > COURSE_MM:
            raise ValueError(f"Déplacement au-delà de la course de {COURSE_MM:g} mm.")

        def tache():
            self._vider()
            self._regler_vitesse(vitesse)
            self._aller(distance, vitesse)
            if not self._stop.is_set():
                self._repos()
        self._lancer(tache, "mouvement")

    def aller_a(self, cible, vitesse):
        """Va à une position absolue. Pendant ce déplacement, une nouvelle cible remplace l'ancienne."""
        cible = nombre(cible, "Position", 0, COURSE_MM, inclus=True)
        vitesse = nombre(vitesse, "Vitesse", VITESSE_MIN, VITESSE_MAX, inclus=True)
        with self._ecriture:
            if self.etat == "mouvement" and self._suivi and not self._stop.is_set():
                self._cible = cible
                self._commande("S")  # le fil du déplacement repart vers la nouvelle cible
                return
        if self.active or not self.connectee:
            return
        if self.position is None:
            raise ValueError("Initialiser la machine pour connaître sa position.")

        def tache():
            try:
                self._vider()
                self._regler_vitesse(vitesse)
                while self._prochaine_cible(vitesse):
                    pass
            finally:
                self._suivi = False
            if not self._stop.is_set():
                self._repos()
        self._cible, self._suivi = cible, True
        self._lancer(tache, "mouvement")

    def _prochaine_cible(self, vitesse):
        # Même verrou que aller_a : une cible est soit prise ici, soit suivie d'un arrêt.
        with self._ecriture:
            cible, self._cible = self._cible, None
            if cible is None or self._stop.is_set():
                self._suivi = False
                return False
            distance = cible - self.position
            if abs(distance) < 0.05:
                return True
            self._commande(f"MOVE {distance:.2f}", mouvement=True)
            self._trajet = (self.position, distance, vitesse, time.monotonic())
        self._arrivee(self._attendre(["MOVE OK"], 15 + 180 * abs(distance) / vitesse))
        return True

    def initialiser(self, vitesse):
        """Monte au fin de course, puis descend de 50 mm."""
        vitesse = nombre(vitesse, "Vitesse", VITESSE_MIN, VITESSE_MAX, inclus=True)
        if self.active or not self.connectee:
            return

        def tache():
            self._vider()
            self._regler_vitesse(vitesse)
            if self.position is not None:
                self._trajet = (self.position, -self.position, vitesse, time.monotonic())
            self.position = None
            if not self._commande("HOME", mouvement=True):
                return
            reponse = self._attendre(["HOME OK", "deja active", "interrompu"], 30 + 180 * COURSE_MM / vitesse)
            self._trajet = None
            if "interrompu" in reponse:
                return
            self.position = self._deplacement = 0.0
            self._aller(DESCENTE_INITIALE_MM, vitesse)
            if not self._stop.is_set():
                self._repos()
        self._lancer(tache, "mouvement")

    # --- Essai ---
    def demarrer(self, nom, L0, A0, pas, delai, vitesse, auto, materiau=""):
        reglages = {
            "nom": nom.strip(), "materiau": materiau.strip(), "L0": nombre(L0, "Longueur L₀"), "A0": nombre(A0, "Section A₀"),
            "pas": nombre(pas, "Pas", maxi=COURSE_MM), "delai": nombre(delai, "Délai", inclus=True),
            "vitesse": nombre(vitesse, "Vitesse", VITESSE_MIN, VITESSE_MAX, inclus=True), "auto": auto,
        }
        if not self.connectee:
            raise ValueError("Connecter la machine avant de démarrer.")
        if self.active:
            return
        self._effacer()
        self.reglages = reglages
        self._lancer(self._essai, "contact")

    def modifier_essai(self, pas, delai):
        """Change le pas et le délai ; pris en compte à l'incrément suivant."""
        pas = nombre(pas, "Pas", maxi=COURSE_MM)
        delai = nombre(delai, "Délai", inclus=True)
        if self.etat in ("contact", "essai"):
            self.reglages.update(pas=pas, delai=delai)

    def _essai(self):
        r = self.reglages
        self._vider()
        self._regler_vitesse(r["vitesse"])
        self._commande(f"L0 {r['L0']:g}")
        self._attendre(["L0 Configure"], 10)
        self._deplacement = 0.0
        depart, self.position = self.position, None
        if not self._commande("CALIB", mouvement=True):
            self.position = depart
            return

        def progres(ligne):
            avance = re.search(r"CALIB avance: ([\d.]+)", ligne)
            if avance and depart is not None:
                self.position = depart + float(avance.group(1))
            return avance is not None
        # L'Arduino répond tous les 0,5 mm.
        reponse = self._attendre(["CALIB OK", "CALIB FAIL", "CALIB ANNULE"], 15 + 90 / r["vitesse"], progres)
        if "CALIB OK" not in reponse:
            self.position = None
            if "FAIL" in reponse:
                raise ErreurMachine("Contact non trouvé : vérifier l'éprouvette et le capteur de force.")
            return
        if self._stop.is_set():
            return
        self.etat = "essai"
        while r["auto"] and self._mesurer():
            if self._rupture():
                self.message = "Chute de contrainte détectée : essai terminé."
                self._analyser()
                return
            self._stop.wait(r["delai"])

    def _mesurer(self):
        """Avance d'un pas et enregistre la mesure. Retourne False si un arrêt est demandé."""
        r = self.reglages
        pas = r["pas"]
        if not self._commande(f"STEP {pas:g}", mouvement=True):
            return False
        ligne = self._attendre([""], 15 + 180 * pas / r["vitesse"])
        eps, kg = map(float, ligne.split(","))
        deplacement = eps * r["L0"]
        if self.position is not None:
            self.position += deplacement - self._deplacement
        self._deplacement = deplacement
        self.points.append((datetime.now(), eps, kg, kg * 9.81 / r["A0"]))
        if self.message.startswith("ERREUR"):
            raise ErreurMachine(self.message)
        return not self._stop.is_set()

    def _rupture(self):
        contraintes = [p[3] for p in self.points]
        maxi = max(contraintes)
        return len(contraintes) >= 5 and maxi > 0 and contraintes[-1] < (1 - CHUTE_RUPTURE) * maxi

    def incrementer(self):
        if self.etat == "essai" and not self.reglages["auto"] and not self._fil_actif():
            self._lancer(self._mesurer, "essai")

    def _fil_actif(self):
        return self._fil is not None and self._fil.is_alive()

    # --- Arrêt ---
    def terminer(self):
        """Fin demandée par l'opérateur : arrête le moteur et analyse."""
        if self.etat == "essai":
            self._fin_normale = True
            self.urgence()

    def urgence(self):
        """Arrête le moteur. Les mesures déjà acquises sont analysées."""
        self._stop.set()
        if not self.connectee:
            return
        try:
            self._commande("S")
            self._commande("S")
        except (ErreurMachine, serial.SerialException, OSError):
            self.message = "ARRÊT NON TRANSMIS : couper l'alimentation du moteur."
        if self.etat in ("mouvement", "contact", "essai"):
            self.etat = "arret_en_cours"
            en_cours = self._fil

            def cloturer():
                if en_cours is not None:
                    en_cours.join()
                if self.etat == "arret_en_cours":
                    normale = self._fin_normale
                    if len(self.points) >= 10 and self.resultats is None:
                        self._analyser()
                    elif normale:
                        self.message = "Moins de 10 mesures : analyse impossible."
                    if not normale or self.resultats is None:
                        self.etat = "arret"
            self._fil = threading.Thread(target=cloturer, daemon=True)
            self._fil.start()

    # --- Analyse ---
    def _analyser(self):
        self.etat = "analyse"
        try:
            r = MaterialAnalyzer.analyze([p[1] for p in self.points], [p[3] for p in self.points])
        except ValueError as erreur:
            self.etat, self.message = "arret", str(erreur)
            return
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.materiau = str(self._foret.predict(np.array([[r["Su"], r["Sy"], r["E"]]]))[0])
        self.modules = {"V7": r["E"]}
        self.resultats, self.etat = r, "termine"

    def calculer(self, modele):
        """Calcule E avec un autre modèle, en arrière-plan."""
        if self.resultats is None or modele in self.modules or self.calcul:
            return
        self.calcul, modules = modele, self.modules
        points = list(self.points)

        def tache():
            try:
                from young_model import YoungModel
                if modele not in self._young:
                    self._young[modele] = YoungModel(MODELES[modele])
                modules[modele] = self._young[modele].predire([p[1] for p in points], [p[3] for p in points])
            except ImportError:
                modules[modele] = None
                self.message = f"{modele} : installer requirements-ml.txt."
            except Exception as erreur:  # le modèle est facultatif : l'essai reste exploitable
                modules[modele] = None
                self.message = f"{modele} indisponible : {erreur}"
            self.calcul = None
        threading.Thread(target=tache, daemon=True).start()

    def droites(self):
        """Tangente élastique et droite décalée de 0,2 %, à la hauteur de la courbe."""
        r = self.resultats
        y = np.array([0.0, 0.93 * r["Su"]])
        x = (y - r["intercept"]) / r["E"] + r["strain_sorted"][0]
        return x, x + 0.002, y

    # --- Fichiers ---
    def nom_fichier(self):
        nom = re.sub(r"[^\w-]+", "_", self.reglages.get("nom", "")).strip("_") or "essai"
        return f"{datetime.now():%Y%m%d_%H%M%S}_{nom}"

    def exporter_csv(self, chemin):
        r, debut = self.reglages, self.points[0][0]
        entete = [f"Nom_essai: {r['nom'] or 'Sans nom'}", f"Date: {debut:%d/%m/%Y}", f"Heure: {debut:%H:%M:%S}",
                  f"Materiau: {r['materiau'] or 'Inconnu'}",
                  f"L0: {r['L0']:g} mm", f"A0: {r['A0']:g} mm2", f"Pas: {r['pas']:g} mm",
                  f"Vitesse: {r['vitesse']:g} mm/min", f"Mode: {'Automatique' if r['auto'] else 'Manuel'}"]
        if r["auto"]:
            entete.append(f"Pas_de_temps: {r['delai']:g} s")
        entete.append(f"Increments: {len(self.points)}")
        if self.resultats:
            entete.append(f"Materiau_ML: {self.materiau}")
            entete += [f"{cle}: {self.resultats[cle]:.0f} MPa" for cle in ("E", "Sy", "Su")]
            entete.append(f"R2: {self.resultats['r2']:.4f}")
        with open(chemin, "w", newline="", encoding="utf-8") as f:
            f.writelines(f"# {ligne}\n" for ligne in entete)
            f.write("#\n")
            sortie = csv.writer(f)
            sortie.writerow(["timestamp", "etape", "position_mm", "effort_kg", "contrainte_mpa", "deformation"])
            for i, (t, eps, kg, mpa) in enumerate(self.points, 1):
                sortie.writerow([f"{t:%H:%M:%S.%f}"[:-3], i, round(eps * r["L0"], 4), kg, mpa, eps])

    def ajouter_historique(self, chemin=None):
        """Ajoute les résultats de V7 au fichier d'historique, une seule fois par essai."""
        chemin = Path(chemin or EXPORTS / "database_results.csv")
        if self.resultats is None or self.enregistre:
            return chemin
        chemin.parent.mkdir(parents=True, exist_ok=True)
        nouveau = not chemin.exists()
        with open(chemin, "a", newline="", encoding="utf-8") as f:
            sortie = csv.writer(f)
            if nouveau:
                sortie.writerow(["timestamp", "E", "Sy", "Su", "prediction"])
            r = self.resultats
            sortie.writerow([f"{datetime.now():%d/%m/%Y_%H:%M}", *(f"{r[c]:.0f}" for c in ("E", "Sy", "Su")), self.materiau])
        self.enregistre = True
        return chemin
