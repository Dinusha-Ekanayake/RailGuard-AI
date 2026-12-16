import pytest

from railguard.simulation.model import Direction, TrackSection, sections_occupied, span_occupies
from tests.sim_helpers import LINE, report

SECTION = TrackSection("B001", 1000.0, 2000.0, 30.0)


def test_head_exactly_on_boundary_occupies_the_section_it_enters() -> None:
    assert span_occupies((800.0, 1000.0), SECTION)


def test_tail_exactly_on_section_end_does_not_occupy_it() -> None:
    assert not span_occupies((2000.0, 2200.0), SECTION)


def test_span_inside_and_outside() -> None:
    assert span_occupies((1200.0, 1400.0), SECTION)
    assert not span_occupies((500.0, 999.9), SECTION)


def test_train_spanning_two_blocks() -> None:
    sections = LINE.build_sections()
    assert sections_occupied((1900.0, 2100.0), sections) == ["B001", "B002"]


@pytest.mark.parametrize(
    ("direction", "expected"),
    [(Direction.UP, (1300.0, 1500.0)), (Direction.DOWN, (1500.0, 1700.0))],
)
def test_span_depends_on_direction(direction: Direction, expected: tuple[float, float]) -> None:
    assert report("T1", 1500.0, direction=direction).span() == expected


def test_span_is_none_without_position() -> None:
    assert report("T1", None).span() is None


@pytest.mark.parametrize(("start", "end", "speed"), [(10.0, 10.0, 5.0), (0.0, 10.0, 0.0)])
def test_invalid_section_rejected(start: float, end: float, speed: float) -> None:
    with pytest.raises(ValueError):
        TrackSection("B", start, end, speed)
