# Algorithms and Methods

This document explains every AI method used in the project, its role, its inputs and outputs,
the conditions under which an optimality claim is valid, and the measured behaviour.
Course references are PDF page numbers from `reference_analysis.md`.

---

## 1. Responsibility map

| Decision | Method | Module | Exact or heuristic? |
|---|---|---|---|
| Route between two intersections | **A\*** with Euclidean free-flow heuristic | `pathfinding.py` | Exact (optimal) for current weights |
| Comparisons | **BFS**, **Uniform Cost Search** | `pathfinding.py` | BFS optimal in hops; UCS optimal in travel time |
| Order of pickups/deliveries for one courier | **Dynamic programming** over (location, picked, delivered) | `route_optimizer.py` | Exact for current weights, ≤ 3 orders |
| Alternative / comparison | **Simulated Annealing** over feasible stop sequences | `route_optimizer.py` | Heuristic |
| Courier selection for a new order | **Utility function** `J` with optimal plans | `courier_assignment.py` | Exact minimum of `J` among feasible couriers |
| Courier actions | **Model-based goal-driven agent** | `intelligent_agent.py` | —— |
| Traffic update and re-planning | Period change → new weights → re-plan | `traffic_manager.py`, `simulation_engine.py` | —— |

Course basis: A* / UCS / BFS / admissibility / consistency (PDF 3, p. 37–50, 89–94, 102–106),
goal-based and utility-based agents (PDF 2, p. 43–50), simulated annealing (PDF 4, p. 25–27),
multi-agent assignment as a utility decision.

---

## 2. Graph search on the city road network

### 2.1 Problem formulation (PDF 3, p. 6–12)

- **State**: a vertex of the city graph (an intersection).
- **Initial state**: the courier's start vertex for a leg (or the selected "From" vertex).
- **Actions**: drive along one outgoing directed edge. One-way streets produce only one directed
  edge; two-way streets produce two.
- **Transition model**: `RESULT(u, edge) = edge.end`.
- **Step cost**: travel time in minutes of the directed edge under the **active traffic period**:
  `c(u, v) = (length_km / 30) × 60 × coefficient(u, v, active_period)`. Every cost is positive
  (minimum coefficient is 1.0 and every length is ≥ 0.85 km), so all costs are ≥ 0.
- **Goal test**: vertex equals the destination.
- **Solution**: a vertex path; cost = sum of step costs; distance = sum of street lengths.

### 2.2 The three algorithms (PDF 3, p. 37–50, 89–94)

All three use a graph-search scheme with an Open (frontier) and Closed (expanded) set, so repeated
states are not expanded twice.

| Algorithm | Frontier order / priority | Optimality | Complete? | Project result |
|---|---|---|---|---|
| **BFS** | FIFO queue; each street = 1 step | Optimal only for the number of streets (all step costs equal) | Yes (finite graph) | Fewest hops, not necessarily fastest |
| **UCS** | Priority queue by `g(n)` (travel minutes so far) | **Optimal** for non-negative edge costs | Yes | Minimum travel time |
| **A\*** | Priority queue by `f(n) = g(n) + h(n)`; tie-break on smaller `h` | **Optimal** with admissible heuristic; graph search needs consistency (holds here) | Yes | Minimum travel time, no more expanded states than UCS |

Complexity notation from the course (PDF 3, p. 42, 47, 67, 89): BFS `O(b^(d+1))` time and space;
UCS `O(b^⌈C*/ε⌉)` in the worst case; A* worst-case exponential, but the heuristic focuses the
search. In this 24-vertex city the absolute numbers are small; the search still demonstrates the
different behaviour.

### 2.3 Heuristic and its proof

```
h(n) = straight_line_distance_km(n, goal) / 30 km/h × 60 × c_min
     = 2 × straight_line_distance_km(n, goal)      minutes      (c_min = 1.0)
h(goal) = 0
```

`straight_line_distance_km` is the Euclidean distance between the two vertex coordinates divided
by `PIXELS_PER_KM = 150`.

**Why it is admissible** (`0 ≤ h(n) ≤ h*(n)`, PDF 3, p. 90):

1. Every street length is rounded **up** to the next 0.05 km from
   `straight_line_km × length_factor` with `length_factor ≥ 1.0`, so for every street
   `length_km ≥ straight_line_km(endpoints)`.
2. The road distance of any path from `n` to the goal is therefore at least the straight-line
   distance `d(n, goal)` (triangle inequality over the path's vertices).
3. Every traffic coefficient is at least `c_min = 1.0` in every period.
4. Hence real travel time `= 2 × Σ length_km × coefficient ≥ 2 × Σ length_km ≥ 2 × d(n, goal) = h(n)`.

**Why it is consistent** (`h(n) ≤ c(n, a, n') + h(n')`, PDF 3, p. 104):

For every directed edge `(n, n')` with step cost `c = 2 × length × coefficient`:

```
|h(n) − h(n')| ≤ 2 × c_min × d(n, n')          (Euclidean triangle inequality)
               ≤ 2 × c_min × length(n, n')       (length ≥ straight-line)
               ≤ 2 × coefficient × length(n, n') (c_min ≤ coefficient)
               = c(n, n')
```

Therefore `h(n) ≤ c + h(n')`. A consistent heuristic makes the closed set safe in graph search
(no node needs to be re-opened), so the A* implementation never expands a closed state twice and
remains optimal.

**Verification**: `tests/test_pathfinding.py::test_heuristic_admissibility_and_consistency`
checks admissibility for all 24 × 23 vertex pairs in all three periods and consistency for all
63 directed edges × 24 goals. It also checks that A* and UCS return equal travel costs for **every
ordered pair** in **every period**, and that A* never expands more states than UCS in the measured
cases. No violations were found.

### 2.4 Measured example (Algorithm Lab default)

Query **W11 (Industrial West) → E10 (Tech Park)**, Morning period, base speed 30 km/h:

| Algorithm | Hops | Travel time (min) | Distance (km) | Explored | Generated | Max frontier | Time (ms)* |
|---|---:|---:|---:|---:|---:|---:|---:|
| BFS | 7 | 29.39 | 9.50 | 24 | 24 | 5 | 0.030 |
| UCS | 7 | **28.68** | **8.85** | 23 | 25 | 6 | 0.043 |
| A* | 7 | **28.68** | **8.85** | **19** | 24 | 8 | 0.039 |

\* Timings are sub-millisecond and vary slightly between runs; expanded/generated counts and costs
are deterministic. BFS returns a different 7-hop path (`… → E8 → E11 → E10`) that is slower
under morning traffic; UCS and A* return the same optimal path
`W11 → W12 → W9 → W8 → E6 → E8 → E9 → E10`. A* explores 4 fewer states (−17 %) than UCS here
because the Euclidean lower bound guides it toward the goal.

BFS/UCS/A* code notes:

- `SearchResult` records `path, cost_minutes, distance_km, expanded, generated, max_frontier,
  elapsed_ms`. `expanded` = nodes removed from the frontier; `generated` = nodes pushed.
- `compare_pathfinding(graph, start, goal)` runs all three on the same weights for the GUI and
  tests. Start = goal returns the trivial path `[start]` with zero cost.
- Unknown vertices raise `ValueError`; an unreachable goal returns `found=False` safely.

---

## 3. Dynamic traffic weights

### 3.1 Formula (project specification)

```
Travel Time (min) = (Street Length (km) / Base Speed (30 km/h)) × 60 × Traffic Coefficient
```

### 3.2 Periods

| Period | Time of day | Typical profile |
|---|---|---|
| Morning | 07:00 ≤ t < 11:00 | Peak: commuter streets and bridges up to ×2.10 |
| Afternoon | 11:00 ≤ t < 18:00 | Moderate: commercial streets up to ×1.65 |
| Night | 18:00 ≤ t < 07:00 | Free flow: coefficients 1.00–1.15 |

`period_for_time(minutes)` maps any clock time (modulo 24 h) to a period. Boundaries are exact:
06:59 is Night, 07:00 is Morning, 10:59 Morning, 11:00 Afternoon, 17:59 Afternoon, 18:00 Night.

### 3.3 Automatic update and crossing periods

- `TrafficManager.set_time` recomputes the period on every clock advance. If it changed, it calls
  `CityGraph.set_active_period(new_period)` (all edge weights now use the new coefficients), then
  notifies listeners. Street lengths never change; only coefficients change.
- **Future legs**: on a period change the engine re-plans every courier with active orders:
  the remaining stop order (optimizer) and all leg paths (A*) are recomputed with the new weights.
- **Edge in progress**: if a courier is between two vertices when the period changes, the engine
  keeps the fraction already driven `f` and sets the remaining travel time to
  `(1 − f) × new_weight(edge)`. The time already spent on the edge is kept in
  `total_travel_time_min`. The courier arrives at the edge's end and continues from there with the
  new plan; it cannot turn around mid-street.
- **Routes crossing a boundary**: the event loop stops exactly at the boundary
  (`time_until_period_change`), performs the re-timing/re-planning, and then continues. Tests
  advance in 0.25-minute steps across 11:00 with moving couriers and verify continuous positions,
  valid planned edges and consistent order counts.

A courier's `TravelTime` between two stops is always the sum of A* leg times under the weights at
planning time; after a period change those legs are recomputed, so displayed routes always match
the current period's colours.

---

## 4. Multi-order pickup-and-delivery optimisation

### 4.1 Problem statement

Given a courier at start vertex `s` with capacity `m = 3` and a set of remaining tasks `T`:

- each task `i` has a pickup vertex `p_i`, a delivery vertex `d_i`, and a flag `picked_i`
  (already picked up → only delivery remains);
- every order's pickup must be visited before its delivery (precedence, PDF 6 concept of
  constraints is related but here it is a routing constraint);
- the number of parcels on the motorcycle may never exceed `m`: the load at any moment is
  `#picked − #delivered` (initially `#already picked`);
- leg cost between consecutive stops is the shortest travel time under the **current traffic**
  (A*); the objective is to minimise the total travel time of the route.

This is **not** an ordinary TSP: stops are paired pickup/delivery nodes, precedence restricts
the visit order, the load changes along the route, and some pickups may already be done.

### 4.2 Exact solver — dynamic programming

**State**: `(loc, picked, delivered)` where

- `loc ∈ {0, start} ∪ {pickup_i, delivery_i for every task i}` (index of the current location;
  index `1 + 2i = pickup_i`, `2 + 2i = delivery_i`; at most 7 locations),
- `picked` is a bitmask of tasks whose pickup is done (initially the tasks already carried),
- `delivered` is a bitmask of finished tasks.

**Transitions** from `(loc, picked, delivered)`, with `load = popcount(picked) − popcount(delivered)`:

- for each task `i` not in `picked`: if `load < m`, go to `pickup_i` with `picked | {i}` and
  cost `time[loc][pickup_i]`;
- for each task `i` in `picked` but not in `delivered`: go to `delivery_i` with
  `delivered | {i}` and cost `time[loc][delivery_i]`.

**Goal**: `delivered = all tasks` (no need to return home).

**Recurrence**:

```
DP(loc, picked, delivered) = 0                                  if delivered == all
                           = min over valid transitions [ time[loc][next] + DP(next state) ]
```

The answer is `DP(0, initial_picked, 0)` and the stop sequence is reconstructed from cached
choices. `RoutePlan` stores `stops`, `total_time_min`, `total_distance_km`, `method="exact-dp"`,
`optimal=True`, `states_evaluated` (number of cached states; 55 for the 3-order benchmark).

**Complexity**: `O(k · 3^k · k)` transitions over at most `(2k + 1) · 3^k` states, because every
task is in one of three states (not picked, picked-not-delivered, delivered): for `k = 3`,
`7 × 27 = 189` possible states maximum, far below one millisecond in practice. For `k = 0` the
empty plan is returned.

**Optimality claim and its conditions**: for the given start vertex, task set, capacity and the
travel-time matrix under the **current** traffic weights, the DP considers every feasible stop
sequence (every valid sequence corresponds to a path through the DP state graph, and vice versa)
and returns a minimum-cost one. Therefore the plan is optimal for those weights. It does **not**
claim optimality against future traffic changes (the engine may re-plan later) and it assumes
instant service and exact A* leg costs.

**Feasibility**: pickups are allowed only when `load < capacity`, deliveries only after the
corresponding pickup; already-picked tasks have no pickup transition (their pickup bit is set in
the initial mask). If no feasible route exists (for example the initial load exceeds capacity or
`capacity < 1`) a `ValueError` is raised. Invalid inputs — duplicate order ids, pickup equal to
delivery, unknown vertices — are rejected before solving.

### 4.3 Heuristic solver — Simulated Annealing (PDF 4, p. 25–27)

- **Representation**: a sequence of actions `("P", i)` / `("D", i)` for the needed stops
  (unpicked pickups + all remaining deliveries).
- **Feasibility**: a sequence is valid iff it starts with the initial picked set, never picks a
  picked task, picks only when `load < capacity`, delivers only picked-but-undelivered tasks, and
  ends with all tasks delivered. `_is_feasible` checks this explicitly.
- **Initial solution**: random feasible sequence generated greedily (choose uniformly among the
  valid next actions).
- **Cost**: sum of leg times along the sequence (same time matrix as the exact solver).
- **Neighbourhood**: swap two positions or remove-and-insert one position; infeasible candidates
  are rejected (up to 30 attempts).
- **Acceptance**: a candidate with cost change `Δ = new − current` is always accepted if
  `Δ ≤ 0`; otherwise it is accepted with probability `exp(−Δ / T)`. This is the minimisation form
  of the course formula `P = e^(ΔE / T)` (PDF 4, p. 26) with `ΔE = −Δ ≤ 0` (the "energy decrease").
- **Schedule**: `T0 = max(1 min, 0.3 × initial cost)`, geometric cooling `T ← 0.985 × T`,
  **500 iterations**, seeded RNG (default seed 0). Deterministic for a fixed seed and instance.
- **Guarantee**: always returns a feasible route (checked again before returning); **no optimality
  guarantee**. `RoutePlan.optimal = False`, `method = "simulated-annealing"`.

**Benchmark** (Algorithm Lab instance: start W5, capacity 3, seed 7; tasks
`B1 W11→W5`, `B2 E1→E9`, `B3 W2→W3`):

| Period | Exact DP (min) | SA (min) | SA gap | Notes |
|---|---:|---:|---:|---|
| Morning | 58.235 | 64.81 | +11.29 % | SA picked a different feasible order (picked B3, B1 before delivering B3) |
| Afternoon | 50.03 | 50.03 | ≈ 0 % | SA reached the optimal stop order |
| Night | 40.475 | 40.475 | ≈ 0 % (floating noise ~1e−14) | Same stop order as exact |

The test suite accepts an SA gap below 25 % on the fixed Morning benchmark and verifies SA
feasibility and determinism.

**Why not a Genetic Algorithm?** GA is also in the course (PDF 4, p. 31–55) and was evaluated:
population encoding, selection, crossover and mutation add tuning parameters and repeated
evaluations. With at most 6 stops the exact DP is already fast and optimal, so a GA brings no
advantage. SA is kept because its code and behaviour are simple to demonstrate and compare, and
it can be selected in the GUI ("Optimizer: Simulated Annealing") for the live system.

### 4.4 Reporting and comparison

`compare_optimizers(graph, start, tasks, capacity, seed, iterations)` runs both solvers on the
same instance. `RoutePlan` exposes `method`, `optimal`, `total_time_min`, `total_distance_km`,
`elapsed_ms`, `states_evaluated`. The Algorithm Lab tab shows the table, the exact stop order and
the SA gap; the live system counts exact/SA plans in `AlgorithmStats`.

---

## 5. Order-to-courier assignment

### 5.1 Objective

For each courier `c` with free capacity (`len(active_orders) < 3`), the assigner forms the
courier's remaining tasks plus the new order and solves the exact pickup-and-delivery plan from
the courier's plan start vertex (the current vertex, or the end of the edge being driven). It then
computes:

| Quantity | Definition |
|---|---|
| `ETA_new` | cumulative plan time from the start until the new order's **delivery** stop; includes current position, all existing pickups/deliveries, capacity effects and current traffic weights |
| `added_work` | `plan.total_time_min − baseline.total_time_min`, where baseline is the exact plan for the courier's existing active orders alone (0 if none) |
| `workload_penalty` | `3.0 × number_of_existing_active_orders` (minutes-equivalent) |
| `total_cost J` | `ETA_new + 0.25 × added_work + workload_penalty` |

The courier with the smallest `J` receives the order; ties break by courier id (C1, C2, C3).
If no courier has free capacity, `AssignmentDecision.courier_id = None` and the order stays
`WAITING`; when a delivery frees a slot, the engine assigns the oldest waiting orders first.

### 5.2 Why it is not "nearest courier"

- A courier at capacity is infeasible even if it stands on the pickup vertex.
- A nearby courier with committed picked parcels and a far delivery has a worse `J` than an idle
  courier farther away, because its `ETA_new` includes serving commitments or its extra work and
  workload penalty are higher.

**Worked example from the tests** (morning, both couriers at W5 Hospital; C1 carries two picked
parcels whose deliveries are E10 and E11; C2 is idle; new order W1 NW Gate → W2 West Park):

| Courier | ETA_new (min) | Added work (min) | Workload penalty | J |
|---|---:|---:|---:|---:|
| C1 (loaded) | 11.66 | 16.30 | 6.0 | 11.66 + 4.075 + 6.0 = **21.74** |
| C2 (idle) | 11.66 | 11.66 | 0.0 | 11.66 + 2.915 + 0.0 = **14.58** |

C2 wins. In another test the nearest courier is at the pickup vertex but has 3 active orders →
infeasible; a courier far away wins.

### 5.3 Properties

- Evaluation is side-effect free: it does not change orders, couriers or the clock
  (`AssignmentDecision` carries all candidate options, ETA, added work, penalty, cost and plan).
- `AssignmentDecision.elapsed_ms` is recorded in `AlgorithmStats` (count and average).
- The assignment uses the **exact** optimizer to evaluate candidates regardless of the live
  optimizer choice; the chosen courier's actual route is then planned by the courier agent with
  the selected optimizer method.
- The plan start vertex for a moving courier is its edge end (it cannot turn around mid-edge).

---

## 6. Courier agent actions

The courier agent selects one action at a time (PDF 2: agent program modelling an agent function):

| Action | Condition | Effect in the engine |
|---|---|---|
| `PICKUP(order)` | next stop is a pickup at the current vertex and load < capacity | `OrderManager.confirm_pickup`, pop stop, log; if capacity would be exceeded the agent raises `RuntimeError` (defensive guard — it should never happen because the plan is capacity-feasible) |
| `DELIVER(order)` | next stop is a delivery at the current vertex and order is picked up | `confirm_delivery`, pop stop, remove from active orders, increment completed, log, try to assign waiting orders |
| `MOVE(edge)` | next stop is elsewhere | engine starts traversing the first edge of the A* path toward the stop; duration = edge weight under current traffic |
| `IDLE` | no remaining stops | courier waits at its current vertex |

Actions are validated against the order state machine: `DELIVER` on an order that is not
picked up is rejected by `OrderManager`, so a route bug cannot produce a delivery before pickup.

---

## 7. Complexity summary

| Component | Time | Space | Notes |
|---|---|---|---|
| BFS / UCS / A* | `O(E log V)` with priority queue (BFS `O(V + E)`) | `O(V + E)` | V = 24, E = 63 |
| Exact DP per courier | `O(k · 3^k · k)`, states `≤ (2k+1)·3^k` | `O((2k+1)·3^k)` | k ≤ 3; ≤ 189 states |
| SA per courier | `O(iterations × k)` (plus feasibility checks) | `O(k)` | default 500 iterations, k ≤ 3 |
| Assignment | 3 × (2 exact optimisations + leg matrix) | leg cache per decision | leg metrics use A*; all sub-millisecond |
| Simulation advance | `O(C log C + events)` per event boundary | `O(C)` | C = 3 couriers; a time jump only visits events |

Measured averages are shown live in the **Statistics** tab (dispatch decisions and average
milliseconds, route plans and average milliseconds, traffic replans, last optimizer).

---

## 8. Relationship to the course materials

| Project element | Course source |
|---|---|
| Agent, PEAS, environment properties, agent types | PDF 2 (p. 8, 21–26, 33–55) |
| Goal-based agent using search | PDF 2 (p. 43–45), PDF 3 (p. 6–7) |
| Utility-based dispatcher | PDF 2 (p. 46–50) |
| Problem formulation, BFS, UCS, A*, heuristic, admissibility, consistency, evaluation criteria | PDF 3 (p. 6–12, 37–50, 72–94, 102–106) |
| Simulated annealing acceptance rule and cooling | PDF 4 (p. 25–27) |
| Precedence/capacity as constraints on variables/order | PDF 6 (constraint concepts, p. 5–7) — applied as routing constraints, not as a CSP solver |
| Course projects (BFS vs A* comparison; intelligent decisions) | PDF 1 (p. 11–13) |
