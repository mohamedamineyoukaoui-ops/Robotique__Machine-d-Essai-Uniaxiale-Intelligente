"""Le modèle livré se charge et attend des valeurs brutes en MPa, dans l'ordre [Su, Sy, E]."""
from pathlib import Path

import joblib
import numpy as np
import pytest

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def modele():
    return joblib.load(RACINE / "rf_material_classifier.pkl")


def test_ordre_des_caracteristiques(modele):
    assert list(modele["selected_features"]) == ["Su", "Sy", "E"]
    assert len(modele["classes"]) == 11


def test_acier_reconnu_sans_normalisation(modele):
    x = np.array([[500.0, 350.0, 206_000.0]])
    assert modele["rf_model"].predict(x)[0] == "acier"
