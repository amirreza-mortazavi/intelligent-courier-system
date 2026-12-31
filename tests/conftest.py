"""Shared pytest fixtures."""

from __future__ import annotations

import pytest

from courier_system.city_graph import CityGraph, Period, Street, Vertex, build_city_graph
from courier_system.simulation_engine import SimulationEngine


@pytest.fixture
def graph() -> CityGraph:
    """A fresh city graph in the morning period."""
    return build_city_graph()


@pytest.fixture
def engine() -> SimulationEngine:
    """A fresh simulation engine with the default seed (07:00, morning)."""
    return SimulationEngine(seed=2026)


def make_tiny_graph() -> CityGraph:
    """Small disconnected graph used for failure-path tests: A - B, and isolated C."""
    coeffs = {Period.MORNING: 1.0, Period.AFTERNOON: 1.0, Period.NIGHT: 1.0}
    vertices = [
        Vertex("A", "Alpha", 100, 100),
        Vertex("B", "Beta", 300, 100),
        Vertex("C", "Gamma", 500, 100),
    ]
    streets = [Street("T1", "Test Road", "A", "B", False, 1.0, coeffs)]
    return CityGraph(vertices, streets)
