"""Speed and injury relationships used by SpeedGap. Kept tiny and cited so anyone can check them."""
from __future__ import annotations

import numpy as np


def pedestrian_fatality_risk(impact_kmh):
    """Risk that a pedestrian hit by a car front at this speed dies.

    Logistic fit from Rosen & Sander (2009), Accident Analysis & Prevention 41(3), 536-542:
    P = 1 / (1 + exp(6.9 - 0.090 v)). About 1.5% at 30 km/h, 8% at 50, 35% at 70.
    Built on adult cases; children and the elderly fare worse, so this is a floor.
    """
    v = np.asarray(impact_kmh, dtype=float)
    return 1.0 / (1.0 + np.exp(6.9 - 0.090 * v))


def power_model_fatal_ratio(v_new, v_old):
    """Nilsson power model: fatal crashes scale with (v_new / v_old) ** 4."""
    return (np.asarray(v_new, float) / np.asarray(v_old, float)) ** 4


def survivable_speed(conflict: str, cfg_safe: dict) -> float:
    return float(cfg_safe[conflict])
