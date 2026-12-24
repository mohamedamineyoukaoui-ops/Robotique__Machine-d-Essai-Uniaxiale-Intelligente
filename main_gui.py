"""Interface graphique de la machine d'essai.

Le pilotage et l'analyse sont dans machine.py ; cette fenêtre affiche son état
et transmet les actions de l'opérateur.
"""
import sys
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from pyqtgraph.exporters import ImageExporter
from PySide6.QtCore import QByteArray, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget)

from machine import COURSE_MM, ETATS, EXPORTS, MODELES, Machine, nombre

ASSETS = Path(__file__).resolve().parent / "assets"
CHEVRON = (ASSETS / "chevron.svg").as_posix()
POLICE = "IBM Plex Sans"

# (clair, sombre)
COULEURS = {
    "fond": ("#f3f4f6", "#101214"), "carte": ("#ffffff", "#1a1d21"), "bord": ("#e1e4e8", "#2b3036"),
    "champ": ("#f7f8fa", "#22262b"), "texte": ("#16191d", "#f1f3f5"), "discret": ("#626b76", "#9aa4af"),
    "accent": ("#1f6fd6", "#3b86e8"), "accent_survol": ("#185bb2", "#5598ee"),
    "arret": ("#c9302c", "#d0403b"), "arret_survol": ("#a82622", "#e2544f"), "ok": ("#1a7f4b", "#3fb27a"),
}
# Couleur et opacité (0 à 255)
ZONES = {"initiale": ("#14b8a6", 90), "élastique": ("#f5a524", 75), "plastique": ("#7c6cf0", 36)}
ICONES = {
    "actualiser": "M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6",
    "sombre": "M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z",
    "clair": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3"
             "l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4",
    "agrandir": "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
    "recadrer": "M4 4v16h16M8 15l4-5 3 3 5-7",
}
CONSEILS = {
    "deconnecte": "Choisir le port série, puis cliquer sur Connecter.",
    "pret": "Régler l'essai, placer le plateau si besoin, puis cliquer sur Démarrer.",
    "contact": "Le plateau descend jusqu'au contact avec l'éprouvette.",
    "termine": "Exporter les résultats ou remonter le plateau avant un nouvel essai.",
}

STYLE = """
QWidget {{ color: {texte}; font-family: '{police}', 'Segoe UI'; font-size: 13px; }}
#fenetre {{ background: {fond}; }}
QLabel {{ background: transparent; }}
#carte {{ background: {carte}; border: 1px solid {bord}; border-radius: 10px; }}
#titre {{ font-size: 20px; font-weight: 600; }}
#section {{ font-size: 14px; font-weight: 600; }}
#discret {{ color: {discret}; }}
#petit {{ color: {discret}; font-size: 12px; }}
#mesure {{ font-size: 20px; font-weight: 600; }}
#valeur {{ font-size: 24px; font-weight: 600; }}
#resume {{ font-size: 15px; font-weight: 600; }}
#pastille {{ border-radius: 13px; padding: 4px 13px; font-weight: 600; background: {carte}; border: 1px solid {bord}; }}
QLineEdit, QComboBox {{ background: {champ}; border: 1px solid {bord}; border-radius: 7px; padding: 6px 9px; min-height: 19px; }}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {accent}; }}
#icone {{ padding: 8px; }}
QComboBox[editable="true"] {{ padding: 6px 0 6px 6px; }}
QComboBox[editable="true"]::drop-down {{ width: 20px; }}
QComboBox QLineEdit {{ background: transparent; border: none; padding: 0; min-height: 0; }}
QGraphicsView {{ background: {carte}; border: none; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {carte}; border: 1px solid {bord}; selection-background-color: {accent}; selection-color: white; }}
QPushButton {{ background: {champ}; border: 1px solid {bord}; border-radius: 8px; padding: 8px 12px; font-weight: 600; }}
QPushButton:hover {{ background: {bord}; }}
QPushButton:focus {{ border: 1px solid {accent}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {discret}; background: transparent; }}
QSlider::groove:vertical {{ background: {bord}; width: 4px; border-radius: 2px; }}
QSlider::handle:vertical {{ background: {accent}; height: 18px; margin: 0 -7px; border-radius: 9px; }}
QSlider::handle:vertical:disabled {{ background: {discret}; }}
QPushButton:disabled {{ color: {discret}; background: transparent; }}
#principal {{ background: {accent}; border-color: {accent}; color: white; padding: 11px; }}
#principal:hover {{ background: {accent_survol}; }}
#principal:disabled {{ background: {champ}; border-color: {bord}; color: {discret}; }}
#arret {{ background: {arret}; border-color: {arret}; color: white; font-size: 14px; padding: 14px; }}
#arret:hover {{ background: {arret_survol}; }}
#gauche {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
#droite {{ border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none; }}
#gauche:checked, #droite:checked {{ background: {accent}; border-color: {accent}; color: white; }}
"""


class AxeFrancais(pg.AxisItem):
    def tickStrings(self, *args):
        return [t.replace(".", ",") for t in super().tickStrings(*args)]


def decimales(v):
    """Une décimale à partir de 10, davantage pour les petites valeurs."""
    n = 1 if abs(v) >= 10 or v == 0 else 2 if abs(v) >= 0.1 else 3
    return f"{v:.{n}f}".replace(".", ",")


def garder_rupture(lisse, mesure):
    """Reprend les points mesurés à partir de la rupture, que la moyenne glissante étalerait."""
    pic = int(mesure.argmax())
    chutes = np.flatnonzero(np.diff(mesure[pic:]) < -0.1 * mesure[pic])
    if len(chutes) == 0:
        return lisse
    debut = max(0, pic + chutes[0] - 2)
    return np.concatenate([lisse[:debut], mesure[debut:]])


def afficher(mpa):
    """Valeur et unité lisibles : 200900 -> ('200,9', 'GPa')."""
    v, unite = (mpa / 1000, "GPa") if abs(mpa) >= 10000 else (mpa, "MPa")
    return decimales(v), unite


def etiquette(texte="", nom=""):
    w = QLabel(texte)
    w.setObjectName(nom)
    return w


def bouton(texte, action, nom=""):
    b = QPushButton(texte)
    b.setObjectName(nom)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: action())
    return b


def icone(nom, couleur):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONES[nom]}" fill="none" '
           f'stroke="{couleur}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    image = QPixmap(72, 72)
    image.fill(Qt.transparent)
    peintre = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(peintre)
    peintre.end()
    return QIcon(image)


def bouton_icone(nom, aide, action):
    b = bouton("", action, "icone")
    b.setIconSize(QSize(18, 18))
    b.setFixedSize(37, 37)
    b.setProperty("icone", nom)
    b.setToolTip(aide)
    b.setAccessibleName(aide)
    return b


def carte(largeur=None):
    f = QFrame(objectName="carte")
    if largeur:
        f.setFixedWidth(largeur)
    v = QVBoxLayout(f)
    v.setContentsMargins(18, 16, 18, 18)
    v.setSpacing(8)
    return f, v


def alternative(groupe, *textes):
    """Deux boutons accolés dont un seul est choisi."""
    h = QHBoxLayout()
    h.setSpacing(0)
    boutons = [QPushButton(t, objectName=n, checkable=True) for t, n in zip(textes, ("gauche", "droite"))]
    for b in boutons:
        groupe.addButton(b)
        h.addWidget(b, 1)
    boutons[0].setChecked(True)
    return h, *boutons


class Choix(QComboBox):
    """Champ libre avec des valeurs proposées."""

    def __init__(self, valeurs, valeur):
        super().__init__(editable=True)
        self.addItems(valeurs)
        self.setCurrentText(valeur)
        self.text, self.setText = self.currentText, self.setCurrentText
        self.editingFinished = self.lineEdit().editingFinished


class Glissiere(QSlider):
    """Ne bouge qu'à la souris, pour éviter un déplacement involontaire."""

    def __init__(self):
        super().__init__(Qt.Vertical, minimum=0, maximum=int(10 * COURSE_MM), pageStep=0, singleStep=0)
        self.setInvertedAppearance(True)  # 0 en haut, comme sur la machine
        self.setFocusPolicy(Qt.NoFocus)

    def wheelEvent(self, evenement):
        evenement.ignore()


class Vue(pg.ViewBox):
    """Glisser pour zoomer sur un rectangle, double-clic pour revenir à la vue entière."""

    def __init__(self):
        super().__init__(enableMenu=False)
        self.setMouseMode(self.RectMode)

    def mouseDoubleClickEvent(self, evenement):
        self.enableAutoRange()
        evenement.accept()


class Fenetre(QWidget):
    def __init__(self, machine):
        super().__init__(objectName="fenetre")
        for fichier in (ASSETS / "polices").glob("*.ttf"):
            QFontDatabase.addApplicationFont(str(fichier))
        self.setWindowTitle("Machine d'essai uniaxiale")
        self.resize(1320, 760)
        self.setMinimumSize(1120, 660)
        self.essai, self._vu = machine, None
        page = QVBoxLayout(self)
        page.setContentsMargins(20, 14, 20, 20)
        page.setSpacing(12)
        page.addLayout(self._entete())
        corps = QHBoxLayout()
        corps.setSpacing(14)
        corps.addWidget(self._reglages())
        corps.addWidget(self._graphique(), 1)
        droite = QVBoxLayout()
        droite.setSpacing(14)
        droite.addWidget(self._resultats(), 1)
        droite.addWidget(self._plateau())
        corps.addLayout(droite)
        page.addLayout(corps, 1)
        QShortcut(QKeySequence("Esc"), self, activated=self.essai.urgence, context=Qt.ApplicationShortcut)
        QShortcut(QKeySequence("F11"), self, activated=self.plein_ecran)
        self.actualiser_ports()
        self.appliquer_theme()
        self.minuteur = QTimer(self, interval=40, timeout=self.actualiser)
        self.minuteur.start()

    # --- Zones ---
    def _entete(self):
        h = QHBoxLayout()
        h.setSpacing(8)
        self.pastille = etiquette("", "pastille")
        h.addWidget(etiquette("Essai de compression", "titre"))
        h.addSpacing(8)
        h.addWidget(self.pastille)
        h.addStretch()
        self.port = QComboBox()
        self.port.setMinimumWidth(130)
        self.port.setAccessibleName("Port série")
        self.b_ports = bouton_icone("actualiser", "Actualiser les ports", self.actualiser_ports)
        self.b_connexion = bouton("Connecter", self.basculer_connexion)
        self.theme = bouton_icone("sombre", "Thème clair ou sombre", lambda: None)
        self.theme.setCheckable(True)
        self.theme.toggled.connect(self.appliquer_theme)
        self.b_ecran = bouton_icone("agrandir", "Plein écran (F11)", self.plein_ecran)
        for w in (self.port, self.b_ports, self.b_connexion):
            h.addWidget(w)
        h.addSpacing(12)
        h.addWidget(self.theme)
        h.addWidget(self.b_ecran)
        return h

    def _champs(self, v, lignes):
        g = QGridLayout()
        g.setVerticalSpacing(8)
        g.setColumnStretch(0, 1)
        champs = []
        for i, (nom, valeur, unite, *choix) in enumerate(lignes):
            e = Choix(choix[0], valeur) if choix else QLineEdit(valeur)
            e.setFixedWidth(88)
            (e.lineEdit() if choix else e).setAlignment(Qt.AlignRight)
            e.setAccessibleName(nom)
            u = etiquette(unite, "petit")
            u.setFixedWidth(46)
            g.addWidget(etiquette(nom, "discret"), i, 0)
            g.addWidget(e, i, 1)
            g.addWidget(u, i, 2)
            champs.append(e)
        v.addLayout(g)
        return champs

    def _reglages(self):
        f, v = carte(290)
        v.addWidget(etiquette("Éprouvette", "section"))
        self.nom = QLineEdit(placeholderText="Nom de l'essai")
        self.materiau = QLineEdit(placeholderText="Matériau")
        h = QHBoxLayout()
        h.addWidget(self.nom, 3)
        h.addWidget(self.materiau, 2)
        v.addLayout(h)
        self.L0, self.A0 = self._champs(v, [("Longueur L₀", "50", "mm"), ("Section A₀", "100", "mm²")])
        v.addSpacing(12)
        v.addWidget(etiquette("Chargement", "section"))
        h, self.auto, self.manuel = alternative(QButtonGroup(self), "Automatique", "Manuel")
        v.addLayout(h)
        self.pas, self.delai, self.vitesse = self._champs(
            v, [("Pas", "0,1", "mm", ["0,05", "0,1", "0,2", "0,5", "1", "2", "5"]), ("Délai", "1", "s"),
                ("Vitesse", "6", "mm/min")])
        for champ in (self.pas, self.delai, self.vitesse):
            champ.editingFinished.connect(self.modifier_essai)
        v.addStretch()
        self.b_demarrer = bouton("Démarrer", self.demarrer, "principal")
        self.b_pas = bouton("Avancer d'un pas", self.essai.incrementer)
        self.b_fin = bouton("Terminer et analyser", self.essai.terminer)
        self.b_arret = bouton("ARRÊT  (Échap)", self.essai.urgence, "arret")
        for b in (self.b_demarrer, self.b_pas, self.b_fin, self.b_arret):
            v.addWidget(b)
        return f

    def _graphique(self):
        f, v = carte()
        h = QHBoxLayout()
        self.mesures = {}
        for nom in ("Contrainte", "Déformation", "Force", "Points"):
            c = QVBoxLayout()
            c.setSpacing(0)
            self.mesures[nom] = etiquette("–", "mesure")
            c.addWidget(etiquette(nom, "petit"))
            c.addWidget(self.mesures[nom])
            h.addLayout(c, 1)
        choix, self.lissee, self.originale = alternative(QButtonGroup(self), "Lissée", "Originale")
        self.lissee.toggled.connect(self.dessiner)
        self.b_vue = bouton_icone("recadrer", "Vue entière. Glisser sur la courbe pour zoomer, double-clic pour revenir.",
                                  lambda: self.plot.enableAutoRange())
        v.addLayout(h)
        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget(viewBox=Vue(), axisItems={c: AxeFrancais(c) for c in ("left", "bottom")})
        self.plot.setFrameShape(QFrame.NoFrame)
        self.plot.hideButtons()
        self.plot.plotItem.vb.setDefaultPadding(0.05)
        self.zones = {}
        self.legende = self.plot.addLegend(offset=(-70, -50))
        for nom, (couleur, opacite) in ZONES.items():
            teinte = pg.mkColor(couleur)
            teinte.setAlpha(opacite)
            self.zones[nom] = self.plot.plot(pen=None, fillLevel=0, brush=teinte)
            self.zones[nom].setZValue(-10)
        self.courbe = self.plot.plot()
        self.initiale, self.tangente, self.decalee = self.plot.plot(), self.plot.plot(), self.plot.plot()
        self.reperes = pg.ScatterPlotItem(size=12)
        self.plot.addItem(self.reperes)
        self.noms = {n: pg.TextItem("  Sy" if n == "Sy" else n, anchor=a) for n, a in
                     {"E": (1, 1), "0,2 %": (0, 1), "Su": (0.5, 1.35), "Sy": (0, 0)}.items()}
        self.curseur = pg.InfiniteLine(angle=90)
        self.lecture = pg.TextItem(anchor=(0, 1))
        self.point = pg.ScatterPlotItem(size=9)
        for w in (*self.noms.values(), self.curseur, self.lecture, self.point):
            self.plot.addItem(w, ignoreBounds=True)
            w.hide()
        self.plot.scene().sigMouseMoved.connect(self._survol)
        v.addWidget(self.plot, 1)
        self.message = etiquette("", "petit")
        self.message.setMinimumWidth(10)
        bas = QHBoxLayout()
        bas.addWidget(self.message, 1)
        bas.addLayout(choix)
        bas.addWidget(self.b_vue)
        v.addLayout(bas)
        return f

    def _plateau(self):
        f, cadre = carte(290)
        h = QHBoxLayout()
        self.position = etiquette("", "discret")
        h.addWidget(etiquette("Plateau", "section"), 1)
        h.addWidget(self.position)
        cadre.addLayout(h)
        self.glissiere = Glissiere()
        self.glissiere.setAccessibleName("Position du plateau")
        self.glissiere.sliderReleased.connect(
            lambda: self._tenter(self.essai.aller_a, self.glissiere.value() / 10, self.vitesse_libre.text()))
        course = QVBoxLayout()
        course.setSpacing(2)
        for w in (etiquette("0", "petit"), self.glissiere, etiquette("150", "petit")):
            course.addWidget(w, w is self.glissiere, Qt.AlignHCenter)
        v = QVBoxLayout()
        v.setSpacing(8)
        self.distance, self.vitesse_libre = self._champs(v, [("Distance", "5", "mm"), ("Vitesse", "6", "mm/min")])
        self.vitesse_libre.editingFinished.connect(self.modifier_vitesse_libre)
        h = QHBoxLayout()
        self.b_monter = bouton("Monter", lambda: self.deplacer(-1))
        self.b_descendre = bouton("Descendre", lambda: self.deplacer(1))
        h.addWidget(self.b_monter, 1)
        h.addWidget(self.b_descendre, 1)
        v.addLayout(h)
        self.b_init = bouton("Initialiser", self.initialiser)
        self.b_init.setToolTip("Monte au fin de course, puis descend de 50 mm")
        v.addWidget(self.b_init)
        h = QHBoxLayout()
        h.setSpacing(14)
        h.addLayout(course)
        h.addLayout(v, 1)
        cadre.addLayout(h)
        self.saisies = [self.nom, self.materiau, self.L0, self.A0, self.auto, self.manuel, self.distance]
        self.saisies_essai = [self.pas, self.delai, self.vitesse]
        return f

    def _resultats(self):
        f, v = carte(290)
        v.setSpacing(2)
        v.addWidget(etiquette("Résultats", "section"))
        v.addSpacing(8)
        self.valeurs = {}

        def valeur(cle, nom, style="valeur"):
            c = QVBoxLayout()
            c.setSpacing(0)
            self.valeurs[cle] = etiquette("–", style)
            c.addWidget(etiquette(nom, "petit"))
            c.addWidget(self.valeurs[cle])
            return c

        def ligne(*colonnes):
            h = QHBoxLayout()
            for c in colonnes:
                h.addLayout(c, 1)
            v.addLayout(h)
        ligne(valeur("E", "Module de Young E"))
        self.modele = QComboBox()
        self.modele.addItems(list(MODELES))
        self.modele.setAccessibleName("Modèle utilisé pour E")
        self.modele.setToolTip("Méthode utilisée pour E. Garder V7 pour les métaux.")
        self.modele.textActivated.connect(self.essai.calculer)
        v.addSpacing(4)
        v.addWidget(self.modele)
        v.addSpacing(12)
        ligne(valeur("Sy", "Limite élastique Sy", "mesure"), valeur("Su", "Maximum Su", "mesure"))
        v.addSpacing(12)
        ligne(valeur("materiau", "Métal proposé", "resume"), valeur("r2", "R² de la droite", "resume"))
        v.addStretch()
        h = QHBoxLayout()
        h.setSpacing(8)
        self.b_csv = bouton("CSV", self.csv)
        self.b_csv.setToolTip("Exporter les mesures")
        self.b_png = bouton("PNG", self.png)
        self.b_png.setToolTip("Exporter le graphique")
        self.b_historique = bouton("Historique", self.historique)
        self.b_historique.setToolTip("Ajouter les résultats à l'historique")
        for b, largeur in ((self.b_csv, 2), (self.b_png, 2), (self.b_historique, 3)):
            h.addWidget(b, largeur)
        v.addLayout(h)
        return f

    # --- Actions ---
    def _tenter(self, action, *arguments):
        """Exécute une action et affiche une saisie incorrecte."""
        try:
            action(*arguments)
            return True
        except ValueError as erreur:
            QMessageBox.warning(self, "Réglages", str(erreur))
            return False

    def actualiser_ports(self):
        self.port.clear()
        self.port.addItems(self.essai.ports())

    def basculer_connexion(self):
        if self.essai.connectee:
            self.essai.deconnecter()
        else:
            self._tenter(self.essai.connecter, self.port.currentText())

    def deplacer(self, sens):
        def action():
            distance = nombre(self.distance.text(), "Déplacement")
            self.essai.deplacer(sens * distance, self.vitesse_libre.text())
        self._tenter(action)

    def initialiser(self):
        reponse = QMessageBox.question(
            self, "Initialiser", "La machine va monter au fin de course, puis descendre de 50 mm.\n"
            "Vérifier que rien ne se trouve sur le trajet du plateau. Continuer ?")
        if reponse == QMessageBox.Yes:
            self._tenter(self.essai.initialiser, self.vitesse_libre.text())

    def demarrer(self):
        if self._tenter(self.essai.demarrer, self.nom.text(), self.L0.text(), self.A0.text(), self.pas.text(),
                        self.delai.text(), self.vitesse.text(), self.auto.isChecked(), self.materiau.text()):
            self.modele.setCurrentText("V7")
            self.plot.enableAutoRange()

    def modifier_essai(self):
        """Applique le pas, le délai et la vitesse pendant l'essai."""
        if self.essai.etat in ("contact", "essai"):
            try:
                self.essai.modifier_essai(self.pas.text(), self.delai.text())
                if nombre(self.vitesse.text(), "Vitesse") != self.essai.reglages["vitesse"]:
                    self.essai.changer_vitesse(self.vitesse.text())
            except ValueError as erreur:
                self.essai.message = str(erreur)

    def modifier_vitesse_libre(self):
        if self.essai.etat == "mouvement":
            try:
                self.essai.changer_vitesse(self.vitesse_libre.text())
            except ValueError as erreur:
                self.essai.message = str(erreur)

    def plein_ecran(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _chemin(self, titre, dossier, extension):
        (EXPORTS / dossier).mkdir(parents=True, exist_ok=True)
        propose = EXPORTS / dossier / f"{self.essai.nom_fichier()}.{extension}"
        return QFileDialog.getSaveFileName(self, titre, str(propose), f"{extension.upper()} (*.{extension})")[0]

    def _ecrire(self, action, chemin):
        try:
            action(chemin)
            self.essai.message = f"Enregistré : {chemin}"
        except OSError as erreur:
            QMessageBox.warning(self, "Enregistrement", str(erreur))

    def csv(self):
        if chemin := self._chemin("Exporter les mesures", "csv", "csv"):
            self._ecrire(self.essai.exporter_csv, chemin)

    def png(self):
        def action(chemin):
            image = ImageExporter(self.plot.plotItem)
            image.parameters()["width"] = 1800
            image.export(chemin)
        if chemin := self._chemin("Exporter le graphique", "images", "png"):
            self._ecrire(action, chemin)

    def historique(self):
        self._ecrire(self.essai.ajouter_historique, EXPORTS / "database_results.csv")

    def closeEvent(self, evenement):
        self.minuteur.stop()
        self.essai.quitter()
        evenement.accept()

    def appliquer_theme(self, *_):
        c = self.c = {k: v[self.theme.isChecked()] for k, v in COULEURS.items()}
        self.theme.setProperty("icone", "clair" if self.theme.isChecked() else "sombre")
        for b in self.findChildren(QPushButton, "icone"):
            b.setIcon(icone(b.property("icone"), c["texte"]))
        self.setStyleSheet(STYLE.format(police=POLICE, chevron=CHEVRON, **c))
        self.plot.setBackground(c["carte"])
        police = QFont(POLICE, 10)
        for cote, nom in (("left", "Contrainte (MPa)"), ("bottom", "Déformation (%)")):
            a = self.plot.getAxis(cote)
            a.enableAutoSIPrefix(False)
            a.setPen(c["bord"])
            a.setTextPen(c["discret"])
            a.setTickFont(police)
            a.setStyle(tickLength=0, tickTextOffset=8)
            a.setLabel(nom, **{"color": c["discret"], "font-size": "10pt", "font-family": POLICE})
        self.plot.showGrid(x=True, y=True, alpha=0.35)
        self.courbe.setPen(pg.mkPen(c["accent"], width=2.4))
        self.tangente.setPen(pg.mkPen(c["texte"], width=1.4, style=Qt.DashLine))
        self.decalee.setPen(pg.mkPen(c["discret"], width=1.4, style=Qt.DotLine))
        for p in (self.reperes, self.point):
            p.setBrush(c["accent"])
            p.setPen(pg.mkPen(c["carte"], width=2))
        for n, w in self.noms.items():
            w.setColor(c["discret" if n == "0,2 %" else "texte"])
            w.setFont(QFont(POLICE, 11, QFont.DemiBold))
        self.initiale.setPen(pg.mkPen(ZONES["initiale"][0], width=2.5, style=Qt.DotLine))
        self.legende.setLabelTextColor(c["texte"])
        self.curseur.setPen(pg.mkPen(c["discret"], width=1))
        self.lecture.setColor(c["texte"])
        self.lecture.fill = pg.mkBrush(c["champ"])
        self.lecture.border = pg.mkPen(c["bord"])
        self._vu = None

    def _survol(self, position):
        pts, vue = self.essai.points, self.plot.plotItem.vb
        visible = bool(pts) and vue.sceneBoundingRect().contains(position)
        for w in (self.curseur, self.lecture, self.point):
            w.setVisible(visible)
        if visible:
            x = vue.mapSceneToView(position).x()
            p = min(pts, key=lambda q: abs(100 * q[1] - x))
            self.curseur.setPos(100 * p[1])
            self.point.setData([100 * p[1]], [p[3]])
            (x0, x1), _ = vue.viewRange()
            self.lecture.setAnchor((1.08 if 100 * p[1] > (x0 + x1) / 2 else -0.08, 1.2))
            self.lecture.setText(f"{decimales(p[3])} MPa\n{100 * p[1]:.3f} %".replace(".", ","))
            self.lecture.setPos(100 * p[1], p[3])

    def actualiser(self):
        x = self.essai
        actif = x.active
        couleur = self.c[{"deconnecte": "discret", "arret": "arret", "arret_en_cours": "arret",
                          "pret": "ok", "termine": "ok"}.get(x.etat, "accent")]
        self.pastille.setText(f"<span style='color:{couleur}'>●</span>&nbsp; {ETATS[x.etat]}")
        self.port.setEnabled(not x.connectee and not actif)
        self.b_ports.setEnabled(not x.connectee and not actif)
        self.b_connexion.setText("Déconnecter" if x.connectee else "Connecter")
        self.b_connexion.setEnabled(not actif)
        for w in self.saisies:
            w.setEnabled(not actif)
        for w in self.saisies_essai:
            w.setEnabled(not actif or x.etat in ("contact", "essai"))
        self.vitesse_libre.setEnabled(not actif or x.etat == "mouvement")
        for b in (self.b_demarrer, self.b_monter, self.b_descendre, self.b_init):
            b.setEnabled(x.connectee and not actif)
        self.b_pas.setVisible(self.manuel.isChecked())
        self.b_pas.setEnabled(x.etat == "essai" and not x.reglages["auto"])
        self.b_fin.setEnabled(x.etat == "essai")
        self.b_arret.setEnabled(x.connectee)
        position = x.position_estimee
        self.glissiere.setEnabled(x.connectee and position is not None and (not actif or x.suivi))
        self.glissiere.setToolTip("Initialiser la machine pour utiliser la glissière" if position is None else "")
        if self.glissiere.isSliderDown():
            position = self.glissiere.value() / 10
        elif position is not None:
            self.glissiere.setValue(round(10 * position))
        self.position.setText("à initialiser" if position is None else f"{position:.1f} mm".replace(".", ","))
        for b in (self.b_csv, self.b_png):
            b.setEnabled(bool(x.points) and not actif)
        self.b_historique.setEnabled(x.resultats is not None and not x.enregistre and not actif)
        message = x.message or CONSEILS.get(x.etat, "")
        if x.etat == "essai" and not x.message and not x.reglages["auto"]:
            message = "Cliquer sur Avancer d'un pas, puis sur Terminer et analyser."
        self.message.setText(message)
        self.message.setToolTip(message)
        r = x.resultats
        for cle, w in self.valeurs.items():
            if r is None:
                t = "–"
            elif cle == "materiau":
                t = x.materiau.capitalize()
            elif cle == "r2":
                t = f"{r['r2']:.4f}".replace(".", ",")
            elif cle == "E" and self.modele.currentText() not in x.modules:
                t = "Calcul…"
            elif cle == "E" and x.modules[self.modele.currentText()] is None:
                t = "Indisponible"
            else:
                v, u = afficher(x.modules[self.modele.currentText()] if cle == "E" else r[cle])
                t = f"{v} <span style='font-size:13px; font-weight:400; color:{self.c['discret']}'>{u}</span>"
            w.setText(t)
        vu = (len(x.points), x.etat)
        if vu != self._vu:
            self._vu = vu
            self.dessiner()

    def dessiner(self, *_):
        pts, r = list(self.essai.points), self.essai.resultats
        if pts:
            _, eps, kg, mpa = pts[-1]
            textes = (f"{decimales(mpa)} MPa", f"{100 * eps:.3f} %", f"{kg * 9.81 / 1000:.2f} kN", str(len(pts)))
        else:
            textes = ("–",) * 4
            self.plot.setRange(xRange=(0, 3), yRange=(0, 500))
        for w, t in zip(self.mesures.values(), textes):
            w.setText(t.replace(".", ","))
        x, y = np.array([p[1] for p in pts], float), np.array([p[3] for p in pts], float)
        if self.lissee.isChecked() and r:
            x, y = r["strain_sorted"], garder_rupture(r["smooth_stress"], r["stress_sorted"])
        elif self.lissee.isChecked() and len(y) >= 7:
            lisse = np.convolve(y, np.ones(7), "same") / np.convolve(np.ones(len(y)), np.ones(7), "same")
            y = garder_rupture(lisse, y)
        self.courbe.setData(100 * x, y)
        self.legende.clear()
        for w in (*self.zones.values(), self.initiale, self.tangente, self.decalee, self.reperes):
            w.setData([], [])
        for w in self.noms.values():
            w.setVisible(False)
        if r:
            x, x2, y = self.essai.droites()
            self.tangente.setData(100 * x, y)
            self.decalee.setData(100 * x2, y)
            k = int(r["stress_sorted"].argmax())
            places = {"E": (x[1], y[1]), "0,2 %": (x2[1], y[1]), "Su": (r["strain_sorted"][k], r["Su"])}
            places["Sy"] = (r["last_elastic_eps"] if r["eps_yield"] is None else r["eps_yield"], r["Sy"])
            self._dessiner_zones(r, *self.courbe.getOriginalDataset())
            for n, (ex, sy) in places.items():
                self.noms[n].setPos(100 * ex, sy)
                self.noms[n].show()
            self.reperes.setData([100 * places[n][0] for n in ("Su", "Sy") if n in places],
                                 [places[n][1] for n in ("Su", "Sy") if n in places])

    def _dessiner_zones(self, r, x, y):
        """Colore sous la courbe les zones initiale, élastique et plastique."""
        e = r["strain_sorted"]
        debut, fin = r["elastic_strain"][0], r["elastic_strain"][-1]
        bornes = {"initiale": (e[0], debut), "élastique": (debut, fin), "plastique": (fin, e[-1])}
        for nom, (a, b) in bornes.items():
            if b <= a:
                continue
            dedans = (x >= 100 * a - 1e-9) & (x <= 100 * b + 1e-9)
            self.zones[nom].setData(x[dedans], y[dedans])
            texte = f"Zone {nom}"
            if nom == "initiale" and len(r["init_strain"]) > 1:
                debut_courbe = r["init_strain"]
                self.initiale.setData(100 * debut_courbe, r["E_init"] * (debut_courbe - e[0]) + r["b_init"])
                texte += f" (pente {' '.join(afficher(r['E_init']))})"
            self.legende.addItem(pg.ScatterPlotItem(symbol="s", size=11, brush=ZONES[nom][0], pen=pg.mkPen(None)),
                                 f"<span style='font-family: {POLICE}'>{texte}</span>")


def lancer(creer):
    application = QApplication(sys.argv)
    fenetre = creer()
    fenetre.show()
    sys.exit(application.exec())


if __name__ == "__main__":
    lancer(lambda: Fenetre(Machine()))
