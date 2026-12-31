"""Intelligent Urban Courier Delivery System.

A university-level Artificial Intelligence project that simulates three
motorcycle couriers in a city with dynamic traffic.  The package is split
into small modules with one clear responsibility each:

* ``city_graph``         -- physical road network (vertices, streets, directed edges)
* ``traffic_manager``    -- time-of-day traffic periods and travel-time weights
* ``order`` / ``order_manager``       -- orders and their status transitions
* ``courier`` / ``courier_manager``   -- the three couriers and their statistics
* ``pathfinding``        -- BFS, Uniform Cost Search, A*
* ``route_optimizer``    -- pickup-and-delivery route optimisation (exact DP, SA)
* ``courier_assignment`` -- utility-based order-to-courier assignment
* ``intelligent_agent``  -- courier agents and the dispatch agent
* ``simulation_engine``  -- simulation clock, movement and event coordination
* ``statistics``         -- dashboard metrics and algorithm benchmarks
* ``gui``                -- PySide6 desktop interface (kept apart from the logic)
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
