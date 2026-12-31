"""Tests for the dynamic traffic system."""

from __future__ import annotations

import pytest

from courier_system.city_graph import BASE_SPEED_KMH, Period
from courier_system.traffic_manager import (
    DAY_MINUTES,
    TrafficManager,
    format_clock,
    format_duration,
    format_timestamp,
    period_for_time,
    time_until_period_change,
)


@pytest.mark.parametrize("minute, expected", [
    (0, Period.NIGHT),
    (6 * 60 + 59, Period.NIGHT),
    (7 * 60, Period.MORNING),
    (10 * 60 + 59, Period.MORNING),
    (11 * 60, Period.AFTERNOON),
    (17 * 60 + 59, Period.AFTERNOON),
    (18 * 60, Period.NIGHT),
    (23 * 60 + 59, Period.NIGHT),
    (DAY_MINUTES + 8 * 60, Period.MORNING),   # next day 08:00
    (2 * DAY_MINUTES + 20 * 60, Period.NIGHT),
])
def test_period_boundaries(minute, expected):
    assert period_for_time(minute) is expected


def test_time_until_period_change():
    assert time_until_period_change(7 * 60) == pytest.approx(240.0)
    assert time_until_period_change(10 * 60 + 30) == pytest.approx(30.0)
    assert time_until_period_change(11 * 60) == pytest.approx(420.0)
    assert time_until_period_change(18 * 60) == pytest.approx(780.0)
    assert time_until_period_change(23 * 60) == pytest.approx(480.0)
    assert time_until_period_change(6 * 60) == pytest.approx(60.0)
    assert time_until_period_change(0) == pytest.approx(420.0)
    for minute in range(0, DAY_MINUTES, 13):
        assert time_until_period_change(minute) > 0.0


def test_formatters():
    assert format_clock(7 * 60 + 5) == "07:05"
    assert format_clock(DAY_MINUTES + 18 * 60 + 30) == "18:30"
    assert format_timestamp(DAY_MINUTES + 18 * 60 + 30) == "Day 2 18:30"
    assert format_duration(0) == "0 min"
    assert format_duration(15) == "15 min"
    assert format_duration(2.5) == "2 min 30 s"


def test_travel_time_formula_for_every_street(graph):
    manager = TrafficManager(graph, 8 * 60)
    for period, clock in ((Period.MORNING, 8 * 60), (Period.AFTERNOON, 13 * 60),
                          (Period.NIGHT, 21 * 60)):
        manager.set_time(clock)
        assert manager.period is period
        for street in graph.streets:
            coeff = street.coefficients[period]
            expected = (street.length_km / BASE_SPEED_KMH) * 60.0 * coeff
            assert manager.travel_time(street.start, street.end) == pytest.approx(expected)
            # For two-way streets the reverse direction has the same weight.
            if not street.one_way:
                assert manager.travel_time(street.end, street.start) == pytest.approx(expected)


def test_period_change_updates_edge_weights_and_notifies(graph):
    manager = TrafficManager(graph, 8 * 60)
    events: list[Period] = []
    callback = manager.subscribe(events.append)

    street = graph.street("S17")  # Central Bridge: (2.10, 1.65, 1.15)
    lengths_before = [s.length_km for s in graph.streets]
    u, v = street.start, street.end
    morning_weight = manager.travel_time(u, v)
    assert morning_weight == pytest.approx(
        (street.length_km / BASE_SPEED_KMH) * 60.0 * 2.10)

    # Same period -> no change, no notification.
    assert manager.set_time(9 * 60) is False
    assert events == []

    # Crossing 11:00 -> afternoon weights.
    manager.advance(120)  # 09:00 -> 11:00
    assert manager.period is Period.AFTERNOON
    assert events == [Period.AFTERNOON]
    afternoon_weight = manager.travel_time(u, v)
    assert afternoon_weight < morning_weight
    assert afternoon_weight == pytest.approx(
        (street.length_km / BASE_SPEED_KMH) * 60.0 * 1.65)
    # The graph itself now reports the new active period and weight.
    assert graph.active_period is Period.AFTERNOON
    assert graph.travel_time(u, v) == pytest.approx(afternoon_weight)

    # 11:00 -> 18:00 -> night weights.
    manager.advance(7 * 60)
    assert manager.period is Period.NIGHT
    assert events == [Period.AFTERNOON, Period.NIGHT]
    night_weight = manager.travel_time(u, v)
    assert night_weight == pytest.approx(
        (street.length_km / BASE_SPEED_KMH) * 60.0 * 1.15)

    # Street lengths never change.
    assert [s.length_km for s in graph.streets] == lengths_before

    manager.unsubscribe(callback)
    manager.advance(7 * 60)  # 01:00 -> still night; no new event
    assert events == [Period.AFTERNOON, Period.NIGHT]


def test_advance_across_boundary_and_reject_negative(graph):
    manager = TrafficManager(graph, 10 * 60 + 50)
    assert manager.advance(5) is False
    assert manager.period is Period.MORNING
    assert manager.advance(6) is True
    assert manager.period is Period.AFTERNOON
    assert manager.clock_minutes == pytest.approx(11 * 60 + 1)
    with pytest.raises(ValueError):
        manager.advance(-1)


def test_all_streets_have_different_weights_in_different_periods(graph):
    for street in graph.streets:
        times = {street.travel_time(period) for period in Period}
        assert len(times) == 3, f"{street.street_id} must react to every period"
    # At least one street is much faster at night than during the morning peak.
    bridge = graph.street("S17")
    assert bridge.travel_time(Period.MORNING) > 1.5 * bridge.travel_time(Period.NIGHT)


def test_traffic_manager_reset(graph):
    manager = TrafficManager(graph, 13 * 60)
    assert manager.period is Period.AFTERNOON
    manager.reset()
    assert manager.period is Period.MORNING
    assert manager.clock_minutes == pytest.approx(7 * 60)
    assert graph.active_period is Period.MORNING
