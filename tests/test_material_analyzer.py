import numpy as np
import pytest

from material_analyzer import MaterialAnalyzer as MA

E_REF, SY_REF = 200_000.0, 400.0
# E provient de la passe 1 : pas de biais systématique attendu.
TOL_E = 0.03


def courbe(n=400, toe=0.0, origine=0.0):
    """Acier idéalisé : élasticité linéaire puis écrouissage linéaire faible."""
    eps = np.linspace(0, 0.02, n)
    sig = np.minimum(E_REF * eps, SY_REF + 1000.0 * (eps - SY_REF / E_REF))
    if toe:
        # Mise en charge : montée quadratique raccordée à la pente E.
        x = np.linspace(0, toe, 15, endpoint=False)
        y = E_REF * x ** 2 / (2 * toe)
        eps, sig = np.r_[x, eps + toe], np.r_[y, sig + E_REF * toe / 2]
    return eps + origine, sig


def test_proprietes_courbe_connue():
    r = MA.analyze(*courbe())
    assert r["E"] == pytest.approx(E_REF, rel=TOL_E)
    assert r["Sy"] == pytest.approx(SY_REF, rel=0.02)
    assert r["Su"] == pytest.approx(418.0, rel=1e-6)
    assert r["E_pic"] == pytest.approx(E_REF, rel=0.01)
    assert r["r2"] >= 0.999


@pytest.mark.parametrize("origine", [-0.01, 0.002, 0.05])
@pytest.mark.parametrize("toe", [0.0, 0.002])
def test_resultats_independants_de_l_origine(origine, toe):
    """Régression : Sy était faux lorsque la courbe ne commençait pas à ε = 0."""
    ref = MA.analyze(*courbe(toe=toe))
    r = MA.analyze(*courbe(toe=toe, origine=origine))
    for cle in ("E", "Sy", "Sy_offset", "Su"):
        assert r[cle] == pytest.approx(ref[cle], rel=1e-6)
    assert r["eps_yield"] - origine == pytest.approx(ref["eps_yield"], abs=1e-9)


def test_zone_de_mise_en_charge_ignoree():
    r = MA.analyze(*courbe(toe=0.002))
    assert r["has_initial_zone"]
    assert r["E"] == pytest.approx(E_REF, rel=TOL_E)


def test_decharge_ignoree():
    eps, sig = courbe()
    ref = MA.analyze(eps, sig)
    decharge = np.linspace(eps[-1], eps[-1] - 0.002, 40)[1:]
    r = MA.analyze(np.r_[eps, decharge],
                   np.r_[sig, sig[-1] - E_REF * (eps[-1] - decharge)])
    for cle in ("E", "Sy", "Su"):
        assert r[cle] == pytest.approx(ref[cle])
    assert len(r["strain_sorted"]) == len(eps)


def test_densification_non_prise_pour_la_zone_elastique():
    """Mousse : élasticité, plateau, puis densification plus raide que l'élasticité."""
    eps = np.linspace(0, 0.7, 350)
    sig = np.minimum(50 * eps, 2.0 + 0.5 * eps) + 400 * np.clip(eps - 0.55, 0, None) ** 1.2
    r = MA.analyze(eps, sig)
    assert r["E"] == pytest.approx(50, rel=TOL_E)
    assert r["elastic_strain"][-1] < 0.06


def test_pente_negative_jamais_retenue():
    """Montée très courte puis long adoucissement parfaitement linéaire."""
    eps = np.linspace(0, 1, 300)
    sig = np.where(eps < 0.02, 5000 * eps, 100 - 20 * (eps - 0.02))
    r = MA.analyze(eps, sig)
    assert r["E"] > 0
    assert r["elastic_strain"][-1] <= 0.05


def test_contrainte_decroissante_refusee():
    with pytest.raises(ValueError, match="zone élastique"):
        MA.analyze(np.linspace(0, 0.1, 50), np.linspace(100, 10, 50))


def test_robuste_au_bruit():
    eps, sig = courbe()
    r = MA.analyze(eps, sig + np.random.default_rng(0).normal(0, 2, len(sig)))
    assert r["E"] == pytest.approx(E_REF, rel=0.10)
    assert r["Sy"] == pytest.approx(SY_REF, rel=0.05)


def test_regressions_cumulees_identiques_a_polyfit():
    rng = np.random.default_rng(1)
    x = np.sort(rng.uniform(0, 0.02, 40))
    y = 70_000 * x + rng.normal(0, 5, 40)
    debuts, fins, pentes, r2 = MA._regressions(x, y, 4, 12)
    assert len(pentes) > 300
    for i, j, pente, r in zip(debuts, fins, pentes, r2):
        E, _, r_ref = MA._polyfit_segment(x[i:j], y[i:j])
        assert pente == pytest.approx(E, rel=1e-7)
        assert r == pytest.approx(r_ref, abs=1e-9)


def test_passe_2_etend_la_zone_sans_modifier_E():
    """Coude progressif : la zone s'étend au-delà du segment de la passe 1, E reste exact."""
    eps = np.linspace(0, 0.02, 400)
    x = eps / 0.002
    r = MA.analyze(eps, SY_REF * x / (1 + x ** 6) ** (1 / 6))
    assert r["E"] == pytest.approx(E_REF, rel=TOL_E)
    pente_zone = np.polyfit(r["elastic_strain"], r["elastic_stress"], 1)[0]
    assert pente_zone < 0.97 * r["E"]


def test_peu_de_points_elastiques():
    """Le lissage ne doit pas écraser une montée décrite par quelques points."""
    r = MA.analyze(*courbe(n=60))
    assert r["E"] == pytest.approx(E_REF, rel=0.05)


@pytest.mark.parametrize("eps, sig", [
    (np.arange(9), np.arange(9)),
    (np.zeros(20), np.arange(20)),
    (np.arange(20), np.r_[np.arange(19), np.nan]),
    (np.arange(20), np.arange(19)),
])
def test_entrees_invalides(eps, sig):
    with pytest.raises(ValueError):
        MA.analyze(eps, sig)
