# Intelligent Urban Courier Delivery System Using Artificial Intelligence

A university-level Artificial Intelligence project: a Python desktop simulation of three
motorcycle couriers in a city with dynamic traffic. Orders arrive continuously; the system
decides **which courier** gets each order, **in which order** the courier visits pickups and
deliveries, and **which route** it drives under the traffic conditions of the current time of day.

The application is built with **PySide6** and is fully runnable:

```bash
python main.py          # start the desktop simulation
python -m pytest -q     # run the automated test suite
```

---

## 1. What the application does

| Area | What is implemented |
|---|---|
| City | 24 intersections, 36 physical streets (27 two-way, 9 one-way, 3 river bridges) = 63 directed edges, with different lengths, one-way rules and traffic profiles |
| Traffic | Three daily periods (Morning 07:00–11:00, Afternoon 11:00–18:00, Night 18:00–07:00) with independent street coefficients; travel time `(length / 30) × 60 × coefficient` |
| Couriers | Exactly 3 couriers, capacity 3 active orders each, live position, planned route, load, status, distance, travel time, completed deliveries, utilisation |
| Orders | Pickup + delivery at two different intersections; strict pickup-before-delivery state machine; waiting queue when all couriers are full |
| Graph search | BFS (fewest streets), Uniform Cost Search (optimal travel time), A* with an admissible and consistent Euclidean heuristic |
| Multi-order routing | Pickup-and-delivery sequencing with precedence and capacity constraints: exact dynamic programming (optimal for the current weights) and Simulated Annealing (heuristic comparison) |
| Assignment | Utility-based dispatcher: optimal ETA of the new order + share of extra work + workload penalty; capacity is a hard constraint |
| Agents | Model-based, goal-driven courier agents and a utility-based dispatch agent (course topic: intelligent agents) |
| Simulation | Event-driven clock, edge-by-edge courier movement, live re-planning at traffic period boundaries, mid-edge traffic change handling, pause/resume/reset, seeded random orders |
| GUI | Vector city map (traffic colours, one-way arrows, road details on click, highlighted routes, animated couriers, order markers), order form, simulation controls, courier cards, statistics dashboard, event log, Algorithm Lab with Matplotlib chart |
| Tests | 107 automated pytest tests covering graph, traffic, search, optimisation, assignment, order rules, movement, traffic replanning, reset/pause and benchmarks |

---

## 2. Installation

Requirements: **Python 3.11 or newer** (developed and tested with Python 3.14.3 on Windows 11).
The pinned versions in `requirements.txt` were used for the reported test run.

```bash
# 1. Create and activate a virtual environment (recommended)
python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# Windows (Git Bash):    source .venv/Scripts/activate
# Linux / macOS:         source .venv/bin/activate

# 2. Install the dependencies
python -m pip install -r requirements.txt
```

Dependencies (`requirements.txt`):

| Package | Version | Used for |
|---|---|---|
| PySide6 | 6.12.1 | desktop GUI (Qt Widgets) |
| matplotlib | 3.11.2 | explored-states chart in the Algorithm Lab (installs numpy as its own dependency) |
| networkx | 3.7 | independent graph checks and Dijkstra reference in the test suite only |
| pytest | 9.2.0 | test runner |

The application logic itself needs only the Python standard library; PySide6 and matplotlib are
imported only by the GUI modules.

---

## 3. Running the application

```bash
python main.py
```

Step-by-step instructions and a demo script are in [USER_GUIDE.md](USER_GUIDE.md).

Quick start:
1. **Orders** tab → press **Random order** a few times (or choose Pickup/Delivery and press **Create order**).
2. Press **Start**. Use **Pause**, **Resume**, **Speed** (simulated minutes per real second) and **Reset**.
3. Watch the map: roads are coloured by current traffic, dashed lines are planned future legs,
   solid lines are the current leg, and the coloured circles are the three animated couriers.
4. Click a road to see its name, direction, length, traffic coefficients and current travel time.
   Click a courier (or **Highlight route** in the **Couriers** tab) to emphasise its planned route.
5. **Jump to** `12:00` and press **Advance** to cross from Morning into Afternoon; active routes are
   re-planned automatically (see the event log).
6. **Algorithms** tab → compare BFS / UCS / A* and Exact DP / Simulated Annealing.

---

## 4. Project structure

```
.
├── main.py                      entry point (starts the PySide6 application)
├── requirements.txt
├── README.md                    this file
├── ARCHITECTURE.md              layers, modules, agent design, engine, design decisions
├── ALGORITHMS.md                every algorithm, formulas, optimality conditions, measurements
├── DATA_MODEL.md                graph tables, data structures, state-space analysis of n(2m)+n
├── USER_GUIDE.md                how to use the GUI + demonstration script
├── reference_analysis.md        analysis of the 7 course PDFs used as the theoretical basis
├── courier_system/
│   ├── __init__.py
│   ├── city_graph.py            physical city: vertices, streets, directed edges, distances
│   ├── traffic_manager.py       periods, clock helpers, weight updates, listener notification
│   ├── order.py                 Order + OrderStatus
│   ├── order_manager.py         creation, validation, state transitions, queries
│   ├── courier.py               Courier, Stop, movement/animation state, capacity helpers
│   ├── courier_manager.py       the three couriers, reset, totals
│   ├── pathfinding.py           BFS, Uniform Cost Search, A*, heuristic, SearchResult
│   ├── route_optimizer.py       pickup-and-delivery optimisation: exact DP + simulated annealing
│   ├── courier_assignment.py    utility evaluation and courier selection
│   ├── intelligent_agent.py     CourierAgent (actions/planning) + DispatchAgent
│   ├── simulation_engine.py     clock, movement, traffic replanning, events, reset/pause
│   ├── statistics.py            dashboard snapshot, algorithm counters, benchmarks
│   └── gui/
│       ├── theme.py             palette + stylesheet
│       ├── map_view.py          vector city map with traffic, routes, markers, couriers
│       ├── algorithm_lab.py     benchmark tables + Matplotlib chart
│       └── main_window.py       controls, tabs, tables, log, timers
├── tests/                       pytest suite (107 tests)
└── references/                  the 7 course PDFs (unchanged source material)
```

A local virtual environment (`.venv/`) and `__pycache__` folders are development artifacts and are
ignored by `.gitignore`. The analysis of the course slides is kept in
[reference_analysis.md](reference_analysis.md); the project uses the course's concepts
(intelligent agents, problem formulation, BFS/UCS/A*, A* admissibility/consistency, simulated
annealing, epistemic/agent separation) and adds no unrelated algorithms.

> **Note about the city map image.** No city map image file was present in the workspace when the
> project was built. The city was therefore modelled from a single coordinate table
> (`_VERTEX_DATA` in `city_graph.py`), and the desktop map is drawn directly from that same table
> and the graph data (river, bridges, districts). Every vertex, road, one-way arrow, traffic
> colour, route and courier animation uses the graph itself, so the visual map and the graph
> cannot disagree. Roads are straight segments between intersections.

---

## 5. City graph at a glance

| Property | Value |
|---|---|
| Vertices (intersections) | 24 (12 on the West bank, 12 on the East bank) |
| Physical streets | 36 |
| Two-way streets | 27 → 54 directed edges |
| One-way streets | 9 → 9 directed edges |
| Total directed edges | **63** |
| River bridges | 3 (North, Central, South); every other street stays on one bank |
| Street lengths | 0.85 km to 2.25 km |
| Base speed | 30 km/h |
| Map scale | 150 px per km on a 1000 × 700 logical canvas |

The city is strongly connected. Full vertex and street tables are in [DATA_MODEL.md](DATA_MODEL.md).

---

## 6. How the AI parts fit together

| Decision | Method | Module | Guarantee |
|---|---|---|---|
| Shortest route between two intersections | **A*** with `h(n) = 2 × straight-line km` (free-flow lower bound) | `pathfinding.py` | Optimal for current traffic weights; admissible + consistent heuristic proven and tested for all vertex pairs and all periods |
| Reference comparisons | **BFS** (fewest hops), **UCS** (optimal travel time) | `pathfinding.py` | BFS optimal in hops; UCS optimal in travel time |
| Order of pickups/deliveries for one courier | **Exact dynamic programming** over (location, picked, delivered) | `route_optimizer.py` | Optimal for the current traffic weights; at most 3 orders → at most 6 stops |
| Heuristic alternative | **Simulated Annealing** | `route_optimizer.py` | Feasible always; no optimality guarantee; available for comparison and as an optional optimizer |
| Which courier gets a new order | Utility cost `J = ETA + 0.25 × extra work + 3.0 × active orders` | `courier_assignment.py` | Minimises the defined cost among couriers with free capacity; waiting queue if all are full |
| Traffic changes | Period change → new edge weights → remaining routes re-planned; edge in progress keeps its driven fraction | `traffic_manager.py`, `simulation_engine.py`, `intelligent_agent.py` | No teleporting, no negative edge times, old street lengths preserved |
| Agent architecture | Model-based goal-driven courier agent + utility-based dispatcher | `intelligent_agent.py` | Clean split: pathfinding, assignment, route optimisation, traffic, execution |

Exact definitions, proofs and measured results are in [ALGORITHMS.md](ALGORITHMS.md).

---

## 7. Tests

```bash
python -m pytest -q
```

Result of the last run in this workspace: **107 passed**.

Coverage by topic:

- `tests/test_city_graph.py` – exact counts (24 / 36 / 27 / 9 / 63), unique IDs, street fields,
  coefficient variation, lengths ≥ straight-line distance, map bounds, one-way restrictions,
  two-way behaviour, strong connectivity, bridges/river, NetworkX cross-check, invalid IDs.
- `tests/test_traffic.py` – period boundaries, travel-time formula for every street and period,
  automatic weight updates, listener notification, advance across boundaries, negative time,
  street lengths unchanged, every street reacts to every period.
- `tests/test_pathfinding.py` – validity of all paths, one-way respected, BFS minimises hops for
  all pairs, UCS and A* optimal for all pairs × periods, agreement with NetworkX Dijkstra,
  A* expands ≤ UCS, admissibility and consistency of the heuristic on all pairs/edges/periods,
  start = goal, unreachable vertex, comparison record.
- `tests/test_route_optimizer.py` – exact solver equals brute-force optimum on random instances
  (3 periods, 4 seeds), precedence + capacity validation, capacity 1, capacity 2, already picked
  orders, invalid inputs, SA feasibility/determinism/near-optimality, current-period weights.
- `tests/test_assignment.py` – full capacity → infeasible + order waits, nearest courier full,
  loaded courier loses to idle courier at the same position, cost formula, no mutation during
  evaluation, deterministic tie-breaking, ETA lower bound, moving courier starts at edge target,
  waiting order assigned when a slot frees, capacity never exceeded under random order flow.
- `tests/test_orders.py` – creation validation, duplicate IDs, full status machine,
  delivery-before-pickup rejected, wrong courier rejected, queue ordering, averages, reset.
- `tests/test_agent.py` – idle agent, pickup/move/delivery action sequence, SA mode, replanning
  with new traffic weights, stale-stop protection, pickup capacity guard, DispatchAgent matches
  the assigner.
- `tests/test_simulation.py` – initial state, complete order lifecycle with event ordering, auto
  orders, seeded reproducibility, full reset, Start/Pause/Resume/tick gating, jump to clock
  (including wrap to next day), traffic-change re-planning, edges crossing a period boundary,
  courier movement/interpolation, auto-order spacing, invalid orders, long-run invariants,
  SA end-to-end.
- `tests/test_statistics.py` – benchmark helpers and deterministic benchmark instances.

---

## 8. Known limitations

These are deliberate scope limits, reported honestly:

1. **No reference map image** was available; the map is schematic and generated from graph
   coordinates (see the note in section 4).
2. **Small network**: 24 vertices / 36 streets. A* explores fewer states than UCS but the absolute
   difference is modest; the Algorithm Lab shows the measured numbers for the chosen pair.
3. **Exact optimality is scoped**: the DP is optimal for the current traffic weights and only for
   the courier's remaining tasks (≤ 3 active orders). Future traffic changes trigger re-planning,
   so a plan can be replaced by a better one later; no claim is made about optimality across
   future uncertain traffic.
4. **Simulated Annealing is heuristic**: 500 iterations, geometric cooling, deterministic seed.
   It may return a slightly worse route than the exact DP (measured gap 0–11.3 % on the fixed
   benchmark depending on the period) and never guarantees optimality.
5. **Static traffic tables**: each street has three fixed coefficients (morning/afternoon/night).
   Traffic does not depend on courier positions, incidents or road closures, and a period change
   happens at exact clock boundaries; there is no continuous congestion model.
6. **Instant service**: pickup and delivery take zero simulated time; there is no loading time,
   order size, deadline, priority or cancellation. All orders are unit-size.
7. **Route objective** is total travel time of the stops, not average customer waiting time;
   assignment accounts for the new order's ETA and workload, but existing orders are not
   re-ordered by deadlines (there are none).
8. **No reassignment**: once an order is assigned to a courier, it stays there until delivered;
   unpicked orders are not moved to another courier even if that could be better.
9. **Couriers cannot turn around mid-edge**: a courier that is driving along a street completes
   that street; re-planning starts from the end vertex of the current edge. If traffic changes
   while an edge is being driven, the driven fraction is kept and only the remaining fraction is
   re-timed.
10. **A single optimizer selection** applies to all couriers; there is no per-courier choice and
    no learning agent.
11. **Auto order generation** pauses while 5 orders are already waiting; this avoids unbounded
    queue growth during long jumps.
12. **GUI verification**: the window was built, driven programmatically (start/pause/resume/reset,
    order creation, jumping across periods, both benchmark tabs) and inspected from screenshots at
    1440 × 900 on Windows. Other window sizes, DPI settings and manual click-by-click testing were
    not exhaustively checked. There are no keyboard shortcuts.
13. **One day has no end**: the clock wraps at midnight and statistics accumulate across days.
14. **No persistence**: the state exists only in memory and is fully restored by **Reset**; random
    order generation is reproducible through the seed (default 2026).

---

## 9. Documentation index

- [ARCHITECTURE.md](ARCHITECTURE.md) — system architecture, module responsibilities, agent design, simulation engine, design decisions.
- [ALGORITHMS.md](ALGORITHMS.md) — algorithms, formulas, proofs of admissibility/consistency, optimality claims, benchmarks.
- [DATA_MODEL.md](DATA_MODEL.md) — graph tables, data structures, state machine, analysis of `n(2m)+n`.
- [USER_GUIDE.md](USER_GUIDE.md) — GUI walkthrough and university demonstration script.
- [reference_analysis.md](reference_analysis.md) — what the seven course PDFs teach, with page citations.
