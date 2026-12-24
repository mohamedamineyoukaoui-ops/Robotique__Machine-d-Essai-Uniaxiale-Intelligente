# Données de compression

1 899 courbes contrainte-déformation de 45 matériaux et 1 340 lignes de paramètres mécaniques publiés, issues d’essais de compression en accès libre.

| Fichier | Contenu |
| :--- | :--- |
| `essais.csv` | Une ligne par courbe : matériau, famille, température, vitesse, source et licence. |
| `courbes.csv.gz` | Points des courbes : `id`, `strain` (mm/mm), `stress_MPa`. |
| `parametres_publies.csv` | E, Sy et Su donnés par les auteurs ; `id_courbe` renvoie à la courbe lorsqu’elle existe. |

- La colonne `mesure` indique si une courbe est en contrainte et déformation vraies ou ingénieur.
- `E_utilisable` vaut `False` lorsque le module publié ne décrit pas la zone élastique ; `remarque` en donne la raison.

**Modifications apportées aux données d’origine :** unités converties en MPa et mm/mm, compression comptée positive, partie en charge seulement, 400 points au plus par courbe, noms de matériaux traduits.

## Remerciements et sources

Merci aux auteurs et aux institutions ci-dessous, dont les essais publiés ont rendu ce travail possible. Toute réutilisation doit citer les sources d’origine.

Les modèles du module de Young utilisent les 807 courbes des sources Zenodo 17201843, 17208606 et 22852285 et Mendeley 8dx7ghgsvv.

| Source | Référence | Licence | Courbes | Lignes de paramètres |
|---|---|---|--:|--:|
| Zenodo 10598216 | Noël, Corentin; Fryer, Barnaby; Baud, Patrick; Violay, Marie (2024). *Water weakening and the compressive brittle strength of carbonates: influence of fracture toughness and static friction*. Zenodo. https://doi.org/10.5281/zenodo.10598216 | CC BY 4.0 | 20 | 0 |
| Zenodo 13829221 | Clemente, Francesco; Lippi, Giulia (2024). *Stress-strain curves of elastomers with different shore hardness*. MAGNELIQ. https://doi.org/10.5281/zenodo.13829221 | CC BY 4.0 | 34 | 0 |
| Zenodo 1423300 | Daniel, Christopher; Fonseca, João Quinta Da (2018). *High Temperature Compression Studies Of Ti64 And Ti407 Alloys Using Dilatometer*. Zenodo. https://doi.org/10.5281/zenodo.1423300 | CC BY 4.0 | 55 | 0 |
| Zenodo 14983287 | Roels, Ellen; Costa Cornellà, Aleix; Brancart, Joost (2025). *A standardized elastomer characterization framework for soft robotics - accompanying dataset*. Vrije Universiteit Brussel. https://doi.org/10.5281/zenodo.14983287 | CC BY 4.0 | 40 | 0 |
| Zenodo 17201843 | Krüger, Robert; Buchelt, Beate; Zauer, Mario; Wagenführ, André (2025). *Dataset on the mechanical behavior of rotary-cut veneer under tensile, compressive, and shear loading for the wood species European beech and birch*. Zenodo. https://doi.org/10.5281/zenodo.17201843 | CC BY 4.0 | 472 | 472 |
| Zenodo 17208606 | Krüger, Robert; Buchelt, Beate; Zauer, Mario; Wagenführ, André (2025). *Dataset on the mechanical behavior of rotary-cut veneer from European beech under tensile, compressive, and shear loading*. Zenodo. https://doi.org/10.5281/zenodo.17208606 | CC BY 4.0 | 153 | 153 |
| Zenodo 17754259 | Piątkiewicz, Wojciech (2025). *Hemp-Lime Composite Compression Test Dataset*. Zenodo. https://doi.org/10.5281/zenodo.17754259 | CC BY 4.0 | 10 | 0 |
| Zenodo 22852285 | Korčušková, Martina; Sevriugina, Veronika; Jančář, Josef; Lepcio, Petr (2026). *Dataset for the research paper 'Mechanics, Fatigue and Fracture of Uniform and Gradient Infill Patterns in 3D-Printed PETG Structures'*. Zenodo. https://doi.org/10.5281/zenodo.22852285 | CC BY 4.0 | 105 | 105 |
| Zenodo 24204009 | Cazares, Erwin; Schuster, Brian (2026). *SS316L dynamic compression: SHPB tests, LS-DYNA simulations and physics-informed constitutive calibrations*. Zenodo. https://doi.org/10.5281/zenodo.24204009 | CC BY 4.0 | 22 | 0 |
| Zenodo 3374512 | Daniel, Christopher Stuart; Peyton, Christian J.; Quinta da Fonseca, João (2019). *High Temperature Compression Studies of a Zr-2.5Nb Alloy using Deformation Dilatometer*. Zenodo. https://doi.org/10.5281/zenodo.3374512 | CC BY 4.0 | 144 | 0 |
| Zenodo 7445990 | Rubio Ruiz, Arturo; Hokka, Mikko (2022). *Mechanical behavior of C45 steel at high temperatures and high strain rates—experimental data set and numerical approach*. Zenodo. https://doi.org/10.5281/zenodo.7445990 | CC BY 4.0 | 101 | 0 |
| Zenodo 25280809 (RockFire) | Czech Academy of Sciences, Institute of Rock Structure and Mechanics; Blahůt, Jan; Racek, Ondřej; Loche, Marco; Rastjoo, Ghazaal (2026). *Influence of wildfires and high temperatures on rock slope stability – Part I: Standard laboratory tests*. Zenodo. https://doi.org/10.5281/zenodo.25280809 | CC BY 4.0 | 0 | 135 |
| Mendeley 8dx7ghgsvv | Alsaif, Abdulaziz (2024). *Stress-strain Data for Rubberized Concrete*. Mendeley Data. https://doi.org/10.17632/8dx7ghgsvv | CC BY 4.0 | 80 | 77 |
| Mendeley dbzdkz95f8 | Tapia, Marcelo (2026). *Experimental and numerical data for FDM-printed PLA and TPU cellular structures under compression and bending*. Mendeley Data. https://doi.org/10.17632/dbzdkz95f8 | CC BY 4.0 | 37 | 36 |
| Mendeley vnwf87dxyn | Dhruv Bhate (2023). *Compression Data for Cellular Materials (Nylon-12 and AlSi10Mg)*. Arizona State University. https://doi.org/10.17632/vnwf87dxyn | CC BY 4.0 | 23 | 0 |
| NIST mds2-3090 | Mates, Steven P.; Lopez-Hawa, Homar (2023). *Dynamic compressive stress-strain curves of aluminum alloy 6061-T6 with rapid heating*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3090 | NIST Open License | 22 | 0 |
| NIST mds2-3746 | Mates, Steven P. (2025). *Dynamic Compressive Stress-Strain Curves for 1018 Carbon Steel Between 23 °C and 940 °C with Rapid Heating*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3746 | NIST Open License | 18 | 0 |
| NIST mds2-3749 | Mates, Steven P. (2025). *Dynamic Compressive Stress-Strain Curves for 1075 Carbon Steel Between 23 °C and 920 °C with Rapid Heating*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3749 | NIST Open License | 25 | 0 |
| NIST mds2-3756 | Mates, Steven P.; Habib, Saadi; Zuback, James; Zhang, Fan (2025). *Compressive Stress-Strain Curves for Wrought and AM Precipitation-Hardenable Stainless Steel at Dynamic Strain Rates at Room Temperature and with Rapid Heating and at Low Strain Rates at Room Temperature*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3756 | NIST Open License | 104 | 0 |
| NIST mds2-3806 | Mates, Steven P.; Siegler, Adam (2025). *Dynamic Compressive Stress-Strain Curves of Aluminum 7075-SS Between 20 °C and 400 °C with Rapid Heating*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3806 | NIST Open License | 18 | 0 |
| NIST mds2-3807 | Mates, Steven; Siegler, Adam (2025). *Dynamic Compressive Stress-Strain Curves of Aluminum 7075-T6 Between 20 °C and 410 °C with Rapid Heating*. National Institute of Standards and Technology. https://doi.org/10.18434/mds2-3807 | NIST Open License | 19 | 0 |
| TUdatalib 2340.10 (Weydt 2020) | Weydt, Leandra M.; Ramírez-Guzmán, Ángel Andrés; Pola, Antonio; Lepillier, Baptiste; Kummerow, Juliane; Mandrone, Giuseppe et al. (2020). *Petrophysical and mechanical rock property database of the Los Humeros and Acoculco geothermal fields (Mexico)*. Technical University of Darmstadt. https://doi.org/10.25534/tudatalib-201.10 | CC BY 4.0 | 0 | 224 |
| Springer s43503-025-00085-3 | Karakul H (2026). *Prediction of Young’s modulus of rock materials by multivariate regression analysis and neuro-fuzzy model*. AI in Civil Engineering. https://doi.org/10.1007/s43503-025-00085-3 | CC BY 4.0 | 0 | 138 |
| [Green-zy/poromat](https://github.com/Green-zy/poromat) | Liu, Ji, Wang, Zhu (2017). *One-Dimensional Constitutive Model for Porous Titanium Alloy*. Metals 7(1):24. https://doi.org/10.3390/met7010024 | MIT | 30 | 0 |
| [dan-slater/paramaterial-examples](https://github.com/dan-slater/paramaterial-examples) | D. Slater, mémoire de MSc, University of Cape Town (AA3104, simulateur Gleeble) | MIT | 70 | 0 |
| [danielpeppe/ml_for_syntactic_foam_stress-strain_curves](https://github.com/danielpeppe/ml_for_syntactic_foam_stress-strain_curves) | Ferguson, Oggioni, Peppe, Whiteside, Fieldsend, Tasdemir (2026). Materials Today Communications 50:114339. https://doi.org/10.1016/j.mtcomm.2025.114339 | MIT | 33 | 0 |
| [maxineAPS/energy-dissipation-metamaterial-dataset](https://github.com/maxineAPS/energy-dissipation-metamaterial-dataset) | Perroni-Scharf, Ferguson, Butruille, Portela, Konaković Luković (2025). SIGGRAPH 2025. https://doi.org/10.1145/3721238.3730759 | CC BY 4.0 | 264 | 0 |

- **Bétons (Mendeley 8dx7ghgsvv) :** A. Alsaif a numérisé une partie des courbes à partir d’articles d’autres équipes, nommées dans la colonne `equipe`.
- **Roches (Springer s43503-025-00085-3) :** compilation de la littérature ; la colonne `variante` donne la référence d’origine de chaque ligne.
- **NIST :** données du National Institute of Standards and Technology, https://www.nist.gov/open/license. Le NIST ne cautionne pas ce travail.

## Licences

Chaque ligne garde la licence de sa source : [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [NIST Open License](https://www.nist.gov/open/license) ou MIT.

### Notice MIT

- poromat : Copyright (c) 2025, Yun Zhou
- paramaterial-examples : Copyright (c) 2023 dan-slater
- ml_for_syntactic_foam_stress-strain_curves : Copyright (c) 2025 Daniel Peppe

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
