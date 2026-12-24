# Machine d'essai uniaxiale

Machine de compression réalisée pour un projet de robotique. Un Arduino Mega commande le moteur et lit la force ; une application Python pilote l'essai, trace la courbe contrainte-déformation et en tire le module de Young E, la limite élastique Sy et la contrainte maximale Su. Elle propose aussi une famille de métal.

![Fenêtre de l'application après un essai simulé](docs/images/interface-v7.png)

<table>
  <tr>
    <th width="50%">Conception de la machine</th>
    <th width="50%">Démonstration du prototype</th>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/machine-conception.png" alt="Rendu 3D de la machine avec châssis, mécanisme de compression et boîtier de commande" width="100%"></td>
    <td align="center"><img src="docs/images/prototype-demonstration.jpeg" alt="Démonstration de la machine assemblée avec son enceinte transparente et son interface de commande" width="100%"></td>
  </tr>
</table>

## Installation

Python 3.11 ou plus récent.

```bash
git clone https://github.com/mohamedamineyoukaoui-ops/Robotique__Machine-d-Essai-Uniaxiale-Intelligente.git
cd Robotique__Machine-d-Essai-Uniaxiale-Intelligente
python -m pip install -r requirements.txt
python demo.py       # machine simulée, sans Arduino
python main_gui.py   # vraie machine
```

Pour la machine, installer la bibliothèque HX711 dans l'IDE Arduino, puis téléverser [`machine_essai_compression.ino`](firmware/machine_essai_compression/machine_essai_compression.ino) sur l'Arduino Mega. Vérifier que le fin de course est bien sur la broche 13 : une ancienne version utilisait la broche 8.

## Faire un essai

1. Choisir le port série et cliquer sur **Connecter**.
2. Saisir L₀, A₀, le pas, le délai et la vitesse (0,8 à 250 mm/min). Pour placer le plateau, cliquer d'abord sur **Initialiser** (montée au fin de course, puis descente de 50 mm), puis utiliser la glissière ou **Monter** et **Descendre**.
3. **Démarrer**. Le plateau descend jusqu'au contact (3 kg), qui devient le zéro.
4. En mode automatique, l'essai avance jusqu'à une chute de contrainte de 20 %. En mode manuel, cliquer sur **Avancer d'un pas**, puis sur **Terminer et analyser**. Le pas, le délai et la vitesse peuvent être changés en cours d'essai.
5. Enregistrer les mesures (CSV), le graphique (PNG) ou ajouter le résultat à l'historique. Les fichiers vont par défaut dans `exports/`.

**Sécurité :** le bouton **ARRÊT** (ou `Échap`) passe par le PC, l'USB et l'Arduino. Il ne remplace pas un arrêt d'urgence qui coupe l'alimentation. Pendant la recherche du contact, l'Arduino ne le lit que tous les 0,5 mm, soit jusqu'à 5 s à 6 mm/min.

Après l'analyse, les zones initiale, élastique et plastique sont colorées sous la courbe. Glisser sur le graphique pour zoomer, double-cliquer pour revenir. La courbe peut être affichée lissée ou originale ; les résultats sont les mêmes.

## Fonctionnement

![Schéma du logiciel et de la machine](docs/images/architecture.svg)

L'Arduino renvoie la déformation et la force en kg. La contrainte vaut `σ (MPa) = F × 9,81 / A₀`, avec A₀ en mm².

### Calcul de E, Sy et Su (V7)

![Résultat de V7 sur une courbe simulée](docs/images/courbe-v7.png)

Le début d'une courbe est faussé par le rattrapage des jeux, donc la zone élastique ne commence pas forcément au premier point. V7 la cherche en deux passes :

1. E est la plus forte pente parmi les segments presque parfaitement droits (R² ≥ 0,999), avant l'aplatissement de la courbe.
2. La zone élastique est le plus long segment qui reste droit (R² ≥ 0,985) avec une pente d'au moins 90 % de E.

Sy est l'intersection avec la droite décalée de 0,2 %, Su le maximum de la courbe. Il faut au moins 10 points. Les détails sont dans le [rapport technique](docs/rapport-technique.md).

Sur 600 courbes synthétiques dont E est connu, l'erreur médiane est de 1,7 %, et 436 courbes sont à moins de 10 %. Sur des courbes mesurées provenant de dépôts publics, comparé au E calculé par les auteurs des jeux de données :

| Matériau | Courbes | Écart médian sur E |
| :--- | ---: | ---: |
| Béton | 3 | 0,3 % |
| PLA architecturé | 4 | 3,6 % |
| Micro-treillis | 273 | 4,0 % |
| Mousse PU à cellules ouvertes | 44 | 9,9 % |
| Mousse syntactique | 33 | 32 % |
| Roche | 1 | 79 % |
| Sol | 5 | 86 % |
| Mousse EVA | 5 | 146 % |

V7 marche bien quand la courbe a une vraie partie droite. Il ne convient pas aux roches qui se raidissent, aux sols ou à la mousse EVA.

### Données

Le dossier [`data/`](data/README.md) contient 1 899 courbes de compression mesurées sur 45 matériaux et publiées par d'autres laboratoires : métaux, bois, mousses et treillis, plastiques imprimés, bétons et roches, élastomères.

![Courbes contrainte-déformation par matériau](docs/images/courbes-par-materiau.png)

*Aperçu des courbes rassemblées pendant le projet, 60 au plus par matériau.*

### Modèles pour E

Deux modèles peuvent remplacer le E de V7. Ils sont entraînés sur 807 courbes dont le module est publié : hêtre et bouleau (parallèle et perpendiculaire au fil), béton, béton caoutchouté et PETG imprimé.

| Modèle | Usage | Erreur sur E |
| :--- | :--- | ---: |
| TabPFN v2 | Matériau présent dans les données | 2,4 % |
| V7 + LightGBM | Autre matériau | 4,8 % |
| V7 seul | Référence, sans apprentissage | 5,2 % |

Erreur médiane sur E par matériau, puis moyenne des 7 matériaux, sur des essais non utilisés pour l'entraînement. Les modèles du dépôt sont ensuite réentraînés avec toutes les données, à raison de 120 courbes tirées par matériau pour que le bois ne domine pas.

![Erreur par matériau](docs/images/erreur-young.png)

- Il n'y a ni métal ni élastomère dans ces données. Pour un métal, garder V7.
- TabPFN ne convient qu'aux matériaux présents dans ces données ; il se trompe nettement plus sur les autres.
- L'écart entre V7 + LightGBM et V7 seul est petit. Sur le béton ordinaire, V7 est meilleur.

#### Entraînement

- **Entrée :** chaque courbe est résumée par 44 nombres qui décrivent sa forme (déformations à plusieurs niveaux de contrainte, pentes, aire sous la courbe), sans son échelle.
- **Sortie :** une correction de la raideur de référence. Pour LightGBM, cette référence est le E de V7 ; pour TabPFN, Su divisée par la déformation à la moitié de Su.
- **LightGBM :** 250 petits arbres de 12 feuilles, pas d'apprentissage de 0,05, erreur absolue.
- **TabPFN v2 :** réseau déjà entraîné par ses auteurs. Il n'est pas réentraîné ici : il utilise nos courbes comme exemples.
- **Test :** les courbes sont réparties en quatre parts, et chacune est cachée à son tour pendant l'entraînement. Une série d'essais n'est jamais partagée entre entraînement et test, et tous les matériaux restent présents à l'entraînement.

![Erreur pendant l'entraînement](docs/images/apprentissage.png)

L'erreur de LightGBM continue de baisser sur les essais d'entraînement, mais reste proche de 5 % sur les autres : ajouter des arbres n'aide pas. TabPFN progresse jusqu'à une vingtaine de courbes par matériau, puis se stabilise. Un matériau qui a moins de courbes que demandé, comme le béton, voit les siennes répétées.

Le modèle se choisit dans la fenêtre, sous la valeur de E. En ligne de commande :

```bash
python -m pip install -r requirements-ml.txt
python young_model.py exports/csv/essai.csv --modele lightgbm   # ou tabpfn
python train_young.py --evaluer                                 # refait le tableau
python train_young.py                                           # réentraîne les modèles
```

TabPFN télécharge ses poids à la première utilisation.

### Famille de métal

Un Random Forest de 100 arbres reçoit Su, Sy et E et choisit parmi 11 familles : acier, fontes grise, malléable et nodulaire, alliages d'aluminium, de cuivre et de magnésium, laiton, bronzes au manganèse, d'aluminium et à l'étain. Son exactitude est de 92,4 % sur 289 échantillons de test. Un KNN a aussi été essayé (93,4 %), mais il n'est pas utilisé par l'application.

Le modèle répond toujours un de ces métaux, même pour un plastique, et une erreur sur E peut changer la réponse. Ses données d'entraînement ne sont pas dans le dépôt.

## Machine

<table>
  <tr>
    <th width="50%">Transmission</th>
    <th width="50%">Coffret électrique</th>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/transmission.png" alt="Moteur, chaînes et trois vis" width="100%"></td>
    <td align="center"><img src="docs/images/coffret-electrique.jpg" alt="Moteur, mini-ordinateur, HX711, driver, Arduino, alimentation et arrêt d'urgence" width="100%"></td>
  </tr>
</table>

- **Mécanique :** un moteur pas à pas entraîne trois vis par des chaînes. Elles tournent ensemble et déplacent le coulisseau, qui comprime l'éprouvette.
- **Dimensionnement :** les vis, les écrous et les roulements ont été calculés, et le coulisseau vérifié par éléments finis sous SolidWorks. Ce sont les roulements qui limitent l'effort.
- **Électrique :** l'Arduino commande le driver du moteur et lit le capteur de force à travers un HX711. Un mini-ordinateur fait tourner l'interface.

| | |
| :--- | :--- |
| Effort maximal retenu | 7,06 kN, limité par les roulements (objectif initial : 75 kN) |
| Résolution de déplacement visée | 0,2 mm |
| Dimensions de la machine | 60 × 60 × 80 cm |
| Moteur | 1 600 micropas par tour |
| Avance | 0,67 mm par tour moteur, soit environ 2 388 micropas/mm |
| Course maximale logicielle | 150 mm |
| Communication | USB série, 115200 bauds |

| Câblage | Broche Arduino Mega |
| :--- | :--- |
| HX711 DOUT / SCK | 20 / 21 |
| Moteur STEP / DIR / ENABLE | 3 / 2 / 4 |
| Fin de course haut (actif à l'état bas) | 13 |

| Commande | Action |
| :--- | :--- |
| `L0 50.0` | Définir la longueur initiale (mm) et faire la tare. |
| `CALIB` | Descendre jusqu'au contact et définir le zéro. |
| `STEP 0.1` | Avancer de 0,1 mm, puis renvoyer `déformation,force_kg`. |
| `MOVE -10.0` | Se déplacer sans mesurer. |
| `SPEED 6.0` | Régler la vitesse (mm/min). |
| `HOME` | Remonter jusqu'au fin de course haut. |
| `TARE` | Faire la tare du capteur. |
| `STATUS` | Lire l'état du fin de course. |
| `S` ou `!` | Arrêter le mouvement. |

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Ils utilisent la machine simulée. Ceux des modèles de E sont ignorés si `requirements-ml.txt` n'est pas installé.

## Fichiers

| | |
| :--- | :--- |
| `main_gui.py` | fenêtre |
| `machine.py` | liaison série, essai, arrêt, exports |
| `material_analyzer.py` | algorithme V7 |
| `young_model.py`, `train_young.py`, `models/` | modèles pour E |
| `demo.py` | machine simulée |
| `firmware/` | programme de l'Arduino |
| `data/` | courbes de compression et leurs sources |
| `rf_material_classifier.pkl` | Random Forest de l'application |
| `label_encoder.pkl`, `scaler.pkl`, `knn_model_metadata.json` | restes des essais de classification, non utilisés |
| `docs/figures.py` | trace les graphiques de cette page |

## Sources et remerciements

Merci aux équipes qui ont publié leurs essais. Les modèles pour E utilisent :

- Bois de hêtre et de bouleau : R. Krüger, B. Buchelt, M. Zauer et A. Wagenführ, Zenodo, [10.5281/zenodo.17201843](https://doi.org/10.5281/zenodo.17201843) et [10.5281/zenodo.17208606](https://doi.org/10.5281/zenodo.17208606).
- Béton et béton caoutchouté : A. Alsaif, Mendeley Data, [10.17632/8dx7ghgsvv](https://doi.org/10.17632/8dx7ghgsvv).
- PETG imprimé : M. Korčušková, V. Sevriugina, J. Jančář et P. Lepcio, Zenodo, [10.5281/zenodo.22852285](https://doi.org/10.5281/zenodo.22852285).

Ces données sont sous licence CC BY 4.0. Le dossier `data/` contient aussi des courbes d'autres auteurs, tous cités avec leur licence dans [`data/README.md`](data/README.md).

Built with PriorLabs-TabPFN ([TabPFN v2](https://github.com/PriorLabs/TabPFN)). Nous utilisons aussi [LightGBM](https://github.com/microsoft/LightGBM) et la police [IBM Plex Sans](https://github.com/IBM/plex) (licence SIL OFL 1.1).

### L'équipe

Un grand merci à toute l'équipe et à nos encadrants, réunis sur cette photo autour de la machine, pour leur travail, leurs conseils et leur soutien tout au long du projet.

![L'équipe et les encadrants autour de la machine](docs/images/presentation-projet.jpeg)
