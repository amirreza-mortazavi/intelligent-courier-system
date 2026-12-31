# Data Model

This document describes the data structures of the project, the complete city tables, and the
analysis of the proposed state-slot formula `n(2m) + n`.

---

## 1. Overview of entities

```
CityGraph 1 ──── * Street 1 ──── 2 Vertex        (static physical city)
CityGraph 1 ──── * DirectedEdge                  (1 or 2 per street, derived)
TrafficManager 1 ── 1 CityGraph                  (active period + clock)
OrderManager 1 ──── * Order                      (order status machine)
CourierManager 1 ──── 3 Courier                  (each capacity 3)
Courier 1 ──── * Stop                            (remaining planned route)
RouteTask / RoutePlan                            (temporary optimisation objects)
AssignmentOption / AssignmentDecision            (temporary dispatch objects)
SimulationEngine 1 ── 1 of each manager/agent    (coordination + clock + events)
```

---

## 2. Physical city graph

### 2.1 Classes (`city_graph.py`)

| Class | Fields | Notes |
|---|---|---|
| `Period` (Enum) | `MORNING`, `AFTERNOON`, `NIGHT` | Values `"morning"`, `"afternoon"`, `"night"` |
| `Vertex` (frozen) | `id`, `name`, `x`, `y`, `district` | `x, y` in logical map pixels (1000 × 700); `district` is "West Bank" or "East Bank" |
| `Street` (frozen) | `street_id`, `name`, `start`, `end`, `one_way`, `length_km`, `coefficients: dict[Period, float]`, `is_bridge` | Physical street; `start/end` is the one-way direction when `one_way=True` |
| `DirectedEdge` (frozen) | `street_id`, `name`, `start`, `end`, `length_km`, `one_way` | One driving direction; stored in the adjacency list |
| `CityGraph` | vertices, streets, adjacency, edge index, `active_period`, `min_traffic_coefficient` | Builds directed edges from streets, exposes weights, validation and metrics |

Constants: `BASE_SPEED_KMH = 30.0`, `PIXELS_PER_KM = 150.0`, `MAP_WIDTH = 1000.0`,
`MAP_HEIGHT = 700.0`.

### 2.2 Street length derivation

For each street in the static table:

```
straight_km  = hypot(x1 − x2, y1 − y2) / 150
length_km    = ceil(straight_km × length_factor × 20) / 20        (rounded UP to 0.05 km)
```

`length_factor ≥ 1.0` models winding streets; rounding up guarantees
`length_km ≥ straight_line_km`, which is the basis of heuristic admissibility. Lengths never
change when traffic changes.

### 2.3 Vertex table (24)

| ID | Name | District | x | y | | ID | Name | District | x | y |
|---|---|---|---|---:|---|---|---|---|---|---:|
| W1 | NW Gate | West Bank | 100 | 70 | | E1 | Bridgehead East | East Bank | 570 | 160 |
| W2 | West Park | West Bank | 255 | 90 | | E2 | Downtown | East Bank | 730 | 95 |
| W3 | Old Town | West Bank | 150 | 190 | | E3 | Airport Road | East Bank | 930 | 90 |
| W4 | University | West Bank | 85 | 320 | | E4 | Financial Center | East Bank | 855 | 215 |
| W5 | Hospital | West Bank | 245 | 285 | | E5 | City Hall | East Bank | 690 | 270 |
| W6 | Museum | West Bank | 140 | 440 | | E6 | Bridge East Central | East Bank | 570 | 335 |
| W7 | Riverside North | West Bank | 430 | 175 | | E7 | East University | East Bank | 920 | 350 |
| W8 | Bridge West | West Bank | 430 | 330 | | E8 | Central Market | East Bank | 680 | 440 |
| W9 | Train Station | West Bank | 330 | 390 | | E9 | Bus Terminal | East Bank | 825 | 430 |
| W10 | Stadium | West Bank | 420 | 540 | | E10 | Tech Park | East Bank | 905 | 565 |
| W11 | Industrial West | West Bank | 265 | 610 | | E11 | Harbor | East Bank | 720 | 620 |
| W12 | SW Market | West Bank | 125 | 565 | | E12 | East Residential | East Bank | 570 | 555 |

The river is scenery between the banks (centred near x ≈ 500, width ≈ 72 px). Only S16, S17 and
S18 cross it; without those bridges the two banks are disconnected. Couriers start at
**C1 → W5 (Hospital)**, **C2 → E4 (Financial Center)**, **C3 → W11 (Industrial West)**.

### 2.4 Street table (36 physical streets: 27 two-way, 9 one-way, 3 bridges)

`From → To` is the direction of a one-way street; for two-way streets both directions exist.
Coefficients are independent per period. Travel time (minutes) in a period is
`(length / 30) × 60 × coefficient`.

| ID | Name | From → To | Type | Length (km) | Morning | Afternoon | Night |
|---|---|---|---|---:|---:|---:|---:|
| S01 | North Ring | W1 → W2 | Two-way | 1.30 | 1.35 | 1.15 | 1.05 |
| S02 | Gate Street | W1 → W3 | Two-way | 0.95 | 1.45 | 1.20 | 1.05 |
| S03 | Park Avenue | W2 → W5 | Two-way | 1.45 | 1.60 | 1.30 | 1.10 |
| S04 | University Road | W3 → W4 | Two-way | 1.15 | 1.70 | 1.35 | 1.10 |
| S05 | Museum Lane | W3 → W6 | Two-way | 1.85 | 1.30 | 1.25 | 1.05 |
| S06 | Hospital Lane | W5 → W4 | **One-way** | 1.10 | 1.25 | 1.40 | 1.05 |
| S07 | Southwest Boulevard | W4 → W6 | Two-way | 1.10 | 1.50 | 1.30 | 1.10 |
| S08 | Riverside Drive North | W5 → W7 | Two-way | 1.60 | 1.85 | 1.35 | 1.10 |
| S09 | Station Road | W5 → W9 | Two-way | 1.10 | 1.75 | 1.40 | 1.10 |
| S10 | Museum Market Road | W6 → W12 | Two-way | 0.90 | 1.40 | 1.55 | 1.10 |
| S11 | Bridge Approach | W9 → W8 | **One-way** | 0.85 | 1.90 | 1.45 | 1.10 |
| S12 | South Bank Road | W8 → W10 | Two-way | 1.50 | 1.55 | 1.25 | 1.05 |
| S13 | Market Station Road | W9 → W12 | Two-way | 2.25 | 1.65 | 1.35 | 1.10 |
| S14 | Stadium Road | W10 → W11 | **One-way** | 1.35 | 1.20 | 1.15 | 1.00 |
| S15 | South Loop | W11 → W12 | Two-way | 1.15 | 1.30 | 1.20 | 1.00 |
| S16 | North Bridge | W7 → E1 | Two-way bridge | 0.95 | 1.95 | 1.50 | 1.15 |
| S17 | Central Bridge | W8 → E6 | Two-way bridge | 0.95 | 2.10 | 1.65 | 1.15 |
| S18 | South Bridge | W10 → E12 | Two-way bridge | 1.05 | 1.60 | 1.35 | 1.10 |
| S19 | Downtown Avenue | E1 → E2 | Two-way | 1.30 | 1.80 | 1.50 | 1.15 |
| S20 | City Hall Road | E1 → E5 | Two-way | 1.25 | 1.55 | 1.40 | 1.10 |
| S21 | Airport Expressway | E3 → E2 | **One-way** | 1.45 | 1.40 | 1.30 | 1.05 |
| S22 | Financial Road | E2 → E4 | Two-way | 1.30 | 1.70 | 1.45 | 1.10 |
| S23 | Airport Link | E3 → E4 | Two-way | 1.20 | 1.25 | 1.20 | 1.05 |
| S24 | Commerce Street | E5 → E4 | **One-way** | 1.25 | 1.65 | 1.50 | 1.10 |
| S25 | University East Road | E4 → E7 | Two-way | 1.15 | 1.50 | 1.35 | 1.05 |
| S26 | Terminal Road | E4 → E9 | Two-way | 1.60 | 1.60 | 1.40 | 1.10 |
| S27 | Bridgehead Street | E6 → E5 | **One-way** | 1.05 | 1.75 | 1.45 | 1.10 |
| S28 | Market Lane | E8 → E5 | **One-way** | 1.20 | 1.45 | 1.60 | 1.10 |
| S29 | Riverside East | E6 → E8 | Two-way | 1.25 | 1.35 | 1.25 | 1.05 |
| S30 | South Riverside | E6 → E12 | Two-way | 1.70 | 1.30 | 1.20 | 1.05 |
| S31 | Campus Road | E7 → E9 | **One-way** | 0.95 | 1.40 | 1.32 | 1.05 |
| S32 | Market Avenue | E8 → E9 | Two-way | 1.15 | 1.65 | 1.55 | 1.10 |
| S33 | Harbor Road | E8 → E11 | Two-way | 1.50 | 1.45 | 1.35 | 1.10 |
| S34 | Residential Street | E12 → E8 | **One-way** | 1.20 | 1.50 | 1.30 | 1.05 |
| S35 | Tech Corridor | E9 → E10 | Two-way | 1.25 | 1.55 | 1.35 | 1.05 |
| S36 | Port Road | E10 → E11 | Two-way | 1.55 | 1.30 | 1.25 | 1.00 |

Counts verified by tests: 36 physical streets, 27 two-way → 54 arcs, 9 one-way → 9 arcs,
total **63 directed edges**. Every street has a unique coefficient triple, and within each street
the three period coefficients differ. The global minimum coefficient is **1.0** (`S14`, `S15`,
`S36` at night), which the A* heuristic uses.

### 2.5 Directed edges and one-way rules

`CityGraph` builds `_adj[start]` for every street; for a two-way street it also adds
`_adj[end]`. For S06 (Hospital Lane) `W5 → W4` exists but `W4 → W5` does not, so a courier
must use another street in the opposite direction. `get_edge(u, v)` returns `None` when driving
is not allowed. `travel_time(u, v, period=None)` raises `ValueError` for a missing edge and
otherwise returns `compute_travel_time(edge.length_km, street.coefficients[active or given period])`.
`path_metrics(path)` sums travel time and length; invalid consecutive vertices raise `ValueError`.

`CityGraph.set_active_period(period)` switches the weights used by all default lookups.
The `TrafficManager` is the only component that calls it during the simulation.

---

## 3. Traffic and time

| Item | Definition |
|---|---|
| Simulation time `now` | Minutes from 00:00 of day 1 (absolute, can exceed 1440) |
| Start | 07:00 (`DEFAULT_START_MINUTE = 420`), Morning |
| Morning | `7×60 ≤ t mod 1440 < 11×60` |
| Afternoon | `11×60 ≤ t mod 1440 < 18×60` |
| Night | `18×60 ≤ t mod 1440 < 7×60` (wraps over midnight) |
| `time_until_period_change(t)` | Always > 0; next boundary at 11:00, 18:00 or 07:00 next day |
| `format_clock` / `format_timestamp` | `HH:MM` / `Day N HH:MM` |
| `TrafficManager` | `clock_minutes`, `period`, `travel_time(u, v)`, `advance(minutes)`, `set_time(clock)`, `subscribe(callback)`, `reset()`; `set_time` returns True and notifies listeners only when the period changed |
| `AlgorithmStats` | Counters: `assignment_decisions`, `assignment_time_ms_total`, `plans`, `exact_plans`, `sa_plans`, `plan_time_ms_total`, `traffic_replans`, `last_plan_method` |

---

## 4. Orders

### 4.1 `Order` (`order.py`)

| Field | Type | Meaning |
|---|---|---|
| `order_id` | `str` | `O001`, `O002`, … (counter restarts on reset) |
| `pickup` | `str` | Vertex id |
| `delivery` | `str` | Vertex id (must differ from `pickup`) |
| `creation_time` | `float` | Simulation minutes at creation |
| `assigned_courier` | `str \| None` | Courier id after assignment |
| `status` | `OrderStatus` | `WAITING`, `ASSIGNED`, `PICKED_UP`, `DELIVERED` |
| `assigned_time`, `pickup_time`, `delivery_time` | `float \| None` | Simulation minutes of each transition |

Derived helpers: `is_active` (assigned/picked up), `is_completed`, `delivery_duration_min`
(`delivery_time − creation_time` for delivered orders), `progress_label`.

### 4.2 State machine (enforced by `OrderManager`)

```
WAITING ──assign(courier)──▶ ASSIGNED ──confirm_pickup(courier)──▶ PICKED_UP ──confirm_delivery(courier)──▶ DELIVERED
```

- `create_order` validates known vertices, `pickup != delivery`, non-negative creation time,
  unique id (auto `O%03d` or explicit).
- `assign` requires status `WAITING`.
- `confirm_pickup` requires status `ASSIGNED` and the **assigned** courier.
- `confirm_delivery` requires status `PICKED_UP` and the assigned courier. A delivery attempt on
  an `ASSIGNED` order raises `InvalidOrderTransition("must be picked up before ...")`.
- Any invalid transition raises `InvalidOrderTransition` (subclass of `OrderError`, which is a
  `ValueError`) and leaves the order unchanged.
- Queries: `waiting_orders()` (oldest creation first, then id), `active_orders(courier_id=None)`,
  `picked_orders()`, `completed_orders()`, counts, `average_delivery_time_min` (mean of
  `delivery_time − creation_time` over delivered orders, `None` if none).

---

## 5. Couriers

### 5.1 `Courier` (`courier.py`)

| Field group | Fields | Meaning |
|---|---|---|
| Identity | `courier_id`, `name`, `color` | `C1` / "Courier 1" / `#e11d48`; `C2` / `#2563eb`; `C3` / `#d97706` |
| Capacity | `capacity = 3` | Maximum number of active orders |
| State | `current_vertex`, `status` (`IDLE`/`MOVING`) | Position when not on an edge |
| Work | `active_orders: list[str]`, `route: list[Stop]`, `plan_paths: list[list[str]]`, `current_path: list[str]` | Assigned-not-delivered order ids, remaining stops, A* leg path per stop, remaining vertices of the current leg |
| Edge traversal | `moving_from`, `moving_to`, `edge_street_id`, `edge_length_km`, `edge_time_total`, `edge_time_remaining`, `edge_time_spent`, `edge_progress` | Animation and traffic-aware timing of the current edge; `edge_progress ∈ [0,1]` by distance |
| Statistics | `total_distance_km`, `total_travel_time_min`, `busy_time_min`, `completed_deliveries` | Cumulative values; `busy_time_min` grows only while the courier holds active orders (used for utilisation) |

Derived: `assigned_count`, `remaining_capacity = capacity − len(active_orders)`, `is_moving`,
`edge_fraction()`, `position_px(graph)` (interpolates the current position in logical pixels).

### 5.2 `Stop` and route objects

| Object | Fields | Notes |
|---|---|---|
| `Stop` (frozen) | `order_id`, `kind` (`"pickup"` / `"delivery"`), `vertex` | One service stop in a courier route |
| `RouteTask` (frozen) | `order_id`, `pickup`, `delivery`, `picked` | Input to the optimizer; `picked=True` means only delivery remains |
| `RoutePlan` | `stops`, `total_time_min`, `total_distance_km`, `method` (`"exact-dp"`/`"simulated-annealing"`), `optimal`, `elapsed_ms`, `states_evaluated` | Output of the optimizer |
| `AssignmentOption` | `courier_id`, `feasible`, `reason`, `eta_minutes`, `added_work_minutes`, `workload_penalty`, `total_cost`, `plan`, `active_orders_before` | One candidate evaluation |
| `AssignmentDecision` | `order_id`, `courier_id` (or `None`), `selected`, `options`, `elapsed_ms` | Dispatch result |

`courier_manager.CourierManager` creates exactly the three couriers, resets them, looks them up
by id, and reports total distance/completed deliveries. Courier objects are recreated on reset;
the engine recreates their agents too.

---

## 6. Simulation engine data

| Field / method | Meaning |
|---|---|
| `graph` | The shared `CityGraph` |
| `traffic` | `TrafficManager` for the graph |
| `courier_manager`, `orders`, `dispatch_agent`, `agents` | Managers, dispatcher, one `CourierAgent` per courier |
| `seed` (default 2026), `_rng` | Seeded RNG for random/auto orders |
| `now`, `start_time` (420), `elapsed_min` | Simulation clock |
| `running`, `paused` | Control state; `tick()` advances only when running |
| `auto_orders_enabled`, `auto_interval` (default 15 min), `next_auto_order_time` | Automatic random order generation |
| `optimizer_method` (`"exact"` / `"sa"`) | Optimizer used by agents for plans |
| `algo_stats` | Algorithm counters |
| `statistics()` | Returns a `StatisticsSnapshot` |
| `drain_events()` | Returns and clears `SimEvent(time, kind, message)` records |
| `start()`, `pause()`, `resume()`, `reset(seed=None)`, `tick(real_seconds, speed)`, `advance(minutes)`, `advance_to_clock(h, m)` | Control and time API |

`StatisticsSnapshot` contains: simulation time, elapsed minutes, total/completed/pending/active
orders, average delivery time, total distance, total travel time, overall utilisation, per-courier
rows (`CourierStats`: status, location, active orders, load, completed, distance, travel time,
busy time, utilisation, route), and a copy of `AlgorithmStats`. Utilisation of a courier is
`min(1, busy_time_min / elapsed_min)` (0 when elapsed is 0); overall utilisation is the mean of
courier busy times divided by `elapsed × 3`.

---

## 7. State-space analysis: what does `n(2m) + n` mean?

### 7.1 The proposed formula

With `n = 3` couriers and capacity `m = 3` active orders each:

```
n(2m) + n = 3 × (2 × 3) + 3 = 18 + 3 = 21
```

### 7.2 Interpretation and correctness

The formula is a **slot budget**, not the number of AI states:

- Each courier can hold at most `m` active orders, and every order requires **two service
  operations**: pickup (phase 1) and delivery (phase 2). `2m = 6` is therefore the number of
  "order-operation slots" per courier (pickup-pending slots + on-board slots).
- Across `n = 3` couriers there are `n × 2m = 18` such order-operation slots.
- The remaining `+ n = 3` term counts one "courier location position" per courier.

So 21 counts **18 order-phase slots plus 3 courier positions**. It is a correct count of those
items, and it is a useful sanity bound for capacity: at any instant there can be at most 6 order
pickup/delivery phase entries per courier. It is **not** the size of the problem state space, and
it must not be used as one.

### 7.3 What the formula leaves out

A complete AI state (everything needed to decide the next action) contains:

1. **Courier positions** — each courier is at one of 24 vertices **or in the middle of one of
   63 directed edges** (including progress along it): `24³ = 13,824` vertex combinations alone.
2. **Order identities and assignment** — which specific order occupies each slot and which
   courier owns it; the formula only counts anonymous slots.
3. **Order phases and history** — each active order is pickup-pending or on-board; delivered
   orders and statistics are also part of the world state.
4. **Waiting queue** — orders that cannot be assigned yet (all couriers full) are outside the
   18 slots.
5. **Traffic period** — 3 possible periods (and the continuous clock for statistics).
6. **Route plans** — these are the *agent's* internal plan (memory), not part of the environment
   state, though they influence actions.

A rough combinatorial illustration of the gap: with the maximum 9 active orders (3 per courier)
9 distinguishable orders can be distributed among 3 couriers in `9! / (3!³) = 1680` ways; each
order has 2 phases (`2⁹ = 512` phase patterns, some infeasible under capacity), courier positions
give `24³ = 13,824`, and there are 3 traffic periods:

```
1680 × 512 × 13,824 × 3 ≈ 3.57 × 10¹⁰   possible combinations (an upper bound)
```

This ignores waiting orders, mid-edge progress and delivery history, so the real number is even
larger. The 21-item formula is many orders of magnitude smaller than the actual state space.

### 7.4 Distinctions required by the specification

| Concept | Meaning in this project | Count / representation |
|---|---|---|
| **Physical city vertices** | Fixed intersections of the road network | 24 vertices (`W1–W12`, `E1–E12`), 36 streets, 63 directed edges; independent of couriers and orders |
| **Courier locations** | Where a courier currently is | A vertex id (`current_vertex`) or an edge with progress (`moving_from → moving_to`, `edge_progress`); 3 couriers, positions may coincide |
| **Pickup and delivery locations** | Endpoints stored in an order | Any two different vertices out of 24: `24 × 23 = 552` ordered pickup/delivery pairs; multiple orders may share a vertex |
| **Complete AI state** | Full descriptor of the world at an instant | Time/period + 3 courier positions and edge progress + all orders with status, owner, timestamps + waiting queue + loads; route plans live in agent memory. This is the state the engine actually stores. |

### 7.5 Where the "21" idea is used correctly

The engine and assignment respect the capacity meaning behind the formula:

- `Courier.capacity = 3`; `remaining_capacity = 3 − len(active_orders)`; a courier with 3 active
  orders is infeasible in assignment.
- Load on board (`#picked − #delivered`) never exceeds 3; the optimizer allows a pickup only
  while `load < capacity`.
- At most `3 × 3 = 9` active orders exist at once; extra orders stay in the waiting queue.

The complete state is never enumerated; instead the system solves small per-courier
pickup-and-delivery problems (≤ 6 stops) with exact DP or SA, and routes with A*.

---

## 8. Persistence and reproducibility

There is no database or file persistence. The whole state lives in memory and is fully restored
by `SimulationEngine.reset()`. Random order generation and simulated annealing use explicit
seeds (`SimulationEngine(seed=2026)`, `optimize_route(..., seed=...)`), and simulation movement
is deterministic given the same actions and seeds, so test scenarios and demonstrations are
reproducible.
