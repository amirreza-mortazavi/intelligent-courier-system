"""Time-of-day traffic management.

The simulation uses simulation minutes counted from 00:00 of day 1.  The
traffic period is derived from the clock:

===========  =============
Period       Time of day
===========  =============
Morning      07:00 - 11:00
Afternoon    11:00 - 18:00
Night        18:00 - 07:00
===========  =============

When the clock crosses a period boundary, the traffic manager updates the
active period of the city graph.  Edge weights are always computed from the
unchanged street length and the coefficient of the active period, so a period
change immediately changes every affected edge weight.  The simulation engine
also subscribes to these changes to replan the remaining courier routes.
"""

from __future__ import annotations

from typing import Callable

from .city_graph import CityGraph, Period

DAY_MINUTES = 24 * 60
MORNING_START = 7 * 60
AFTERNOON_START = 11 * 60
NIGHT_START = 18 * 60
DEFAULT_START_MINUTE = 7 * 60

PERIOD_LABELS: dict[Period, str] = {
    Period.MORNING: "Morning (07:00-11:00)",
    Period.AFTERNOON: "Afternoon (11:00-18:00)",
    Period.NIGHT: "Night (18:00-07:00)",
}

PERIOD_BOUNDARIES = (MORNING_START, AFTERNOON_START, NIGHT_START)


def period_for_time(clock_minutes: float) -> Period:
    """Return the traffic period for a clock time (minutes after midnight)."""
    t = clock_minutes % DAY_MINUTES
    if MORNING_START <= t < AFTERNOON_START:
        return Period.MORNING
    if AFTERNOON_START <= t < NIGHT_START:
        return Period.AFTERNOON
    return Period.NIGHT


def time_until_period_change(clock_minutes: float) -> float:
    """Minutes from ``clock_minutes`` until the next traffic period starts.

    The result is always strictly positive.
    """
    t = clock_minutes % DAY_MINUTES
    for boundary in PERIOD_BOUNDARIES:
        if t < boundary:
            return float(boundary - t)
    # After 18:00 the next boundary is 07:00 of the next day.
    return float(DAY_MINUTES - t + MORNING_START)


def period_change_time(clock_minutes: float) -> float:
    """Absolute clock time of the next period boundary (may exceed 24*60)."""
    return clock_minutes + time_until_period_change(clock_minutes)


def format_clock(sim_minutes: float) -> str:
    """Format simulation time as ``HH:MM`` (wraps at midnight)."""
    total = int(sim_minutes) % DAY_MINUTES
    return f"{total // 60:02d}:{total % 60:02d}"


def format_timestamp(sim_minutes: float) -> str:
    """Format simulation time as ``Day N HH:MM``."""
    day = int(sim_minutes // DAY_MINUTES) + 1
    return f"Day {day} {format_clock(sim_minutes)}"


def format_duration(minutes: float) -> str:
    """Format a duration in minutes as ``Xm Ys`` (or ``Xm`` when exact)."""
    total_seconds = int(round(minutes * 60))
    m, s = divmod(total_seconds, 60)
    if s == 0:
        return f"{m} min"
    return f"{m} min {s:02d} s"


class TrafficManager:
    """Keeps the simulation clock's traffic period in sync with the city graph."""

    def __init__(self, graph: CityGraph, clock_minutes: float = DEFAULT_START_MINUTE) -> None:
        self._graph = graph
        self._clock = float(clock_minutes) % DAY_MINUTES
        self._period = period_for_time(self._clock)
        self._listeners: list[Callable[[Period], None]] = []
        self._graph.set_active_period(self._period)

    # -- state --------------------------------------------------------------
    @property
    def graph(self) -> CityGraph:
        return self._graph

    @property
    def clock_minutes(self) -> float:
        """Current time of day in minutes (0 <= value < 1440)."""
        return self._clock

    @property
    def period(self) -> Period:
        return self._period

    @property
    def period_label(self) -> str:
        return PERIOD_LABELS[self._period]

    # -- listeners ----------------------------------------------------------
    def subscribe(self, callback: Callable[[Period], None]) -> Callable[[Period], None]:
        """Register ``callback(period)`` for every period change.  Returns the callback."""
        if callback not in self._listeners:
            self._listeners.append(callback)
        return callback

    def unsubscribe(self, callback: Callable[[Period], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self, period: Period) -> None:
        for callback in list(self._listeners):
            callback(period)

    # -- time updates -------------------------------------------------------
    def reset(self, clock_minutes: float = DEFAULT_START_MINUTE) -> None:
        """Reset the clock and the active period (without notifying listeners)."""
        self._clock = float(clock_minutes) % DAY_MINUTES
        self._period = period_for_time(self._clock)
        self._graph.set_active_period(self._period)

    def set_time(self, clock_minutes: float) -> bool:
        """Set the time of day and update the graph weights if the period changed.

        Returns True when the period changed.  Listeners are called with the
        new period on a change.
        """
        self._clock = float(clock_minutes) % DAY_MINUTES
        new_period = period_for_time(self._clock)
        if new_period is self._period:
            return False
        self._period = new_period
        self._graph.set_active_period(new_period)
        self._notify(new_period)
        return True

    def advance(self, minutes: float) -> bool:
        """Move the clock forward by ``minutes``.  Returns True on a period change."""
        if minutes < 0:
            raise ValueError("Traffic clock cannot move backwards")
        return self.set_time(self._clock + minutes)

    def time_until_change(self) -> float:
        """Minutes until the next traffic period starts."""
        return time_until_period_change(self._clock)

    # -- weights ------------------------------------------------------------
    def travel_time(self, u: str, v: str) -> float:
        """Current travel time (minutes) of the directed edge u -> v."""
        return self._graph.travel_time(u, v)

    def coefficient_for_street(self, street_id: str) -> float:
        return self._graph.street(street_id).coefficient(self._period)
