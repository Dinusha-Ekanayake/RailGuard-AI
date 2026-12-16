import math

import pytest

from railguard.safety_rules.kinematics import stopping_distance_m, time_to_collision_s


def test_stopping_distance_reaction_plus_braking() -> None:
    assert stopping_distance_m(20.0, 5.0, 1.0) == pytest.approx(100.0 + 200.0)


def test_stopping_distance_at_rest_is_zero() -> None:
    assert stopping_distance_m(0.0, 5.0, 0.7) == 0.0


@pytest.mark.parametrize("speed", [-1.0, math.nan])
def test_stopping_distance_rejects_negative_or_missing_speed(speed: float) -> None:
    with pytest.raises(ValueError):
        stopping_distance_m(speed, 5.0, 0.7)


def test_stopping_distance_rejects_non_positive_decel() -> None:
    with pytest.raises(ValueError):
        stopping_distance_m(10.0, 5.0, 0.0)


def test_ttc_when_closing() -> None:
    assert time_to_collision_s(300.0, 15.0) == pytest.approx(20.0)


@pytest.mark.parametrize("closing", [0.0, -5.0])
def test_ttc_is_infinite_with_zero_or_negative_closing_speed(closing: float) -> None:
    assert math.isinf(time_to_collision_s(300.0, closing))


def test_ttc_negative_gap_clamped_to_zero() -> None:
    assert time_to_collision_s(-10.0, 5.0) == 0.0


def test_ttc_rejects_nan() -> None:
    with pytest.raises(ValueError):
        time_to_collision_s(math.nan, 1.0)
