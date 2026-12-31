# User Guide

This guide explains every control of the desktop application and gives a demonstration script
for a university presentation.

Start the application from the project folder:

```bash
python main.py
```

No data is loaded from disk. The simulation always starts at **Day 1, 07:00 (Morning)** with
three idle couriers and no orders.

---

## 1. Window tour

```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ Header: title · Day 1 · 07:00 · period badge (MORNING/AFTERNOON/NIGHT)               │
├────────────────────────────────────────────────────────┬─────────────────────────────┤
│                                                        │ SIMULATION CONTROL          │
│   CITY MAP (vector, from the graph data)               │ Start Pause Resume Reset    │
│   - river, bridges, parks, districts                   │ Speed · Optimizer           │
│   - roads coloured by current traffic                  │ Jump to [HH:MM] Advance     │
│   - one-way chevrons                                   │ Reset view                  │
│   - highlighted planned routes                         │ ─────────────────────────── │
│   - P / D order markers, vertices W1…E12                │ Tabs: Orders | Couriers |   │
│   - animated couriers C1 C2 C3 with load badges         │ Statistics | Algorithms     │
│   - legend (bottom-left)                               │                             │
│ Map footer: hint / selected-item details · checkboxes  │                             │
├────────────────────────────────────────────────────────┴─────────────────────────────┤
│ EVENT LOG (colour-coded, timestamps in simulation time)                              │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ Status bar: hover details                                      state badge (● Ready) │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

The header clock shows the simulation day and time; the coloured pill shows the active traffic
period. The bottom status bar shows details of whatever is under the mouse pointer and the
current run state (Ready / Running / Paused).

---

## 2. The city map

| Colour / symbol | Meaning |
|---|---|
| Green road (coefficient ≤ 1.25) | Low traffic / free flow |
| Amber road (1.25 < coefficient ≤ 1.60) | Medium traffic |
| Red road (coefficient > 1.60) | High traffic / congested |
| Road with dark casing and lighter deck | Bridge over the river (S16, S17, S18) |
| Dark chevron **>** on a road | One-way street; the chevron points in the allowed driving direction. Two-way streets have no chevron. |
| White circle with label | Intersection (`W1`…`W12` west bank, `E1`…`E12` east bank) |
| Teal circle **P** | Pickup marker of an order; purple circle **D** = delivery marker |
| Faded P/D markers | Waiting order (not assigned yet) |
| Coloured circle **C1/C2/C3** | Courier; the small badge above shows `active orders / capacity` |
| White chevron next to a courier | Direction of the current edge while driving |
| Solid thick line in courier colour | Current leg of that courier |
| Dashed line in courier colour | Planned future legs of that courier |
| Small coloured dot | A planned stop |
| Gold halo | The selected courier or the selected order (from the table) |

Vertices, order markers and couriers are drawn on top of the legend card, so a courier at
its home vertex W11 (next to the legend) stays fully visible.

### Mouse operations

| Action | Result |
|---|---|
| Hover a courier, road or vertex | Details appear in the bottom status bar |
| Click a **road** | Selects it. The map footer shows its ID, name, bridge flag, one-way/two-way and direction, length in km, the three period coefficients and the travel time in the current period (formula at 30 km/h base speed). The road gets a blue glow. |
| Click a **courier** (or its card button) | Selects the courier: route is drawn thicker and brighter; the footer shows its status, orders and route. Click again to deselect. |
| Click a **vertex** | The footer shows its full name, district and number of outgoing streets |
| Click empty space | Clears the selection |
| Mouse wheel | Zoom in/out (1× to 4×) around the cursor |
| Drag with the left button | Pan the map |
| Double-click the map, or **Reset view** | Restore zoom and pan |

Map footer checkboxes:

- **Traffic colours** — turn the traffic colouring on/off (roads become neutral grey).
- **Order markers** — show/hide the P/D markers and order labels.

---

## 3. Creating orders (**Orders** tab)

The **NEW ORDER** card contains:

| Control | Description |
|---|---|
| **Pickup** combo | Pickup intersection (all 24, with name) |
| **Delivery** combo | Delivery intersection; it must differ from Pickup, otherwise a warning dialog appears and no order is created |
| **Create order** | Creates the order at the current simulation time and immediately asks the dispatcher to assign it |
| **Random order** | Creates one random order using the seeded generator |
| **Auto-generate** checkbox + **every N sim-min** spin box (5–120, default 15) | Continuously creates random orders while the simulation advances. Auto generation pauses while 5 orders are already waiting. |

Assignment behaviour:

- A courier with 3 active orders cannot receive a new order.
- If all three couriers are full, the order stays **Waiting** and is assigned automatically to the
  oldest waiting order as soon as a delivery frees a slot.
- Assignment is based on the estimated delivery time of the new order (including the courier's
  position, existing commitments and current traffic), plus extra work and a workload penalty —
  not simply the nearest courier.

### Orders table

Columns: **Order** (`O001`, …), **Route** (`Pickup → Delivery`), **Status**, **Courier**,
**Created**, **Done**. Row colours:

| Status | Row tint |
|---|---|
| Waiting | pale orange |
| Assigned (pickup pending) | pale blue |
| Picked up (delivery pending) | pale teal |
| Delivered | pale green |

Select a row to highlight that order's P/D markers on the map with a gold ring. The line above
the table sums Waiting / Active / Delivered orders. Hover a row for full location names and
timestamps. New orders appear at the bottom of the table (rows are in order-number order).

---

## 4. Simulation control card

| Control | Behaviour |
|---|---|
| **Start** | Starts the clock from the ready state. Enabled only when the simulation is stopped/ready. |
| **Pause** | Freezes the simulation: ticks stop, couriers do not move, time does not advance. Enabled while running. |
| **Resume** | Continues a paused simulation from exactly where it stopped. |
| **Reset** | Restores Day 1 07:00 Morning, removes all orders, repositions and resets couriers, clears statistics, log and selections, disables auto generation. The random seed is kept, so random orders repeat in the same sequence. |
| **Speed** | Simulation minutes per real second: 1, 5, 10, 30, 60, 120. Default **5** (an edge of 2–5 simulated minutes takes 0.4–1.0 s). |
| **Optimizer** | **Exact DP (optimal)** (default) or **Simulated Annealing** (heuristic). The choice applies to all future route plans (new assignments, capacity release, traffic replans). |
| **Jump to** + **Advance** | Advances the simulation clock to the next occurrence of the chosen `HH:MM` (up to 24 h ahead). All events inside the interval are processed in order: auto orders, deliveries and traffic period changes. Works while paused as well. If the clock already shows that time, nothing happens. |
| **Reset view** | Same as double-clicking the map (zoom 1×, no pan). |

**Start / Pause / Resume / Reset state rules** (also shown by the status badge):

| State | Start | Pause | Resume |
|---|---|---|---|
| Ready / Reset | enabled | disabled | disabled |
| Running | disabled | enabled | disabled |
| Paused | disabled | disabled | enabled |

---

## 5. Couriers tab

One card per courier (`Courier 1`, `Courier 2`, `Courier 3`) with its colour bar:

- **Badge**: Idle or En route.
- **Location**: current intersection (`W5 · Hospital`) or, while driving, the street name, start
  and end intersections and the driven percentage (`on Bridge Approach (W9 → W8), 94%`).
- **Orders**: active/capacity, number of parcels currently carried, free slots.
- **Completed / Distance / Utilisation**: cumulative deliveries, kilometres driven, and share of
  elapsed simulation time in which the courier held orders.
- **Route**: remaining planned stops in order, e.g.
  `Pickup O012 @ W4 → Delivery O012 @ E11 → Pickup O015 @ E8 → …`.
- **Highlight route** button (toggles to **Hide route**): selects the courier on the map.

---

## 6. Statistics tab

Eight cards:

| Card | Definition |
|---|---|
| Total orders | All orders created since reset |
| Completed | Delivered orders |
| Active | Orders that are assigned or picked up but not delivered |
| Pending | Orders waiting for a free courier slot |
| Avg delivery time | Mean of `delivery_time − creation_time` over delivered orders (— if none) |
| Distance travelled | Sum of courier distances (km) |
| Courier utilisation | Mean share of elapsed simulation time in which the couriers held active orders |
| Simulated time | Simulation minutes elapsed since 07:00 Day 1 |

**Courier performance** table (columns Courier, Status, Active, Load, Done, km, Util): per courier
status, active orders out of capacity, parcels currently on board, completed deliveries,
kilometres and utilisation. Hover a courier name to see its remaining route.

**Algorithm performance** card (live counters):

- dispatch decisions and average milliseconds per decision;
- route plans computed (exact DP count, SA count) and average planning milliseconds;
- number of traffic-triggered replans;
- selected optimizer and the method of the most recent plan.

Statistics accumulate across traffic periods and days until **Reset**.

---

## 7. Algorithms tab

### 7.1 Pathfinding comparison

1. Choose **From** and **To** intersections (default W11 → E10). The current traffic period is
   used.
2. Press **Compare**. BFS, Uniform Cost Search and A* run on the same graph; the table shows hops,
   travel time (min), distance (km), explored states, maximum frontier size and elapsed
   milliseconds.
3. The note below the table shows the A* path and explains which methods are optimal for travel
   time and how many states A* saved compared with UCS.
4. The bar chart shows explored states for the three algorithms (lower is better).

### 7.2 Multi-order optimizer comparison

1. Press **Run optimizer benchmark**. A fixed instance is used: start at W5 Hospital, capacity 3,
   3 random orders (seed 7), solved with current traffic weights.
2. The instance text lists the three orders (`B1`, `B2`, `B3`).
3. The table compares **Exact DP** (optimal: Yes) with **Simulated Annealing** (optimal: No,
   heuristic): total time, total distance, number of stops, solve time and states/iterations.
4. The note shows the exact stop order (pickups/deliveries with vertices) and the SA gap in
   percent. A gap of 0 % means SA found the optimal route; a positive gap shows a worse feasible
   route. Negative floating-noise values (≈ 0 %) are rounding.

---

## 8. Event log and status bar

The event log at the bottom shows colour-coded lines with simulation timestamps:

| Tag | Colour | Examples |
|---|---|---|
| INFO | grey | Simulation started / paused / resumed / reset, optimizer changed, auto orders on/off |
| ORDER | light blue | `Order O004 created: W2 -> E11` |
| ASSIGN | violet | `Order O004 assigned to Courier 2 (estimated delivery in 17.2 min, cost 20.6)` |
| PICKUP | teal | `Courier 1 picked up O003 at W4` |
| DELIVER | green | `Courier 1 delivered O003 at E11 (total delivery time 18.5 min)` |
| TRAFFIC | amber | `Traffic period changed to Afternoon (11:00-18:00)`, `Courier 2: remaining route replanned for the new traffic` |

The log keeps the last 400 lines and auto-scrolls.

The status bar (bottom) shows the hovered item's description on the left and the run state badge
(`● Ready`, `● Running`, `● Paused`) on the right. Short operation messages (for example
"Advanced 643 simulation minutes to Day 1 · 18:30") appear there temporarily.

---

## 9. Suggested demonstration script (≈ 6 minutes)

1. **Show the map and graph**: hover W11 and E10; click Central Bridge (S17) to show its length
   0.95 km, two-way bridge, coefficients 2.10 / 1.65 / 1.15 and current morning travel time
   (≈ 4.0 min). Toggle **Traffic colours** to show the difference.
2. **Manual order**: Pickup W4 University, Delivery E3 Airport Road, **Create order**. Point out
   the badge `1/3` on the chosen courier, its highlighted route, and the P/D markers.
3. **Start** at speed 10 min/s. Watch pickups and deliveries in the log; the delivered order is
   tinted green in the table and the statistics update.
4. **Auto orders**: tick **Auto-generate** every 5 sim-min and let it run ~20 simulated minutes.
   Three couriers carry up to three orders each; when all are full the next order shows as
   **Waiting** (orange) and is assigned automatically when a delivery frees a slot.
5. **Pause / Resume**: press Pause — the clock and couriers freeze; press Resume to continue.
6. **Traffic change**: while running or paused, set **Jump to** `12:00` and press **Advance**.
   The period badge changes to AFTERNOON, road colours change, and the log shows
   `Traffic period changed...` plus `remaining route replanned for the new traffic` for busy
   couriers. `Traffic replans` in the Statistics tab increases.
7. **Couriers tab**: click **Highlight route** on Courier 2 to show its full remaining route with
   solid current leg and dashed future legs. Show the utilisation and distance figures.
8. **Algorithms tab**: Compare W11 → E10 (BFS 24 explored vs UCS 23 vs A* 19; A* and UCS return
   the same minimum time, BFS only minimises hops). Run the optimizer benchmark: exact DP is
   optimal, SA is feasible and usually equal or slightly worse (gap shown in %).
9. **Optional**: switch **Optimizer** to Simulated Annealing, create new orders, and show that the
   statistics count SA plans. Switch back to Exact DP.
10. **Reset**: everything returns to Day 1 07:00 with no orders.

---

## 10. Good to know / troubleshooting

- **All couriers full**: the order stays Waiting. This is expected (capacity 3 × 3 couriers = 9
  active orders maximum). It will be assigned after the next delivery.
- **Pickup and Delivery the same**: a warning appears; choose two different intersections.
- **`Jump to` a time earlier than now**: the clock wraps to the next day (the status bar reports
  the advanced minutes).
- **Night period**: all roads are green because night coefficients are 1.00–1.15.
- **Random orders look familiar after Reset**: the generator is re-seeded with 2026, so the same
  sequence repeats. Restart the application or change the seed in code
  (`SimulationEngine(seed=...)`) for a different stream.
- **Simulation speed 120 min/s** is useful for long demonstrations; the timer advances the engine
  in event steps, so it stays responsive.
- **No map background image**: the map is drawn from the graph coordinates (see README note).
- **Dark Windows theme**: the application forces its own light palette, so colours and table text
  are consistent.
