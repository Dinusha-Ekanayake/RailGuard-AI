"""Simplified kinematics used by the separation rules (master doc §7.5).

TTC alone is not a safety criterion; these helpers make each assumption explicit.
"""

import math


def stopping_distance_m(speed_mps: float, reaction_time_s: float, decel_mps2: float) -> float:
    """Reaction distance plus constant-deceleration braking distance: ``v·t + v²/(2b)``."""
    if speed_mps < 0 or math.isnan(speed_mps):
        raise ValueError("speed must be a non-negative number")
    if decel_mps2 <= 0:
        raise ValueError("deceleration must be positive")
    return speed_mps * reaction_time_s + speed_mps**2 / (2.0 * decel_mps2)


def time_to_collision_s(gap_m: float, closing_speed_mps: float) -> float:
    """``gap / closing speed`` when closing; ``inf`` when the gap is not closing."""
    if math.isnan(gap_m) or math.isnan(closing_speed_mps):
        raise ValueError("gap and closing speed must be numbers")
    if closing_speed_mps <= 0:
        return math.inf
    return max(gap_m, 0.0) / closing_speed_mps
