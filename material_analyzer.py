"""Extraction des propriétés mécaniques (E, Sy, Su) d'une courbe contrainte-déformation.

Algorithme V7 « Double passe / Pic de raideur » :

* Passe 1 : pente maximale parmi les segments très linéaires (R² >= 0.999).
  C'est le module de Young E.
* Passe 2 : segment le plus long avec R² >= 0.985 et une pente >= 90 % de E.
  C'est l'étendue de la zone élastique ; elle ne modifie pas E.

Seule la partie en charge est analysée, la zone élastique est cherchée avant
l'aplatissement de la courbe, et seules les pentes positives sont acceptées.

Le segment peut commencer après le premier point : la zone de mise en charge
(« toe ») est donc ignorée automatiquement.

Ce module ne dépend que de NumPy ; il s'utilise et se teste sans interface ni Arduino.
"""

import numpy as np


class MaterialAnalyzer:
    """Analyseur de courbes contrainte (MPa) - déformation (sans unité)."""

    @staticmethod
    def lissage_moyenne_glissante(y, window_size=7):
        """Lisse le signal par moyenne glissante symétrique (fenêtre réduite aux bords)."""
        y = np.array(y, dtype=float)
        if window_size < 3:
            return y
        n = len(y)
        demi = window_size // 2
        return np.array([np.mean(y[max(0, i - demi):min(n, i + demi + 1)]) for i in range(n)])

    @staticmethod
    def _r2_score(y_real, y_pred):
        """Coefficient de détermination R²."""
        ss_res = np.sum((y_real - y_pred) ** 2)
        ss_tot = np.sum((y_real - np.mean(y_real)) ** 2)
        return 1.0 - ss_res / ss_tot if ss_tot else 0.0

    @staticmethod
    def _polyfit_segment(x, y):
        """Régression linéaire sur un segment. Retourne (E, b, R²)."""
        E, b = np.polyfit(x, y, 1)
        return E, b, MaterialAnalyzer._r2_score(y, E * x + b)

    @staticmethod
    def _regressions(x, y, n_min_pts, i_max, n_bornes=160):
        """Régressions de tous les segments [i:j] d'au moins ``n_min_pts`` points, i <= i_max.

        Les sommes cumulées évitent de refaire un ajustement complet par segment.
        Au-delà de ``n_bornes`` points, seules des bornes régulièrement espacées sont
        testées, mais chaque régression utilise tous les points de son segment.
        Ne retourne que les pentes positives : tableaux (i, j, pente, R²).
        """
        n = len(x)
        bornes = np.unique(np.linspace(0, n, min(n, n_bornes) + 1).astype(int))
        i, j = np.meshgrid(bornes, bornes, indexing="ij")
        garde = (j - i >= n_min_pts) & (i <= i_max)
        i, j = i[garde], j[garde]

        x, y = x - np.mean(x), y - np.mean(y)
        sx, sy, sxx, syy, sxy = (
            c[j] - c[i] for c in (np.concatenate(([0.0], np.cumsum(v)))
                                  for v in (x, y, x * x, y * y, x * y)))
        m = j - i
        sxx, syy, sxy = sxx - sx * sx / m, syy - sy * sy / m, sxy - sx * sy / m
        ok = (sxx > 0) & (syy > 0) & (sxy > 0)
        i, j, sxx, syy, sxy = i[ok], j[ok], sxx[ok], syy[ok], sxy[ok]
        return i, j, sxy / sxx, sxy ** 2 / (sxx * syy)

    @staticmethod
    def find_yield_strength(strain, stress, E, b=0.0, offset=0.002, eps0=0.0):
        """Limite conventionnelle Rp0.2 par la méthode de la droite décalée.

        Droite : σ = E × (ε − ε₀ − offset) + b, où ``eps0`` est l'origine des
        déformations utilisée lors de la régression ayant donné ``E`` et ``b``.
        Retourne (contrainte, déformation) ou (None, None) sans intersection.
        """
        strain = np.array(strain, dtype=float)
        stress = np.array(stress, dtype=float)
        idx = np.argsort(strain, kind="stable")
        strain, stress = strain[idx], stress[idx]

        diff = stress - (E * (strain - eps0 - offset) + b)
        sous_droite = np.flatnonzero(diff[: int(np.argmax(stress)) + 1] < 0)
        if len(sous_droite) == 0:
            return None, None

        i = int(sous_droite[0])
        if i == 0:
            return float(stress[0]), float(strain[0])
        t = diff[i - 1] / (diff[i - 1] - diff[i])
        return (float(stress[i - 1] + t * (stress[i] - stress[i - 1])),
                float(strain[i - 1] + t * (strain[i] - strain[i - 1])))

    @staticmethod
    def _partie_en_charge(strain, stress, n_min=10):
        """Retire la décharge : points acquis après la déformation maximale.

        Les mesures doivent être dans l'ordre d'acquisition. La courbe est gardée
        entière si la partie en charge compte moins de ``n_min`` points.
        """
        fin = int(np.argmax(strain)) + 1
        return (strain[:fin], stress[:fin]) if fin >= n_min else (strain, stress)

    @staticmethod
    def _aplatissement(eps, enveloppe, hauteur, n_niveaux=20, ratio=0.20):
        """Indice où la courbe s'aplatit dans les premiers ``hauteur`` MPa, sinon None.

        La montée est découpée en niveaux de contrainte égaux. La courbe s'aplatit au
        premier niveau dont la pente moyenne tombe sous ``ratio`` fois la plus forte
        pente déjà rencontrée.
        """
        niveaux = np.linspace(enveloppe[0], enveloppe[0] + hauteur, n_niveaux + 1)
        niveaux[-1] = min(niveaux[-1], enveloppe[-1])
        indices = np.searchsorted(enveloppe, niveaux, side="left")
        eps_niveaux = np.full(len(niveaux), eps[0], dtype=float)
        for k, i in enumerate(indices):
            if i > 0:
                t = (niveaux[k] - enveloppe[i - 1]) / (enveloppe[i] - enveloppe[i - 1])
                eps_niveaux[k] = eps[i - 1] + t * (eps[i] - eps[i - 1])

        pente_max = 0.0
        for k, d_eps in enumerate(np.diff(eps_niveaux)):
            if d_eps <= 0:
                continue
            if 1.0 / d_eps < ratio * pente_max:
                return int(indices[k])
            pente_max = max(pente_max, 1.0 / d_eps)
        return None

    @staticmethod
    def _fin_avant_plateau(eps, sig, n_min=5, n_echelles=6):
        """Nombre de points situés avant l'aplatissement de la courbe.

        La recherche est faite à plusieurs échelles de contrainte (100 %, 50 %, 25 %...
        de la montée) : un plateau bas reste visible même si la courbe se raidit
        fortement ensuite (densification). Les échelles noyées dans le bruit sont
        ignorées. Sans aplatissement, retourne les points jusqu'au maximum.
        """
        enveloppe = np.maximum.accumulate(sig)
        montee = enveloppe[-1] - sig[0]
        if montee <= 0:
            return min(len(sig), n_min)
        # Bruit estimé par les différences secondes (médiane robuste). Le lissage le fait
        # sous-estimer d'environ trois fois, d'où la marge de 10 au lieu de 3.
        bruit = np.median(np.abs(np.diff(sig, 2))) / (0.6745 * np.sqrt(6))
        fin = int(np.argmax(sig))
        for k in range(n_echelles):
            hauteur = montee / 2 ** k
            if k > 0 and hauteur / 20 < 10 * bruit:
                break
            i = MaterialAnalyzer._aplatissement(eps, enveloppe, hauteur)
            if i is not None and (k == 0 or i + 1 >= 2 * n_min):
                fin = min(fin, i)
        return min(len(sig), max(fin + 1, n_min))

    @staticmethod
    def _fenetre_lissage(eps, sig, window_size=7):
        """Réduit la fenêtre de lissage si la montée compte trop peu de points."""
        apercu = MaterialAnalyzer.lissage_moyenne_glissante(sig, 3)
        n_montee = MaterialAnalyzer._fin_avant_plateau(eps, apercu)
        return min(window_size, 2 * (n_montee // 10) + 1)

    @staticmethod
    def _adapt_v7(eps_aff, sig, r2_passe1=0.999, r2_passe2=0.985,
                  alpha=0.90, n_min_pts=4, n_min_r=0.10, i_max_r=0.30):
        """Recherche de E puis de la zone élastique (voir l'en-tête du module).

        ``n_min_r`` : longueur minimale d'un segment, en fraction des points situés
        avant l'aplatissement ; elle empêche un court segment bruité de fixer E.
        Retourne None si aucune pente n'est positive.
        """
        N = len(eps_aff)
        fin = MaterialAnalyzer._fin_avant_plateau(eps_aff, sig)
        n_min = max(n_min_pts, int(np.ceil(n_min_r * fin)))
        i, j, pentes, r2 = MaterialAnalyzer._regressions(
            eps_aff[:fin], sig[:fin], n_min, int(N * i_max_r))
        if len(pentes) == 0:
            return None

        # Passe 1 : E = pente maximale parmi les segments quasi parfaitement linéaires.
        # Repli : meilleur R² si aucun segment n'atteint le seuil.
        lineaires = np.flatnonzero(r2 >= r2_passe1)
        p1 = lineaires[np.argmax(pentes[lineaires])] if len(lineaires) else int(np.argmax(r2))
        segment = slice(i[p1], j[p1])
        E, b, r2_E = MaterialAnalyzer._polyfit_segment(eps_aff[segment], sig[segment])

        # Passe 2 : segment le plus long compatible avec E (puis meilleur R²).
        valides = np.flatnonzero((r2 >= r2_passe2) & (pentes >= alpha * pentes[p1]))
        if len(valides):
            p2 = valides[np.lexsort((r2[valides], (j - i)[valides]))[-1]]
        else:
            p2 = p1
        debut, fin_zone = int(i[p2]), int(j[p2])
        mask = np.zeros(N, dtype=bool)
        mask[debut:fin_zone] = True

        toe = f"i_start={debut} (toe sauté)" if debut > 0 else "ancré à 0"
        return {
            "E": E, "b": b, "r2": r2_E, "n": fin_zone - debut, "i": debut, "E_pic": E,
            "mask": mask, "method": f"V7 · E={E:.0f} MPa (passe 1) · alpha={alpha} · {toe}",
            "fallback_p2": len(valides) == 0,
        }

    @staticmethod
    def _heur_standard(eps_aff, sig, n_min_pts=4):
        """Heuristique de référence : régression sur les points ε <= 0.2 %."""
        mask = eps_aff <= min(0.002, eps_aff.max())
        if mask.sum() < n_min_pts:
            mask = np.zeros(len(eps_aff), dtype=bool)
            mask[:n_min_pts] = True
        E, b, r2 = MaterialAnalyzer._polyfit_segment(eps_aff[mask], sig[mask])
        return {"E": E, "b": b, "r2": r2, "n": int(mask.sum()),
                "i": 0, "mask": mask, "method": "Heur 0.2%"}

    @staticmethod
    def analyze(strain, stress, window_size=7):
        """Analyse complète d'un essai. Retourne un dictionnaire (E, Sy, Su, r2, ...)."""
        strain = np.array(strain, dtype=float)
        stress = np.array(stress, dtype=float)
        if len(strain) != len(stress):
            raise ValueError("Déformation et contrainte doivent avoir la même longueur.")
        if len(strain) < 10:
            raise ValueError("L'analyse nécessite au moins 10 points.")
        if not (np.isfinite(strain).all() and np.isfinite(stress).all()):
            raise ValueError("Les mesures contiennent des valeurs non numériques.")
        if np.ptp(strain) == 0:
            raise ValueError("La déformation est constante : analyse impossible.")

        strain, stress = MaterialAnalyzer._partie_en_charge(strain, stress)
        idx = np.argsort(strain, kind="stable")
        strain_sorted, stress_sorted = strain[idx], stress[idx]
        # La régression travaille sur la déformation recentrée (ε − ε₀).
        eps0 = strain_sorted[0]
        eps_aff = strain_sorted - eps0
        fenetre = MaterialAnalyzer._fenetre_lissage(eps_aff, stress_sorted, window_size)
        stress_smooth = MaterialAnalyzer.lissage_moyenne_glissante(stress_sorted, fenetre)

        # V7, sauf si l'heuristique est plus longue, plus linéaire et de pente comparable
        # (une pente bien plus faible indique la zone de mise en charge).
        rh = MaterialAnalyzer._heur_standard(eps_aff, stress_smooth)
        r7 = MaterialAnalyzer._adapt_v7(eps_aff, stress_smooth)
        if r7 is None and rh["E"] <= 0:
            raise ValueError("Aucune zone élastique : la contrainte n'augmente pas avec la déformation.")
        if r7 is None or (rh["E"] >= 0.90 * r7["E"] and r7["n"] <= rh["n"] and r7["r2"] < rh["r2"]):
            best = rh
        else:
            best = r7
        E, b, mask = best["E"], best["b"], best["mask"]

        Su = float(np.max(stress_sorted))

        # Sy = Rp0.2 ; à défaut d'intersection, contrainte en fin de zone élastique.
        Sy_offset, eps_yield = MaterialAnalyzer.find_yield_strength(
            strain_sorted, stress_sorted, E, b=b, eps0=eps0)
        Sy_elastic = float(stress_smooth[mask][-1])
        offset_retenu = Sy_offset is not None and Sy_offset > 0
        if offset_retenu:
            Sy = Sy_offset
        else:
            Sy = Sy_elastic if Sy_elastic > 0 else 0.8 * Su

        # Zone initiale (mise en charge), affichée à titre informatif.
        i0 = best["i"]
        E_init = b_init = 0.0
        init_strain = init_stress = np.array([])
        if i0 > 0:
            init_strain = strain_sorted[:i0 + 1]
            init_stress = stress_smooth[:i0 + 1]
            if np.ptp(init_strain) > 0:
                E_init, b_init = np.polyfit(eps_aff[:i0 + 1], init_stress, 1)

        return {
            "E": E, "Sy": Sy, "Su": Su, "r2": best["r2"], "intercept": b,
            "smooth_stress": stress_smooth,
            "stress_sorted": stress_sorted,
            "strain_sorted": strain_sorted,
            "elastic_strain": strain_sorted[mask],
            "elastic_stress": stress_smooth[mask],
            "n_points": int(np.sum(mask)),
            "method": best["method"],
            "E_pic": best.get("E_pic", E),
            "sy_method": "heuristique" if offset_retenu else "elastic",
            "Sy_offset": Sy_offset,
            "eps_yield": eps_yield,
            "Sy_elastic": Sy_elastic,
            "last_elastic_eps": float(strain_sorted[mask][-1]),
            "has_initial_zone": i0 > 0,
            "E_init": E_init,
            "b_init": b_init,
            "init_strain": init_strain,
            "init_stress": init_stress,
        }
