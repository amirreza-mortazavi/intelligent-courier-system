# System Architecture

This document explains how the application is organised, how data flows between the components,
how the simulation engine coordinates time and movement, and why the main design decisions were made.

---

## 1. Design goals

1. **Correct separation of concerns** — the GUI contains no business logic; graph search, order
   assignment, multi-order optimisation, traffic and simulation live in independent modules.
2. **One source of truth** — the physical city (`CityGraph`), the traffic weights, the drawn map
   and the search results all use the same data structures.
3. **Course fidelity** — the AI parts follow the concepts of the seven reference PDFs
   (agents, problem formulation, BFS/UCS/A*, admissibility/consistency, simulated annealing).
4. **Testable core** — everything except the GUI can be used and tested without PySide6.
5. **A responsive, demonstrable GUI** — the simulation engine never blocks the UI thread; a Qt
   timer advances the engine in small steps.

---

## 2. Layered view

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  GUI (PySide6)                            courier_system/gui/*               │
│  MainWindow · CityMapView · AlgorithmLabWidget · theme                       │
│  - reads engine state, sends user commands, paints map, shows tables/logs    │
└─────────────────────────────────┬────────────────────────────────────────────┘
                                  │ commands / snapshots / events
┌─────────────────────────────────▼────────────────────────────────────────────┐
│  Simulation engine                        courier_system/simulation_engine   │
│  clock · event queue · movement · traffic-change handling · reset/pause      │
│  coordinates: agents, managers, dispatch                                     │
└──────┬──────────────┬───────────────┬───────────────┬────────────────┬───────┘
       │              │               │               │                │
┌──────▼─────┐ ┌──────▼──────┐ ┌──────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
│ CityGraph  │ │TrafficManager│ │OrderManager │ │CourierManager│ │ DispatchAgent│
│ streets,   │ │period,       │ │orders, state│ │3 couriers,   │ │ (utility)    │
│ weights    │ │weights, time │ │transitions  │ │reset         │ │              │
└──────┬─────┘ └─────────────┘ └─────────────┘ └──────────────┘ └──────┬───────┘
       │                                                               │
       │                 ┌──────────────────────────────┐             │
       └────────────────▶│ Pathfinding (BFS, UCS, A*)   │◀────────────┘
                         │ + admissible heuristic       │
                         └──────────────┬───────────────┘
                                        │ leg costs (A*)
                         ┌──────────────▼───────────────┐
                         │ RouteOptimizer (exact DP, SA)│◀── CourierAgent
                         │ precedence + capacity        │    (model-based,
                         └──────────────────────────────┘     goal-driven)
```

The **statistics** module reads the engine state to build dashboard snapshots and benchmark
results. **intelligent_agent** contains the decision logic of each courier and of the dispatcher.

---

## 3. Module responsibilities

| Module | Responsibility | Must not do |
|---|---|---|
| `city_graph.py` | Static city data: 24 vertices, 36 streets, directed edges, geometry, travel-time formula, active-period weight lookup | Change traffic periods on its own; decide routes |
| `traffic_manager.py` | Clock-to-period mapping, period boundaries, automatic weight update, listener notification, time formatting | Move couriers |
| `order.py` / `order_manager.py` | Order model and legal status transitions (waiting → assigned → picked up → delivered), validation, queries, averages | Assign orders to couriers by itself |
| `courier.py` / `courier_manager.py` | Courier state, capacity helpers, animation position, cumulative statistics, three courier instances, reset | Choose routes or actions |
| `pathfinding.py` | Shortest-path search between two intersections: BFS, UCS, A*; measurements (expanded, generated, frontier, time) | Sequence multiple stops; assign orders |
| `route_optimizer.py` | Pickup-and-delivery stop sequencing with precedence and capacity; exact DP and simulated annealing; `RoutePlan` with leg times/distances | Move couriers; handle traffic period changes |
| `courier_assignment.py` | Evaluate a new order for each candidate courier with a utility cost; choose the best feasible courier or none | Mutate orders/couriers |
| `intelligent_agent.py` | `CourierAgent`: perception/model/planning/one-action-at-a-time decisions; `DispatchAgent`: wraps the assigner | Touch the GUI or clock |
| `simulation_engine.py` | Simulation clock, event-driven advance, execution of agent actions, edge traversal, traffic replanning, auto orders, events, start/pause/resume/reset, seeded RNG | Render anything |
| `statistics.py` | Dashboard snapshot, algorithm counters, benchmark helpers (`benchmark_pathfinding`, `benchmark_optimizer`) | —— |
| `gui/*` | Presentation and user interaction only | Compute routes, assign orders or mutate orders/couriers directly |

---

## 4. Agent design (mapping to the course, PDF 2)

### 4.1 PEAS description of the whole system

| Element | Description |
|---|---|
| **Performance measure** | Number of delivered orders, average delivery time, total travel distance, balanced courier load/utilisation, adherence to pickup-before-delivery and capacity 3 |
| **Environment** | City road network (24 vertices, 63 directed edges), dynamic traffic with three periods, incoming orders, three couriers |
| **Actuators** | Courier movement along streets (edge by edge), pickup, delivery, idle; dispatch decision for incoming orders |
| **Sensors** | Order queue and statuses, courier positions/progress, active loads, current clock and traffic period, edge weights |

### 4.2 Environment properties (course list, PDF 2 p. 21–26)

- **Partially observable** from an individual courier's view (a courier only knows its own loads and
  the shared order list relevant to it); the simulator itself is fully observable.
- **Stochastic / nondeterministic** from the viewpoint of order generation (seeded random);
  deterministic once the seed is fixed.
- **Sequential** — today's decisions (assignments, stop order) affect future travel and capacity.
- **Dynamic** — the traffic period can change while couriers drive; the engine re-plans.
- **Discrete** — events happen at clock instants and on graph vertices/edges.
- **Multi-agent, cooperative** — three couriers share the work; the dispatcher coordinates them.

### 4.3 Agent types used

| Agent | Course type | How it works |
|---|---|---|
| `CourierAgent` | **Model-based, goal-based (utility-driven) agent** | Keeps an internal model: its courier, remaining order statuses, current traffic weights, planned stop order and leg paths. Each time it is asked, it returns one action: `MOVE(edge)`, `PICKUP(order)`, `DELIVER(order)` or `IDLE`. Deliberation = multi-order optimiser (goal: visit all pickup/delivery stops while respecting precedence and capacity) + A* (goal: shortest-time route per leg under current traffic). |
| `DispatchAgent` | **Utility-based agent** | Observes the new order, all couriers, their loads/positions and the order map; evaluates each courier with the utility cost `J` and selects the minimum feasible one. |

The agent architecture is deliberately separate from the actuator (engine) and from the
performance bookkeeping (statistics). Agents never modify the GUI or the clock directly.

### 4.4 CourierAgent lifecycle

```
replan(orders)         called after: new assignment, capacity release, traffic period change,
                       optimizer change (next event)
   │
   ├─ active orders = courier.active_orders not delivered
   ├─ RouteTask per order: (order_id, pickup, delivery, picked = status == PICKED_UP)
   ├─ start vertex = current vertex, or the end vertex of the edge being driven
   ├─ optimize_route(graph, start, tasks, capacity, method)
   │      exact DP  → optimal stops for current weights  (or SA → heuristic stops)
   ├─ courier.route = stops
   └─ plan_paths = A* vertex path for each leg (used for execution and map drawing)

choose_action(orders)  called when the courier is standing at a vertex
   ├─ route empty → IDLE
   ├─ next stop at current vertex → PICKUP / DELIVER (capacity guard on pickup)
   └─ otherwise → MOVE along the first edge of the current leg's A* path
```

State kept on the courier for the engine and GUI:

- `route` — remaining `Stop(order_id, kind, vertex)` in planned order;
- `plan_paths` — planned A* vertex path for each remaining stop (for drawing future legs);
- `current_path` — remaining vertices of the leg being driven now;
- `moving_from`, `moving_to`, `edge_progress`, `edge_time_total`, `edge_time_remaining`,
  `edge_time_spent` — current edge traversal and animation state.

---

## 5. Simulation engine

### 5.1 Time model

- `now` is simulation time in minutes from 00:00 of day 1. The default start is **07:00**
  (`start_time = 420`). Time of day used for traffic is `now % 1440`.
- The GUI advances the engine through `tick(real_seconds, speed)` only while `running` is True:
  `delta_minutes = real_seconds × speed`, where `speed` is in simulated minutes per real second
  (default 5, selectable 1–120). `Pause` sets `running=False, paused=True`, so ticks do nothing;
  `Resume` re-enables ticks; `Reset` restores the initial state.
- `advance(minutes)` works independently of running/paused state; it is used by **Advance**
  ("Jump to" clock), which is why time can be jumped while paused.

### 5.2 Event-driven `advance(minutes)`

The engine jumps from one event to the next instead of stepping minute by minute:

```
while remaining time > 0:
    1. If an automatic order is due now → create it (respecting MAX_AUTO_WAITING = 5).
    2. For every courier standing at a vertex with remaining route → settle it
       (service pickups/deliveries instantly, then start the next edge).
    3. Compute the next event step = min(remaining,
                                         next edge arrival,
                                         next traffic period boundary,
                                         next automatic order time).
    4. Advance the clock and all moving couriers by that step:
         edge_time_remaining -= step; edge_time_spent += step; progress updated;
         busy_time accumulates for couriers holding active orders;
         now += step; traffic.set_time((now + ε) % 1440).
         If the traffic period changed → re-weight current edges and re-plan active couriers.
    5. Process arrivals (couriers with edge_time_remaining ≈ 0):
         current_vertex = moving_to; distance += edge_length; travel_time += edge_time_spent;
         clear edge state; settle the courier (pickup/deliver or start the next edge).
```

This guarantees correct ordering of simultaneous events (traffic boundary, arrival, auto order)
and keeps large jumps fast. A guard counter (100 000 iterations) protects against numerical
non-convergence.

### 5.3 Settlement loop and recursion safety

`_settle_courier(courier)` executes instant actions and starts at most one movement. A delivery
can free a capacity slot, which immediately assigns waiting orders (`_try_assign_waiting`), which
can re-plan the same courier while its settlement loop is running. A per-courier guard set
(`_settling`) prevents re-entrant settlement; the outer loop simply continues with the updated
route. A loop limit (64 iterations per settle) protects against inconsistent states.

### 5.4 Dynamic traffic handling

Three cooperating mechanisms:

1. **Period detection** — at every clock step, `traffic.set_time` compares the new period with the
   stored one. On change it calls `graph.set_active_period(new_period)` and notifies listeners.
2. **Current edge re-timing** — for a courier in the middle of an edge, the driven fraction
   `f = edge_progress` is preserved and the remaining time becomes `(1 − f) × new_total_weight`.
   The edge therefore "crosses" the period boundary without teleporting or jumping backwards.
   `edge_time_spent` keeps accumulating real simulated time spent on the edge.
3. **Re-planning** — every courier with active orders gets a new `agent.replan(...)`:
   new leg weights (A*) and a new stop sequence (optimizer) under the new period. A courier in
   motion cannot turn around: its plan starts at `moving_to`, the end of the current edge.
   Each replan and the period change are logged; `algo_stats.traffic_replans` is incremented.

### 5.5 Assignment flow

```
create_order / auto order
   └─ OrderManager.create_order (validation: known vertices, pickup ≠ delivery)
      └─ _try_assign_order(order)
           ├─ DispatchAgent.decide(order, couriers, orders)   → AssignmentDecision
           ├─ if no feasible courier: order stays WAITING (assigned later when a slot frees)
           ├─ OrderManager.assign(order, courier)             → status ASSIGNED
           ├─ courier.active_orders.append(order)
           ├─ agent.replan(orders)                            → new stop order + paths
           └─ if the courier is at a vertex: settle (instant pickup if already there,
              then start driving)
```

When an order is delivered, the engine removes it from the courier's active list, increments the
courier's completed counter and calls `_try_assign_waiting()` (oldest waiting orders first).

### 5.6 Reset and reproducibility

`reset()` performs `_reset_runtime()`:

- traffic clock and active period back to Morning 07:00 (no listener event),
- couriers recreated at their home vertices (`C1` W5 Hospital, `C2` E4 Financial Center,
  `C3` W11 Industrial West), all statistics zero, routes/edge state cleared,
- orders removed and numbering restarted at `O001`,
- agents recreated, algorithm counters zeroed, event queue cleared,
- RNG re-seeded with the engine seed (default **2026**),
- `running = False`, `paused = False`, auto orders disabled.

After reset, the same seed produces the same sequence of random orders. The GUI clears its log
and then shows the single "Simulation reset" event.

### 5.7 Event log

The engine appends `SimEvent(time, kind, message)` records to a bounded queue (max 5000) where
`kind` is one of `info`, `order`, `assign`, `pickup`, `deliver`, `traffic`. The GUI drains the
queue every frame and writes colour-coded lines to the event log. Tests use `drain_events()` to
verify ordering (for example pickup before delivery).

---

## 6. GUI architecture

- **`MainWindow`** owns a `SimulationEngine`, a `QTimer` (33 ms), and all widgets. It calls engine
  methods on user actions, drains events, and refreshes panels at 5 Hz (light updates every frame
  repaint the map). The timer calls `engine.tick(dt, speed)` only when the engine is running;
  `dt` is real elapsed time clamped to 0.25 s to avoid a huge jump after a stall. Heavy work per
  frame is negligible (3 couriers, ≤ 6 stops each), so the UI does not freeze.
- **`CityMapView`** is a custom-painted `QWidget`. It projects the logical 1000 × 700 canvas with
  pan/zoom (`_to_screen`, `_to_logical`), draws scenery, streets, traffic colours, one-way
  chevrons, planned routes, order markers, vertices, couriers and a legend, and performs hit
  testing for hover/click. It emits `streetSelected`, `courierSelected`, `vertexSelected` and
  `hoverInfo`; it never changes simulation state.
- **`AlgorithmLabWidget`** runs the benchmark helpers against the engine's live graph (so the
  current traffic period is used), fills tables and a Matplotlib bar chart of explored states.
- **`theme.py`** holds the light palette and stylesheet; the palette is applied explicitly so the
  UI looks identical under a dark Windows theme.

Selection model: only one of (street, courier, vertex) is highlighted at a time. A selected
courier draws its remaining route thicker; a selected order row highlights its map markers; a
selected street shows its full attributes in the map footer (name, movement type, length, three
coefficients, travel time in the current period).

---

## 7. Key design decisions and alternatives

| Decision | Alternatives considered | Why this choice |
|---|---|---|
| Exact DP for stop sequencing | Simulated annealing / GA / exhaustive permutation | With at most 3 active orders per courier there are at most 6 stops and the exact state space is tiny (≤ 7 locations × 3³ picked/delivered combinations). Exact DP gives a provably optimal stop order for the current weights with sub-millisecond cost. SA is implemented for the course comparison and as an optional heuristic optimizer. A GA (also from the course) adds population/selection/crossover tuning with no benefit at this instance size, so it was evaluated and not implemented. |
| A* as the route engine | UCS only; BFS | A* is optimal with the proven admissible/consistent Euclidean lower bound and expands no more states than UCS in all measured pairs. UCS and BFS remain available for comparison. |
| Re-plan at period change | Precompute a route for the whole trip; ignore future traffic | The specification requires future segments to be re-evaluated. Re-planning uses the new weights and the remaining tasks; edge in progress keeps its driven fraction. |
| Assignment utility instead of nearest courier | Geometric nearest courier | The nearest courier may be full or committed to far deliveries. Building the optimal plan for each candidate gives the new order's ETA including position, existing pickups/deliveries, capacity and traffic; the extra-work and workload terms balance the load. |
| Keep assignment stable | Reassign unpicked orders continuously | Simpler and predictable for a demonstration; capacity handling via the waiting queue is sufficient. Reassignment is listed as a limitation. |
| Event-driven engine loop | Fixed small time step | Exact arrival times, exact period boundaries, fast jumps over hours (used in the demo), no drift. |
| Vector map drawn from the graph | Loading a background image | The image was not present in the workspace; drawing from `CityGraph` guarantees that the visual map and the algorithmic graph share one source of truth. Vertex coordinates are kept in one table that can be aligned to any future image. |
| NetworkX only in tests | NetworkX as runtime graph backend | A small dedicated adjacency structure keeps the search algorithms visible and self-contained for the course; NetworkX provides an independent reference (Dijkstra and connectivity) in tests. |
| Matplotlib only for the benchmark chart | Custom charts / no chart | The chart makes the explored-states comparison readable during the demo; it is isolated in the Algorithm Lab. |

---

## 8. Extending the system

- **Change the city**: edit `_VERTEX_DATA` / `_STREET_DATA` in `city_graph.py` (coordinates,
  endpoints, one-way flags, coefficients, bridge flags). Update the expected counts in
  `tests/test_city_graph.py`.
- **Change traffic profiles**: edit the coefficient triples; the minimum coefficient is derived
  automatically, and the heuristic remains admissible as long as every length ≥ straight-line
  distance/150 and all coefficients ≥ the global minimum.
- **Add an algorithm**: return a `SearchResult` from `pathfinding.py` and add it to
  `compare_pathfinding` and the Algorithm Lab table. For a new stop-sequencing method, return a
  feasible `RoutePlan` with `optimal=False`.
- **Change assignment weights**: `CourierAssigner.WORKLOAD_WEIGHT` and `ADDED_WORK_WEIGHT`.
- **Images for the map**: supply a projected vertex coordinate table; the graph and all drawing
  code follow it automatically.
