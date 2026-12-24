# Rapport technique - Machine d'essai LASE9

Ce rapport décrit la chaîne de mesure de la machine, l'algorithme V7 et le logiciel. Le mode d'emploi est dans le [README](../README.md).

## 1. Matériel

- Capteur de force relié à un convertisseur HX711 (24 bits).
- Moteur pas à pas et vis : 1 600 micropas par tour, 0,67 mm par tour, soit environ 2 388 micropas par mm.
- Fin de course en haut de la course.
- Arduino Mega : commande le moteur, lit le capteur et répond au PC.

![Schéma du logiciel et de la machine](images/architecture.svg)

## 2. Échanges avec l'Arduino

Le PC envoie une commande par ligne à 115200 bauds et attend la réponse. Les lignes qui commencent par `#` sont des messages. Un essai ressemble à ceci :

```text
PC       L0 50
Arduino  # L0 Configure: 50.00 mm. Tare Ok.
PC       CALIB
Arduino  # CALIB avance: 0.50mm, delta_force=0.012
Arduino  # CALIB OK apres 2.0mm
PC       STEP 0.1
Arduino  0.002000,15.2000        (déformation, force en kg)
...
PC       S
Arduino  # STOP recu - Arret immediat
```

`CALIB` descend par pas de 0,5 mm jusqu'à une augmentation de force de 3 kg, puis remet la force et le déplacement à zéro. La liste complète des commandes est dans le README.

## 3. Filtrage

Le signal est filtré trois fois, deux fois sur l'Arduino et une fois sur le PC.

**Tri de 4 lectures (Arduino).** `medianFilter(4)` lit 4 valeurs espacées de 5 ms, les trie et garde la troisième. Une valeur aberrante isolée est donc éliminée. Avec 4 lectures ce n'est pas exactement la médiane, d'où un léger décalage vers le haut, en grande partie retiré par la tare, qui ne passe pas par ce filtre mais fixe le zéro.

**Moyenne des 5 dernières mesures (Arduino).**

$$y_k = \frac{1}{5} \sum_{j=0}^{4} x_{k-j}$$

L'écart-type d'un bruit indépendant est divisé par $\sqrt{5} \approx 2{,}2$. En contrepartie, la force a environ 2 mesures de retard sur le déplacement, ce qui se voit surtout lorsque le pas est grand.

**Moyenne centrée (PC).**

$$y_i = \frac{1}{7} \sum_{j=-3}^{3} x_{i+j}$$

La fenêtre est de 7 points au plus et se réduit lorsque la montée élastique est courte. Centrée, elle n'ajoute pas de retard. Elle sert uniquement à chercher la zone élastique ; $S_u$ et $S_y$ sont lus sur la courbe non lissée.

## 4. Algorithme V7

Il faut trouver la partie de la courbe où $\sigma = E\,\varepsilon + b$. Le début est faussé par le rattrapage des jeux, et la fin par la plasticité.

![Résultat de V7 sur une courbe simulée](images/courbe-v7.png)

*Courbe simulée. À droite, le début de la même courbe.*

### 4.1. Préparation

1. Les points mesurés après la déformation maximale (décharge) sont retirés.
2. La recherche s'arrête avant l'aplatissement : la montée est découpée en 20 niveaux de contrainte, et on s'arrête au premier dont la pente est inférieure à 20 % de la plus forte pente déjà rencontrée. Le test est répété à plusieurs échelles de contrainte, pour les mousses qui ont un plateau puis se densifient.
3. Un segment peut commencer n'importe où dans les premiers 30 % des points, ce qui laisse de côté la mise en charge.

### 4.2. Les deux passes

Pour chaque segment d'au moins 4 points et 10 % de la zone de recherche, on calcule la droite des moindres carrés et

$$R^2 = 1 - \frac{\sum_k (\sigma_k - E\varepsilon_k - b)^2}{\sum_k (\sigma_k - \bar\sigma)^2}$$

Les pentes négatives ou nulles sont refusées.

- **Passe 1 :** $E$ est la plus forte pente parmi les segments où $R^2 \geq 0{,}999$. Si aucun n'atteint ce seuil, on prend le meilleur $R^2$.
- **Passe 2 :** la zone élastique est le plus long segment où $R^2 \geq 0{,}985$ et dont la pente vaut au moins $0{,}9\,E$. $E$ n'est pas modifié.

L'ancienne règle ($\varepsilon \leq 0{,}2\ \%$) n'est gardée que si elle donne une zone au moins aussi longue, plus linéaire et de pente comparable.

### 4.3. Limite élastique et contrainte maximale

$S_y$ est l'intersection de la courbe avec la droite décalée de 0,2 % :

$$\sigma = E\,(\varepsilon - \varepsilon_0 - 0{,}002) + b$$

Si la courbe ne coupe pas cette droite, par exemple pour un matériau fragile, on prend la contrainte à la fin de la zone élastique.

$S_u$ est le maximum de la courbe non lissée.

## 5. Logiciel

`main_gui.py` contient la fenêtre (PySide6, pyqtgraph) et `machine.py` le pilotage. Les deux sont séparés pour pouvoir tester un essai sans écran ni Arduino.

La fenêtre lit l'état de la machine toutes les 40 ms. Les opérations (connexion, déplacement, essai) tournent dans un autre fil, une seule à la fois, pour ne pas bloquer l'affichage pendant l'attente d'une réponse.

L'arrêt envoie `S` sans attendre la fin de l'opération en cours. Un verrou empêche qu'une commande de mouvement parte après une demande d'arrêt. Si l'Arduino ne répond plus, l'essai s'arrête et les mesures sont conservées.

En mode automatique, l'essai se termine quand la contrainte chute de plus de 20 % par rapport à son maximum.

## 6. Identification du matériau

Un Random Forest de 100 arbres reçoit $[S_u, S_y, E]$ en MPa et choisit parmi 11 familles métalliques. Il répond toujours une de ces familles, même pour un plastique ou du bois. Les scores sont dans le README.

## 7. Bilan

Sur 600 courbes synthétiques, V7 retrouve $E$ avec une erreur médiane de 1,7 %. Il devient peu fiable quand la courbe n'a pas de vraie partie droite (sols, mousse EVA) ou trop peu de points avant la limite élastique.

Points à améliorer :

- mesurer des éprouvettes de module connu sur la machine, pour estimer l'erreur de toute la chaîne ;
- lire la commande d'arrêt plus souvent pendant `CALIB` ;
- ajouter des essais sur métaux aux données des modèles de $E$.
