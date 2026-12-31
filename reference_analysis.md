# Reference Analysis — AI Course Materials

Analysis of the 7 PDF files in `references/`. No external algorithms or techniques are added. Every concept is tied to its source PDF and slide page.

> **Note on the format of the materials:** all 7 PDFs are slide decks in **Persian (Farsi)** by Dr. Mojtaba Madadyar (`madadyar.ir`). The English titles in the slides show they follow **Russell & Norvig, *Artificial Intelligence: A Modern Approach* (AIMA)**. The Persian slide text was extracted directly from the PDF text layer. Some Persian words extract with displaced letters (for example "هوشمصنوعی") and are read from context. Pseudocode, diagrams, and grid figures are embedded as images; those are listed as **not readable** in Section 8. All page numbers below are PDF page numbers, including cover/blank pages.

---

## 1. Overview of the 7 PDFs

| PDF | Pages | Topic | AIMA basis | Main coverage |
|---|---|---|---|---|
| `references/1.pdf` | 16 (+1 blank) | Introduction, course roadmap | Course intro | What AI is, Turing test, history, applications, course plan, projects, grading |
| `references/2.pdf` | 59 (+1 blank) | Intelligent Agents | AIMA Chapter 2 | Agent, environment, PEAS, rationality, environment types, 5 agent architectures |
| `references/3.pdf` | 135 (+1 blank) | Solving Problems by Searching | AIMA Chapter 3 | Problem formulation, state space, uninformed search, informed search, A*, memory-bounded A*, heuristics |
| `references/4.pdf` | 67 (+1 blank) | Local Search & Optimization | AIMA Chapter 4 | Hill climbing, simulated annealing, local beam search, genetic algorithm, continuous/online search, LRTA* |
| `references/5.pdf` | 34 (+1 blank) | Adversarial Search and Games | AIMA Chapter 5 | Minimax, alpha–beta pruning, H-Minimax + EVAL, expectiminimax, game history |
| `references/6.pdf` | 41 (+1 blank) | Constraint Satisfaction Problems (CSP) | AIMA Chapter 6 | CSP definition, examples, backtracking, MRV/degree/LCV, forward checking, arc consistency, structure, min-conflicts |
| `references/7.pdf` | 57 (+1 blank) | Knowledge Representation and Logic (Wumpus world) | AIMA logic chapters | Knowledge-based agents, entailment, propositional logic, resolution, CNF, Horn clauses, DPLL, WalkSAT |

**The course roadmap in PDF 1 (p. 9–10) has 8 blocks:**
1. Introduction (history, Turing test) — PDF 1
2. Intelligent agents (agent, environment, rationality, agent types) — PDF 2
3. Problem solving by search (state space, BFS, DFS, UCS, IDS) — PDF 3
4. Informed search (heuristics, greedy, A*, IDA*) — PDF 3
5. Local search (hill climbing, simulated annealing, genetic algorithm) — PDF 4
6. Adversarial search (games, minimax, alpha–beta pruning) — PDF 5
7. Constraint satisfaction (backtracking, MRV, forward checking, arc consistency) — PDF 6
8. Logic agents (Wumpus world, propositional and first-order logic) — PDF 7 covers the Wumpus world and **propositional** logic only; first-order logic is named in PDF 1 (p. 10) but is **not** developed in the 7 PDFs.

---

## 2. Structured summary of each PDF

### 2.1 PDF 1 — Introduction (16 pages)

- **p. 1:** Title: "Artificial Intelligence · A Modern Approach".
- **p. 2:** Project-based course using an intelligent agent. Classic programming = you give every step. AI = you define the goal + environment, the agent senses and chooses the best action.
- **p. 3:** No single definition of AI; four views:
  - Thinking humanly — modelling the human mind, cognitive science.
  - Thinking rationally — laws of thought, logic and correct inference.
  - Acting humanly — Turing test (behavior indistinguishable from a human).
  - Acting rationally — the rational agent that acts to get the best result. **This is the approach of the course.**
  - Turing, 1950: "Can machines think?"
- **p. 4:** The Turing test as an imitation game. A human judge talks by text only with room A and room B and must identify the machine. Example dialogue with an arithmetic question. If the judge cannot identify the machine, the machine passes.
- **p. 5:** Capabilities needed to pass: Machine Learning, Automated Reasoning, Knowledge Representation, NLP. The **Total Turing Test** adds robotics and machine vision (the judge sees the machine). Slide asks whether a machine has passed; answer given: yes, in 2025 in controlled experiments large language models were judged "human" more often than real humans; this does not settle whether machines think.
- **p. 6:** Timeline: 1943 first mathematical neuron model (McCulloch & Pitts); 1950 Turing test; 1956 Dartmouth conference names "AI"; 1997 Deep Blue beats world chess champion; 2012 AlexNet starts the deep-learning explosion; 2016 AlphaGo; 2017 Transformer architecture; 2022 ChatGPT; 2025 era of agents and reasoning models.
- **p. 7:** Current topics: reasoning models, AI agents, LLMs (ChatGPT, Claude, Gemini), generative AI, AI in science, safety/ethics.
- **p. 8:** 2024 Nobel Prizes: Chemistry to Hassabis, Jumper, Baker for AlphaFold and computational protein design; Physics to Hopfield and Hinton for foundations of machine learning with artificial neural networks.
- **p. 9:** Applications of AI; list of what the term builds (agents, search, local search/genetics, games/minimax, CSP, logic).
- **p. 10:** Eight-block roadmap (repeated with topics; see Section 1).
- **p. 11:** Course "flavor": one problem, two searches — blind BFS inspected 221 squares; A* with heuristic inspected 59 squares; both found the shortest path; the difference is `f(n) = g(n) + h(n)`.
- **p. 12:** Learning outcomes: convert a real problem to state space, design a heuristic, solve scheduling with CSP, build logic agents, implement and compare search algorithms and A*.
- **p. 13:** Assessment, 20 marks, two parts: final exam (14) on all roadmap stations, paper-based (trace algorithms, design heuristics, logic); projects (6): **Project 1** — solve a problem with BFS and A* (e.g. 8-puzzle or maze) and compare expanded nodes; **Project 2** — build an intelligent opponent (e.g. Tic-Tac-Toe or Connect Four) with minimax and alpha–beta pruning.
- **p. 14:** Golden rule: project code is written **without AI assistants**; each student must explain every line and modify it in an interview.
- **p. 15:** Reference book AIMA by Russell & Norvig; slides at `madadyar.ir`; study advice.
- **p. 16:** End; next session: Intelligent agents.

### 2.2 PDF 2 — Intelligent Agents (59 pages, AIMA Ch. 2)

- **p. 2:** Agent examples: Mars rover, self-driving car, robot vacuum, chess engine, ChatGPT.
- **p. 3:** Chapter map: agent and environment → rationality → environment types → agent structures.
- **p. 5:** Definition: an agent perceives its environment through **sensors** and acts on it through **actuators**. Agents can be hardware or software.
- **p. 6–7:** Examples; automatic taxi system: percepts, environment, goals, actions.
- **p. 8:** **PEAS** = Performance measure, Environment, Actuators, Sensors. Table for taxi, medical diagnosis, robot vacuum, programming assistant.
- **p. 9:** Mars rover: electronic eye and radio receiver as sensors, wheels as actuators.
- **p. 11:** Definitions: **percept sequence** = complete history of percepts; **performance measure** = how well the task is done; **ideal rational agent** = for every possible percept sequence acts to maximise the expected performance measure, using its percept sequence and built-in knowledge.
- **p. 12–13:** "Good agent" depends on the performance measure set by an outside observer; rationality = maximising expected performance.
- **p. 14:** Agent behavior described by the **agent function** `f : P* → A` (from percept sequences to actions). The **agent program** is the real implementation running on the architecture.
- **p. 15–16:** Vacuum world: actions Left, Right, Suck; states and state graph; performance-measure trap (scoring "dirt cleaned" lets the agent dump dirt and clean it again — measure *tidiness at every moment*, not behavior); performance measure should describe what we want in the environment, not how we think the agent should act.
- **p. 18:** Rationality at any moment depends on four things: performance measure, prior knowledge, percept sequence, available actions.
- **p. 19:** Rationality ≠ omniscience (it maximises *expected* performance); learning; autonomy.
- **p. 20:** Autonomy: an agent whose behavior depends only on built-in knowledge lacks autonomy; learning gives autonomy (prior knowledge + learning).
- **p. 21–26:** Six environment properties:
  - **Observability:** fully observable / partially observable (sensors give full vs partial state).
  - **Determinism:** deterministic (next state fully determined by state + action) / nondeterministic.
  - **Episodic / sequential:** in episodic the action in each episode depends only on that episode; sequential: current decision affects future ones.
  - **Static / dynamic:** environment changes while the agent is deciding; **semi-dynamic** if only the performance measure changes with time (chess with a clock).
  - **Discrete / continuous:** discrete if percepts and actions are a finite distinct set.
  - **Single-agent / multi-agent:** multi-agent if other agents affect the performance measure (competitive vs cooperative).
  - Classification table (p. 25) and exercises (p. 26).
- **p. 28–32:** **Agent = architecture + program**; agent function vs agent program; vacuum agent function table and `MyAgent` code; five agent types from simple to advanced.
- **p. 33–34:** **Simple reflex agents:** act only on the current percept, no memory, condition–action rules `if ... then ...`; example taxi braking; drawbacks of table-driven lookup: inflexibility, huge table (chess ≈ 10^120 states).
- **p. 35:** `function REFLEX-VACUUM-AGENT` pseudocode.
- **p. 36–39:** How to store the agent function: table is infinite because percept sequences are infinite; for a vacuum world with `n` locations states = `n × 2^n`; an electronic eye at 50 MB/s for one hour needs a table of `2^(60 × 60 × 50M)` rows.
- **p. 40–42:** **Model-based reflex agents:** keep internal state; need a model of how the world evolves and how actions affect it; use condition–action rules on the state; taxi example.
- **p. 43–45:** **Goal-based agents:** add goal information; search and planning select actions that reach the goal; future-oriented; flexible when goals change.
- **p. 46–50:** **Utility-based agents:** utility function `U : S → ℝ` maps a state to a real number (degree of satisfaction); needed for conflicting goals, uncertainty, trade-offs. Example: `U = −cost`, goal shortest path; path costs 10, 9, 3 give utilities 10, 9, 3 so `A-D-G` is chosen; if utility were defined as path length, the longest path would be chosen.
- **p. 51–54:** **Learning agents:** four components — **performance element**, **learning element**, **critic**, **problem generator**. Taxi learner example (critic = complaints/horn of other drivers; learning element adds rules; problem generator tries braking on a wet road).
- **p. 55:** Summary table of the five agent types.
- **p. 56–58:** Openers: Deep Blue 1997 (alpha–beta, 200 million positions/sec, hand-made evaluation, goal/utility agent); AlphaGo 2016 vs Lee Sedol (4–1; Monte Carlo search + neural networks + learning from human games and self-play; learning agent); AlphaGo move 37 (game 2) and move 78 (game 4); comparison Deep Blue vs AlphaGo.
- **p. 59:** Summary and next session: problem solving by search.

### 2.3 PDF 3 — Solving Problems by Searching (135 pages, AIMA Ch. 3)

**Section 1 — Problem formulation (p. 5–16)**
- **p. 3:** State-space sizes: chess ≈ 10^40, Rubik cube ≈ 4.3×10^19, 15-puzzle ≈ 10^13, 8-puzzle 181,440 reachable states. Need smart search.
- **p. 6–7:** A problem-solving agent is a goal-based agent; four steps: **FORMULATE-GOAL**, **FORMULATE-PROBLEM**, **SEARCH**, **EXECUTE** (FIRST/REST).
- **p. 10:** Components of a problem: initial state, successor function (`S(Arad) = {Zerind, Sibiu, Timisoara}`), state space, actions, transition model, path, path cost `C(x,a,y)`, goal test, step cost.
- **p. 11:** Solution = path from initial state to goal; optimal solution = minimal cost.
- **p. 12:** Vacuum world formulation (8 = 2^2 × 2 states, actions, goal test, path cost).
- **p. 14:** 8-puzzle formulation: states = arrangement of 8 tiles + blank; actions = blank moves up/down/left/right; goal test; unit step cost.
- **p. 15–16:** 8-queens: naive incremental formulation has ≈ 3×10^14 sequences; better formulation (one queen per column, n=0..8) reduces to 2,057 states (p. 16).

**Section 2 — State space and search tree (p. 17–31)**
- **p. 19:** The general tree-search algorithm: all algorithms differ only in the node-selection strategy (fringe).
- **p. 21–25:** Search trees/graphs: Romania, 8-puzzle, 8-queens, Tower of Hanoi, wolf–goat–cabbage exercise (p. 25).
- **p. 26–27:** **Node** data structure: `state`, `parent`, `action`, `path cost g(n)`, `depth`.
- **p. 28:** State space finite but tree infinite (repeated paths); **fringe** = generated but not expanded nodes.
- **p. 30:** Evaluation criteria: completeness, time complexity, space complexity, optimality.

**Section 3 — Uninformed (blind) search (p. 32–70)**
- **p. 31, 33–34:** Uninformed search has no extra information beyond the problem definition; definitions: `b` branching factor, `d` depth of shallowest goal, `m` maximum depth.
- **p. 37–41:** **BFS (Breadth-First Search):** expands level by level, queue (FIFO); algorithm with queue (p. 40); finds the shallowest goal.
- **p. 42–46:** BFS complexity: `1 + b + b² + … + b^d` then `O(b^(d+1))` time and space (all nodes kept in memory); optimal only if every step has equal cost; example b=10, 1000 nodes/s, 100 bytes/node, depth 14 → 3,500 years (p. 46).
- **p. 47–50:** **UCS (Uniform-Cost Search):** expands node with lowest path cost `g(n)`; priority queue ordered by cost; first solution found is the cheapest in general; equals BFS when all step costs equal; complete if step cost ≥ ε > 0; time and space `O(b^⌈C*/ε⌉)`.
- **p. 51–55:** **DFS (Depth-First Search):** expands deepest node; stack (LIFO); low memory; may get stuck in infinite loops; time `O(b^m)`, space `O(bm)`, not optimal; complete in finite spaces with repeated-state checking.
- **p. 56–59:** **DLS (Depth-Limited Search):** depth bound L; complete if `L ≥ d`; time `O(b^L)`, space `O(bL)`; not optimal unless `L = d` with constant step costs.
- **p. 60–64:** **IDS (Iterative Deepening Search):** increases depth limit 0,1,2,… until goal found; combines BFS optimality/completeness with DFS memory (`O(bd)` space, `O(b^d)` time); regeneration overhead small:
  - `N_DLS = b^0 + b^1 + ... + b^d`
  - `N_IDS = (d+1)b^0 + d·b^1 + (d−1)b^2 + ... + 1·b^d`
  - b=10, d=5: `N_DLS = 111,111`, `N_IDS = 123,456` → only **11 %** overhead.
- **p. 65–67:** **Bidirectional search:** forward from start and backward from goal; needs reversible actions; time and space `O(b^(d/2))` if both are BFS; weakness: memory.
- **p. 67:** Comparison table of uninformed strategies (reproduced in Section 5).
- **p. 68–70:** Avoiding repeated states; **Open** list (fringe) and **Closed** list (expanded nodes); **Graph Search** = tree search + closed list, keeps all nodes in memory.

**Section 4 — Informed (heuristic) search (p. 71–111)**
- **p. 72–74:** Informed search uses problem knowledge; evaluation function `f(n)`; **heuristic `h(n)`** = estimated cost of cheapest path from node n to goal; `h(goal) = 0`; example: straight-line distance in Romania; origin of the word from Greek *heuriskein*, Archimedes' "Eureka".
- **p. 76:** Methods: greedy best-first, A*, IDA*, RBFS, MA*/SMA*.
- **p. 77:** Definitions: `g(n)` = actual path cost from initial node; `h(n)` = estimated cost to goal; `h*(n)` = true cheapest cost to goal; `f(n) = g(n) + h(n)`; `f*(n) = g(n) + h*(n)`.
- **p. 78:** Monotonicity (non-decreasing f along a path): `f(n1) ≤ f(n2) ≤ f(n3) ≤ ...`.
- **p. 79–88:** **Greedy best-first search:** `f(n) = h(n)`, priority queue; not complete (loops, e.g. Iasi→Neamt→Iasi), not optimal; time/space `O(b^m)`; complete and optimal only if `h` is exact (rare). Example S-E-F-G = 450 vs optimal S-E-I-H-G = 418 (p. 86).
- **p. 89–94:** **A* search:** `f(n) = g(n) + h(n)` = estimated cost of cheapest solution through n; combines UCS and greedy; example f(S)=300, f(A)=370, f(G)=450 (p. 92); worked graph example (p. 93–94).
- **p. 90:** **Admissibility:** `0 ≤ h(n) ≤ h*(n)`; A* is optimal if h is admissible.
- **p. 102–103:** Optimality proof sketch: for optimal goal G with cost h*, any suboptimal goal G2 has `f(G2) = g(G2) > g(G) = f(G)`, and every node n on the optimal path has `f(n) = g(n)+h(n) ≤ g(n)+h*(n) = f(G) < f(G2)`; so A* never expands G2 before G.
- **p. 104:** **Consistency:** `h(n) ≤ c(n, a, n′) + h(n′)`; every consistent heuristic is admissible; A* with graph search is optimal if h is consistent.
- **p. 105–106:** A* properties: expands all nodes with `f(n) < f*`, may expand some with `f = f*` before goal, never nodes with `f > f*`; complete (if finite nodes with f ≤ f(G)), time exponential, space keeps all nodes, optimal and optimally efficient for admissible h.
- **p. 107–108:** Effect of heuristic accuracy (larger admissible h → fewer expanded nodes).
- **p. 110:** A* step-by-step on Romania (Arad → Bucharest), f-values shown.
- **p. 111:** BFS expanded 221 cells, A* expanded 59 cells in a maze; both find the 25-step shortest path; A* ≈ 4× fewer expansions.

**Section 5 — A* with limited memory (p. 112–122)**
- **p. 113–114:** Problem: A* stores all nodes; use **contours** (f-cost limits) instead of depth limits.
- **p. 115–116:** **IDA\***: iterative deepening on `f-limit` (threshold = next smallest f above previous cutoff); expands only `f < f-limit`; complete and optimal with admissible h; space `O(bd)`; weakness: repeated work.
- **p. 117–120:** **RBFS (Recursive Best-First Search):** recursion like DFS, keeps best alternative f-value; optimal if h admissible; can regenerate many nodes; comparison RBFS vs IDA* (p. 120).
- **p. 121–122:** **SMA\***: expands best leaf until memory full, then forgets worst leaf keeping its value in the parent; complete if shallowest goal depth is within memory limit; optimal under conditions; memory limit can make it time-infeasible.

**Section 6 — Heuristic design (p. 123–133)**
- **p. 124–125:** 8-puzzle: 8-puzzle average solution cost 22, b≈3 → 3^22 ≈ 3.1×10^10 states. Two admissible heuristics:
  - `h1` = number of misplaced tiles (`h1 = 8`);
  - `h2` = sum of Manhattan distances (`h2 = 18`).
  - True optimal cost for the example is 26.
- **p. 126:** **Dominance:** `h2(n) ≥ h1(n)` for all n → h2 dominates h1 and is better (for admissible, cheap heuristics).
- **p. 127:** Comparison, 8-puzzle:

| d | IDS | A*(h1) | A*(h2) |
|---|---|---|---|
| 12 | 3,644,035 | 227 | 73 |
| 24 | 54,000,000,000 | 39,135 | 1,641 |

- **p. 130:** **Effective branching factor b\***: `N + 1 = 1 + b* + (b*)² + … + (b*)^d`; example N=52 at d=5 → `b* ≈ 1.92`; good heuristic gives b* close to 1.
- **p. 132:** **Relaxed problem:** remove constraints from the original problem; the optimal cost of the relaxed problem is an admissible heuristic. 8-puzzle: original rule "tile moves from A to B if adjacent and B empty"; remove both → h1 (misplaced tiles); remove "B empty" → h2 (Manhattan).
- **p. 133:** Conclusion: use larger admissible heuristics with low computation cost.
- **p. 134:** Summary table of all search methods (Section 5).
- **p. 135:** End; next: local search.

### 2.4 PDF 4 — Local Search and Optimization (67 pages, AIMA Ch. 4)

- **p. 2:** Problems where the path does not matter: travelling salesman, chip layout, exam scheduling, 8-queens, parameter tuning, factory scheduling. Keep one state and improve it.
- **p. 5:** Local search idea (climbing in thick fog with an altimeter): start with a complete state (even bad, even random); look at neighbors (states one small change away); move to a better neighbor; forget the previous state. Memory: only current state. Output: the answer, not the path. Other name: **metaheuristic**.
- **p. 6:** Systematic search (Ch. 3) keeps paths; local search is for optimization problems.
- **p. 8:** **State-space landscape:** objective function → global maximum; cost function → global minimum; local maximum; flat local maximum; shoulder; current state.
- **p. 9:** Algorithms covered: Hill Climbing (HC), Simulated Annealing (SA), Local Beam Search (LBS), Genetic Algorithm (GA).
- **p. 11–12:** **Hill climbing:** loop moving in direction of increasing value; greedy local search; stops when no neighbor is better; data structure keeps only current node (state + objective value); stops at local maximum, ridge, plateau.
- **p. 13:** 8-queens HC formulation: complete state (one queen per column); successor = move one queen in same column → `8 × 7 = 56` successors; `h` = number of attacking pairs; goal `h = 0`; state space ≈ 17 million (8^8); HC stops in about 3–4 steps.
- **p. 14:** Example states: `h = 17` and a local minimum with `h = 1`.
- **p. 16–19:** **Why HC fails:**
  1. **Local maximum:** better than all neighbors but not global; every move looks wrong (p. 16–17).
  2. **Plateau:** flat region; all neighbors equal; two kinds: **shoulder** (can still climb) and **flat local maximum** (no uphill) (p. 18).
  3. **Ridge:** sequence of local maxima rising diagonally; single-step neighbors are worse, so HC stops; the true peak 44 is only two diagonal steps away in the 8×8 example grid (p. 19). Remedies named: combined moves (diagonal), simulated annealing, random restart.
- **p. 20:** Statistics for 8-queens: simple HC succeeds 14 %; with sideways moves success 94 % (max 100 sideways moves); average 4 steps on success, 3 on failure; ~7 random restarts needed (1/0.14).
- **p. 21:** HC variants: steepest-ascent (test all neighbors, pick best), stochastic (random among better), first-choice (first better neighbor), random-restart (repeat from random points, keep best).
- **p. 22:** HC properties: incomplete, not optimal, space `O(1)`, usually very fast.
- **p. 23:** Expected number of runs with p = 0.14 is geometric → average 1/p ≈ 7 runs; with 4 steps (success) and 3 steps (failure) total ≈ 22 steps.
- **p. 25:** **Simulated annealing:** like HC but next state is random; if better accept; if worse accept with a probability that decreases exponentially; idea: allow downhill moves to escape local maxima; name from metallurgy (hot metal, slow cooling).
- **p. 26:** Acceptance probability `P = e^(ΔE / T)` with `ΔE < 0` for worsening; `T` = temperature, decreases over time; high T → many bad moves accepted; `T → 0` → HC.
- **p. 27:** Numeric example:

| T | P(ΔE = −1) | P(ΔE = −5) |
|---|---|---|
| 10 | 0.905 | 0.607 |
| 1 | 0.368 | 0.007 |
| 0.1 | 0.00005 | ≈ 0 |

  If T decreases slowly enough, SA finds the global maximum with probability close to 1.
- **p. 28–29:** **Local beam search:** keep k states (example k=3); generate successors of all; keep k best; unlike k independent HC runs, the states share information and focus on promising regions. **Stochastic beam search:** choose k successors randomly with probability increasing in value → protects diversity (leads to GA).
- **p. 31–32:** **Genetic algorithm:** form of stochastic beam search where successor states come from combining two parents; optimization algorithm; parallel; works for continuous/discrete problems.
- **p. 33–36:** GA phases: Encoding, Initial Population, Fitness, Selection, Crossover, Mutation, Replace & Test. Genetic equivalents: chromosome = state string; gene = bit; locus = position; allele = possible value; phenotype = decoded answer; genotype = encoded answer. Eight-step skeleton on p. 36.
- **p. 38:** Encodings: Binary (knapsack), Integer (8-queens: gene i = row of queen in column i), Real-valued (continuous parameters), Permutation (traveling salesman tour order).
- **p. 39:** Crossover: single-point, two-point, uniform; for permutation encoding use **order crossover** to avoid duplicate/missing cities.
- **p. 40:** Mutation: bit flip, exchange (swap two genes), inversion (reverse a substring).
- **p. 41:** Parent selection: tournament, roulette wheel, elitist; selection pressure tuning (too high → premature convergence; too low → slow).
- **p. 42:** Roulette-wheel probability `p_i = f_i / Σ_j f_j`.
- **p. 43:** Typical parameters: population 20–200; crossover probability 0.6–0.9; mutation probability 0.01 or 1/chromosome length; generations until no improvement; elitism lets crossover/mutation probabilities be higher.
- **p. 44–54:** **Full GA worked example:** solve `X + 2Y + 3Z + 4Q + 5W = 40`, each variable in 0..9 (10 characters: 100,000 combinations). Encoding chromosome `XYZQW`. Population 6 random chromosomes. Fitness: `error = |X+2Y+3Z+4Q+5W − 40|`, `fitness = 1/(1+error)`. Step 3: roulette selection with probabilities and cumulative intervals; chromosome 5 selected 3 times. Step 4: one-point crossover with probability 0.8. Step 5: mutation with probability 0.1 per gene. Step 6: evaluate new generation (error improves). Iteration stops at generation 7 with chromosome `03513` (0 + 6 + 15 + 4 + 15 = 40; error 0; fitness 1). Only ~8 generations × 6 = 48 evaluations. p. 55: without mutation, values not in the initial population (e.g. 0 for X, 1 for Q) cannot be created; mutation preserves diversity but too much makes GA random search.
- **p. 56:** History: evolutionary computing from the 1960s (Rechenberg, "Evolution Strategies"); John Holland formulated GA in 1975; NASA ST5 antenna designed by an evolutionary algorithm in 2006.
- **p. 58:** Continuous spaces: successor function returns infinitely many states; solutions: (1) discretisation ±δ in each dimension; (2) gradient ascent/descent `x ← x + α·∇f(x)`; small α slow, large α may overshoot; modern neural networks (including ChatGPT) are trained by gradient descent.
- **p. 59:** **Online vs offline search:** offline computes the whole solution before acting; online interleaves computation and action; online search useful in dynamic/semi-dynamic unknown environments (robot in a new building).
- **p. 60:** Online search problem data: `Actions(s)`, `c(s,a,s′)`, `Goal-Test(s)`; agent recognises previously visited states; actions deterministic; an admissible `h(s)` is available.
- **p. 61:** Dead ends in online search: two state spaces that look identical to the agent but are different; algorithms usually assume the space is safely explorable (every state reachable from every state).
- **p. 62–64:** **LRTA\* (Learning Real-Time A\*):** hill climbing with memory `H(s)` = current best estimate of cost to goal; initially `H(s) = h(s)`; update:
  `H(s) ← min_a [ c(s, a, s′) + H(s′) ]`; step-by-step 1-D example; unvisited states are assumed to have the lowest possible cost h(s), which encourages exploration.
- **p. 65:** LRTA* worst case `O(n²)` steps in an environment with n states; not complete in infinite spaces (may wander forever); guarantees finding goal in finite safely explorable environments.
- **p. 66:** Summary table of local search methods.
- **p. 67:** End; next: adversarial search and games.

### 2.5 PDF 5 — Adversarial Search and Games (34 pages, AIMA Ch. 5)

- **p. 2:** Milestones: Deep Blue 1997 beats Kasparov (alpha–beta with 200 million positions/s); Chinook 2007 solved checkers (perfect play = draw); AlphaGo 2016 beats Lee Sedol (Monte Carlo tree search + neural network); AlphaZero 2017 learns chess, shogi and Go by self-play in a few hours.
- **p. 5–6:** Games are competitive multi-agent environments where agents' goals conflict; studied because they are simple to represent, precise rules, and require intelligence; full chess game tree ≈ 10^154 nodes (branching ≈ 35, ≈ 100 moves) → decision under limited time.
- **p. 7:** Formal game definition for two players MAX and MIN: initial state; player to move; actions/successor function (list of (action, state) pairs); terminal test; utility function (e.g. win +1, loss −1, draw 0). Initial state + actions = game tree.
- **p. 8:** Tic-Tac-Toe: MAX (us) maximises, MIN (opponent) minimises our utility; fewer than 9! = 362,880 terminal nodes.
- **p. 10:** **MINIMAX(s)** = UTILITY(s) if terminal; max over children if MAX's turn; min over children if MIN's turn.
- **p. 11:** Step-by-step example: MAX node value 3, MIN nodes 3, 2, 2; leaf values 3,12,8 | 2,4,6 | 14,5,2.
- **p. 12–13:** Textbook minimax algorithm and tree example — slide content is an image (not readable; see Section 8).
- **p. 14:** Minimax properties: complete if the tree is finite; time `O(b^m)`; space `O(bm)` (or `O(m)` if successors generated one by one); optimal against an optimal opponent; impractical for chess (10^154).
- **p. 15:** Multi-player games: each node has a utility **vector** (one value per player); each player maximises its own component; alliances form and dissolve.
- **p. 17–18:** **Alpha–beta pruning:** same answer as minimax without seeing all nodes; **α** = best value found so far on the path for MAX (lower bound); **β** = best value found so far on the path for MIN (upper bound). Pruning condition: at a node n, if a player above has a better choice, n is never reached in real play, so n and its subtree are pruned.
- **p. 19:** Worked pruning example (partly garbled text but the tree values are legible): first MIN node has value 2; second MIN node β becomes 3 at leaf 3; leaf 12 and 8 pruned.
- **p. 20:** Properties: pruning does not change the result; best case with perfect move ordering, time `O(b^(m/2))`, effective branching factor √b; random ordering `O(b^(3m/4))`; with the same time alpha–beta can search about twice as deep as minimax.
- **p. 21:** Ordering question: if leaves of B are (2,4,6) instead of (6,4,2), pruning does not occur until the last leaf.
- **p. 22:** Three orderings of one tree: right-to-left expands 9 leaves and prunes 0; left-to-right expands 7 and prunes 2; best ordering expands 5 and prunes 4. The result is always 3; the best move should be examined first.
- **p. 24–25:** Limited time: minimax generates the whole game space; alpha–beta still needs to reach terminal states. Shannon (1950): limit search depth; replace the utility function by a heuristic evaluation function `EVAL`. Two changes: terminal test → **cutoff test**; utility → **EVAL**. Formula: `H-MINIMAX(s, d) = EVAL(s) if CUTOFF-TEST(s, d)`.
- **p. 26–27:** EVAL estimates the expected utility of a position (like a heuristic in Ch. 3). Chess example: linear weighted function `Eval(s) = w1 f1(s) + w2 f2(s) + … + wn fn(s)`, where f_i = number of pieces of each type; weights pawn 1, knight/bishop 3, rook 5, queen 9.
- **p. 28:** **Horizon effect:** an unavoidable event (e.g. losing a piece) is pushed beyond the search horizon by delaying moves; example: a promotion after moving a pawn from row 7 to 8. Remedies: **quiescence search**, **singular extensions**.
- **p. 29–30:** Games with chance (dice, cards): **chance nodes**; value = weighted average of children by outcome probability (backgammon).
- **p. 31:** **EXPECTIMINIMAX(s)**:
  - `UTILITY(s)` if TERMINAL
  - `max_a EXPECTIMINIMAX(RESULT(s,a))` if MAX
  - `min_a EXPECTIMINIMAX(RESULT(s,a))` if MIN
  - `Σ_r P(r) · EXPECTIMINIMAX(RESULT(s,r))` if CHANCE
  - Example: `0.9 × 2 + 0.1 × 3 = 2.1`.
  - In stochastic games the **scale** of EVAL matters, not just the ordering; a positive linear transformation of EVAL can change the decision.
- **p. 32:** Game sizes and status: Tic-Tac-Toe `<10^4` states (solved, draw); checkers ≈10^20 (solved 2007, draw); chess ≈10^44, branching ≈35 (machine > human 1997); Go ≈10^170, branching ≈250 (machine > human 2016); Poker with imperfect information (Libratus and Pluribus, 2017–2019).
- **p. 33:** Chapter summary: Minimax (alternating max/min to leaves); Alpha–beta (minimax + pruning irrelevant branches, gives twice the depth for the same time); H-Minimax + EVAL (stop at depth d and estimate with EVAL); Expectiminimax (chance nodes with weighted average).
- **p. 34:** End; next: CSP.

### 2.6 PDF 6 — Constraint Satisfaction Problems (41 pages, AIMA Ch. 6)

- **p. 2:** CSP examples: map coloring (neighbors not same color), Sudoku, exam scheduling, circuit design, hospital shifts, production scheduling. Express as variables, domains, constraints and use one general solver.
- **p. 5:** **CSP definition:** finite set of variables `X1…Xn`; domains `D1…Dn` (non-empty possible values); constraints `C1…Cm` (allowed combinations). **State** = assignment of values to some or all variables; **consistent assignment** = violates no constraint; **complete assignment** = every variable has a value; **solution** = complete + consistent.
- **p. 6:** CSP as a standard search problem: initial state = empty assignment `{}`; successor = assign a value to one unassigned variable without conflict; goal test = current assignment is complete; step cost constant; path cost; all solutions at depth n → depth-first search is ideal.
- **p. 7:** Constraint types: **unary** (one variable, e.g. `SA ≠ green`), **binary** (two variables, e.g. `WA ≠ SA`, representable by a graph), **global** (arbitrary number, e.g. `Alldiff(X1,…,Xn)`); **preference (soft) constraints** (e.g. "professor prefers morning") → optimization problem.
- **p. 9–10:** Map coloring of Australia: variables `WA, NT, Q, NSW, V, SA, T`; domain `{red, green, blue}`; constraints `NT ≠ WA`, etc. Constraint graph: nodes = variables, edges = constraints; example solution; `T` is isolated and solved separately.
- **p. 11–12:** Cryptarithmetic: variables `F, T, U, W, R, O` and carries `X1, X2, X3`; domains digits 0–9 and carries {0,1}; constraints: `Alldiff(F,T,U,W,R,O)`, `O + O = R + 10·X1`, `X1 + W + W = U + 10·X2`, `X2 + T + T = O + 10·X3`, `X3 = F`, `F ≠ 0`. Example `TWO + TWO = FOUR`: `734 + 734 = 1468` (T=7, W=3, O=4, F=1, U=6, R=8); F must be 1 because the sum of two 3-digit numbers ≤ 1998.
- **p. 13:** 8-queens CSP: variables `v1…v8` = columns; domain `{1…8}` = row of queen. `{v1=4, v2=2, v3=8, v4=6, v5=1, v6=3, v7=5, v8=7}` = solution; second assignment is complete but inconsistent (`v1` and `v5` same row).
- **p. 14:** Sudoku CSP: 81 variables, domain `{1,…,9}`, 27 `Alldiff` constraints (9 rows, 9 columns, 9 3×3 boxes); solvable in a fraction of a second with arc consistency + backtracking.
- **p. 15:** Why naive search is bad: depth-limited tree with n variables and domain size d has leaves `(n·d)·((n−1)·d)·…·(1·d) = n!·d^n`, but only `d^n` complete assignments exist; assignment order is commutative → assign **one variable per level** → backtracking.
- **p. 16:** Three graph-coloring theorems: a graph with only even cycles (bipartite) needs 2 colors; a complete graph with n vertices needs n colors; a tree needs 2 colors.
- **p. 18:** **Backtracking search:** depth-first, one variable assigned per step, backtracks when no value works; the algorithm steps (choose unassigned variable, try values, recurse if consistent, return solution if complete, return failure if no value works); alone it is uninformed.
- **p. 19:** Step-by-step backtracking on Australia — slide text garbled (image/overlapping labels).
- **p. 20:** Three improvements: early failure detection → forward checking / arc consistency; value order → least-constraining value; variable order → MRV and degree heuristic.
- **p. 21:** **MRV (Minimum Remaining Values):** choose the variable with the fewest legal values remaining ("fail-first").
- **p. 22:** **Degree heuristic:** choose the variable involved in the most constraints with unassigned variables; used to break ties in MRV (e.g. first choice SA with degree 5).
- **p. 23–25:** Exercises: variables 1–6, choose next vertex (degree then MRV → node 4); which two vertices colored first? Answer `1=C, 2=A`.
- **p. 26:** **LCV (Least Constraining Value):** prefer the value that rules out the fewest values in neighboring variables ("succeed-first"); gives most flexibility for remaining assignments.
- **p. 28:** **Forward checking:** when X gets a value, for every unassigned variable Y connected to X by a constraint, delete every value of Y inconsistent with X's value; if a domain becomes empty → backtrack immediately.
- **p. 30:** Forward checking on 4-queens (step-by-step slide — text garbled but the method and the state "backtrack to X1" are legible).
- **p. 31:** **Constraint propagation:** propagate the implications of a constraint from one variable to others, not only current neighbors; example: after WA=red and Q=green, NT and SA must both be blue (they are neighbors), which forward checking does not see.
- **p. 32:** **Arc consistency:** edge `Y → X` is consistent if for every value of X there is at least one consistent value in Y; fastest propagation method, stronger than forward checking; run as preprocessing before search or as propagation after each assignment during search (**MAC**).
- **p. 33:** Step-by-step arc consistency example (garbled text); key note: if X loses a value, all arcs `X → Z` are rechecked; arc consistency detects inconsistency earlier than forward checking.
- **p. 34–36:** **k-consistency:** for every `k−1` variables and every consistent assignment to them, a consistent value can be assigned to the k-th. Levels: 1 = node consistency (unary), 2 = arc consistency, 3 = path consistency. Strongly k-consistent = consistent for 1…k; an n-variable problem that is strongly n-consistent is solved without backtracking. Worst-case time exponential; in practice only arc consistency and sometimes path consistency are used.
- **p. 37:** **Structure of CSP:** tree-structured CSP solved by directed arc consistency in linear time in number of variables (`O(n·d²)`); **independent subproblems**: a graph with several connected components can be solved separately: `d^n → (n/c)·d^c`; example: 80 binary variables split into 4 subproblems of 20 → `2^80` states (centuries) becomes `4 × 2^20` states (fraction of a second).
- **p. 38–39:** **Local search for CSP: min-conflicts:** initial state = complete assignment (maybe inconsistent); each step change one variable's value; choose the value with the fewest conflicts with other variables; runtime almost independent of problem size; can handle online changes; 1-million-queens solved in about 50 steps; Hubble telescope scheduling from 3 weeks to 10 minutes. Exam-scheduling CSP exercise: variables = courses, domain = time slots (and rooms), constraints = shared students not simultaneous, room capacity, soft constraint ≤2 exams/day per student; graph coloring analogy.
- **p. 40:** Summary table of CSP toolbox.
- **p. 41:** End; next: logic agents, Wumpus world, propositional logic.

### 2.7 PDF 7 — Knowledge-Based Agents, Wumpus World, Propositional Logic (57 pages)

- **p. 3:** A knowledge-based system has two parts: **knowledge base (KB)** = set of sentences in a formal language; **inference engine** = derives new knowledge to solve problems.
- **p. 4–5:** KB is a set of sentences; sentence = language of knowledge representation; **TELL** adds sentences to KB; **ASK** asks what is known; both may include inference. TELL: tell the agent what it needs; ASK: with the current knowledge, what action should I do?
- **p. 6:** A KB agent must represent states and activities, combine new percepts, update its internal view of the world, and infer appropriate actions; knowledge level vs implementation level.
- **p. 7:** **Wumpus world PEAS:** performance: gold +1000, fall in pit or be eaten −1000, each step −1, using arrow −10. Environment: Wumpus, pits, gold; smell in squares adjacent to Wumpus; breeze adjacent to pits; glitter in the gold square; Wumpus killed by shooting; arrow flies straight only; pick up gold. Sensors: smell, breeze, glitter, bump, scream. Actuators: turn left/right, go forward, pick up, shoot.
- **p. 8:** Wumpus environment properties: partially observable (local perception); deterministic (outcome exactly determined); sequential (not episodic); static (Wumpus and pits do not move); discrete; single-agent (Wumpus is a natural feature).
- **p. 9–16:** Wumpus world exploration diagram sequence; legend: A = agent, B = breeze, G = glitter/gold, OK = safe square, P = pit, S = stench, V = visited, W = Wumpus. (Mostly images; see Section 8.)
- **p. 17–18:** **Logic:** language with syntax (which wordings are well-formed) and semantics (meaning of a well-formed sentence). In logic, meaning defines truth of each sentence in each possible world (**model**). A model satisfies α if α is true in it. Example: `X + 2 ≥ y` is a sentence; `x + y` is not; true if x=7, y=1; false if x=0, y=6.
- **p. 19:** **Entailment:** `α ╞ β` — α entails β iff in every model where α is true, β is true; example `x+y=4` entails `4=x+y`.
- **p. 21–25:** Wumpus models; **KB = Wumpus rules + observations**; `KB ╞ α1` where α1 = "[1,2] is safe"; `KB ╞ α2` where α2 = "[2,2] is safe". (p. 21 shows "number of model states" = 2^3; the diagram layout is garbled.)
- **p. 26:** Inference by enumerating all possible models: check that α is true in all models where KB is true; if algorithm i derives α from KB: `KB ⊢_i α`.
- **p. 27:** Entailment `KB ╞ Q` and derivation `KB ⊢ Q` (a sequence of valid inference steps from KB to Q).
- **p. 28:** **Soundness:** if `KB ⊢ Q` then `KB ╞ Q` (inference produces only real entailments). **Completeness:** if `KB ╞ Q` then `KB ⊢ Q` (inference produces all entailments).
- **p. 30–31:** **Propositional logic:** atomic sentences are proposition symbols (P, Q, R) with truth values; complex sentences built with connectives: ¬ (not), ∧ (and), ∨ (or), ⇒ (implication), ⇔ (biconditional); precedence defined; literal = atomic sentence or negated atomic sentence; conjunction, disjunction; implication `(W1,3 ∧ P3,1) ⇒ ¬W2,2` (premise/antecedent and conclusion/consequent); biconditional A ⇔ B.
- **p. 33:** Truth table of five connectives (P, Q, ¬P, P ∧ Q, P ∨ Q, P ⇒ Q, P ⇔ Q).
- **p. 34:** Wumpus KB examples: `B1,1 ⇔ (P1,2 ∨ P2,1)`; `R1: ¬P1,1`.
- **p. 36:** **Valid** sentence: true in all models (e.g. `A ∨ ¬A`, True); relation to entailment: `KB ╞ α` iff `(KB ⇒ α)` is valid. **Satisfiable:** true in some model; unsatisfiable: true in no model (e.g. `A ∧ ¬A`); `KB ╞ α` iff `(KB ∧ ¬α)` is unsatisfiable.
- **p. 37–38:** Inference rules: **Modus Ponens** `α ⇒ β, α / β` (from `(WumpusAhead ∧ WumpusAlive) ⇒ Shoot` and `(WumpusAhead ∧ WumpusAlive)` infer `Shoot`); **And-Elimination** `α ∧ β / α` (from `WumpusAhead ∧ WumpusAlive` infer `WumpusAlive`); KB is a set of entailed sentences that grows monotonically with new information.
- **p. 39:** **Resolution rule:** unit resolution `l1 ∨ ... ∨ lk, m` (complementary literals) → `l1 ∨ ... ∨ l(i−1) ∨ l(i+1) ∨ ... ∨ lk`; generalized resolution with two clauses.
- **p. 41–42:** **CNF (conjunctive normal form):** conjunction of disjunctions of literals; k-CNF has exactly k literals per clause. Example `B1,1 ⇔ (P1,2 ∨ P2,1)` conversion in 4 steps:
  1. Eliminate ⇔: replace `α ⇔ β` with `(α ⇒ β) ∧ (β ⇒ α)`.
  2. Eliminate ⇒: replace `α ⇒ β` with `¬α ∨ β`.
  3. Move ¬ inwards with De Morgan and double negation.
  4. Apply distributivity (∧ over ∨) and flatten.
  - Result: `(¬B1,1 ∨ P1,2 ∨ P2,1) ∧ (¬P1,2 ∨ B1,1) ∧ (¬P2,1 ∨ B1,1)`.
- **p. 43:** Resolution algorithm to prove `KB ╞ α`: show `KB ∧ ¬α` is unsatisfiable: convert to CNF; apply resolution to every pair of clauses containing complementary literals; add the new clause if not already present; repeat until no more clauses can be added (KB does not entail α) or the empty clause is derived (KB entails α).
- **p. 44:** Resolution example: `KB = (B1,1 ⇔ (P1,2 ∨ P2,1)) ∧ ¬B1,1`, `α = ¬P1,2`.
- **p. 45:** **Horn clauses:** disjunction of literals with at most one positive literal, e.g. `(¬L1,1 ∨ ¬Breeze ∨ B1,1)`; can be written as an implication whose premise is a conjunction of positive literals and conclusion a single positive literal; **definite clause** has exactly one positive literal; positive literal = head, negative literals = body. Inference with Horn clauses uses **forward chaining** and **backward chaining**.
- **p. 46:** **Forward chaining** algorithm: determines whether proposition symbol q is entailed by a KB of Horn clauses (algorithm itself is an image in the slide; see Section 8).
- **p. 47–54:** Forward chaining step-by-step diagrams (images; no text in the layer).
- **p. 55:** **DPLL:** takes a sentence in CNF and checks possible models; includes **pure symbol** (a symbol that appears with the same sign in all clauses) and **unit clause** (all literals but one already false under the model).
- **p. 56:** **WalkSAT:** satisfiability by local search. Evaluation function = number of unsatisfied clauses; state space = complete assignments with flip of each symbol. In each iteration choose an unsatisfied clause and choose a symbol to flip; if a model is found, the sentence is satisfiable; otherwise unknown. With infinitely many flips one can partly test unsatisfiability, but the algorithm does not terminate if the sentence is unsatisfiable.
- **p. 57:** If m = number of clauses and n = number of symbols, the ratio `m/n` as a function of clauses per symbol: for small m/n satisfiability is more likely, for larger values less likely.

---

## 3. Comprehensive list of concepts and algorithms (with source)

### 3.1 Foundations (PDF 1)
- Four definitions/views of AI — p. 3
- Turing test, imitation game, total Turing test — p. 3–5
- Required capabilities: ML, automated reasoning, KR, NLP, robotics, machine vision — p. 5
- Historical milestones (McCulloch–Pitts 1943, Dartmouth 1956, Deep Blue 1997, AlexNet 2012, AlphaGo 2016, Transformer 2017, ChatGPT 2022) — p. 6
- Course roadmap, assessment, project rules — p. 9–14

### 3.2 Intelligent agents (PDF 2)
- Agent, sensors, actuators, percepts, actions, environment — p. 5
- PEAS description — p. 8
- Percept sequence, performance measure, rational agent, ideal rational agent — p. 11
- Rationality factors (performance measure, prior knowledge, percept sequence, actions) — p. 18
- Omniscience vs rationality; learning; autonomy — p. 19–20
- Environment properties: observability, determinism, episodic/sequential, static/dynamic/semi-dynamic, discrete/continuous, single/multi-agent — p. 21–26
- Agent function `f : P* → A`; agent program; agent = architecture + program — p. 14, 28–32
- Simple reflex agent; REFLEX-VACUUM-AGENT — p. 33–35
- Model-based reflex agent — p. 40–42
- Goal-based agent — p. 43–45
- Utility-based agent; utility function `U : S → ℝ` — p. 46–50
- Learning agent (performance element, critic, learning element, problem generator) — p. 51–54
- Case studies: Deep Blue, AlphaGo — p. 56–58

### 3.3 Problem solving and uninformed search (PDF 3)
- Problem formulation: state, initial state, actions, transition model/successor function, goal test, path cost, step cost — p. 6–12
- State space, search tree, node, fringe — p. 17–29
- Evaluation criteria (completeness, time, space, optimality); b, d, m — p. 30, 34
- BFS — p. 37–46
- UCS — p. 47–50
- DFS — p. 51–55
- DLS — p. 56–59
- IDS — p. 60–64
- Bidirectional search — p. 65–67
- Repeated states; Open and Closed lists; graph search — p. 68–70

### 3.4 Informed search (PDF 3)
- Heuristic function h(n) — p. 72–75
- g(n), h(n), h*(n), f(n), f*(n) — p. 77
- Monotonicity of f — p. 78
- Greedy best-first search — p. 79–88
- A* search — p. 89–94
- Admissibility — p. 90; optimality proof — p. 102–103
- Consistency — p. 104
- A* properties and optimal efficiency — p. 105–106
- Contours — p. 113–114
- IDA* — p. 115–116
- RBFS — p. 117–120
- SMA* — p. 121–122
- Heuristic design for 8-puzzle (h1, h2), dominance — p. 124–127
- Effective branching factor b* — p. 130–131
- Relaxed problems — p. 132

### 3.5 Local search and optimization (PDF 4)
- Local search, metaheuristic, state-space landscape — p. 5–8
- Hill climbing; steepest-ascent, stochastic, first-choice, random-restart variants — p. 11–23
- Failure causes: local maximum, plateau (shoulder, flat local maximum), ridge — p. 16–19
- Simulated annealing; acceptance probability — p. 25–27
- Local beam search; stochastic beam search — p. 28–29
- Genetic algorithm: encoding, population, fitness, selection, crossover, mutation, replacement — p. 31–55
- Tournament, roulette wheel, elitist selection — p. 41–42
- Single-point, two-point, uniform, order crossover — p. 39
- Bit-flip, exchange, inversion mutation — p. 40
- Continuous spaces: discretisation, gradient ascent/descent — p. 58
- Online vs offline search; online search problem — p. 59–60
- LRTA* — p. 62–65

### 3.6 Adversarial search (PDF 5)
- Game as search problem; game tree; formal game definition; terminal test; utility function — p. 4–8
- Zero-sum two-player MAX/MIN; multi-player utility vectors — p. 7, 15
- Minimax — p. 10–14
- Alpha–beta pruning; α and β; move ordering — p. 17–22
- Cutoff test, EVAL, H-Minimax — p. 24–27
- Horizon effect, quiescence, singular extensions — p. 28
- Chance nodes; expectiminimax — p. 29–31
- Game benchmarks and status — p. 32

### 3.7 Constraint satisfaction (PDF 6)
- CSP definition: variables, domains, constraints; consistent/complete assignment; solution — p. 5
- CSP as search problem — p. 6
- Unary, binary, global constraints; preference (soft) constraints — p. 7
- Constraint graph — p. 10
- Map coloring, cryptarithmetic, 8-queens, Sudoku — p. 9–14
- Backtracking search — p. 18
- MRV, degree heuristic, LCV — p. 21–26
- Forward checking — p. 28–30
- Constraint propagation — p. 31
- Arc consistency, MAC — p. 32–33
- k-consistency, node/path consistency — p. 34–36
- CSP structure: tree CSP, independent subproblems — p. 37
- Min-conflicts local search — p. 38–39

### 3.8 Logic and knowledge representation (PDF 7)
- Knowledge-based agent; KB; inference engine; TELL; ASK — p. 3–6
- Wumpus world (PEAS, environment, exploration) — p. 7–16
- Syntax, semantics, model — p. 17–18
- Entailment — p. 19, 23, 25, 27
- Inference by model checking — p. 26
- Soundness and completeness — p. 28
- Propositional logic syntax; connectives; literals; truth tables — p. 30–34
- Validity and satisfiability — p. 36
- Modus ponens, and-elimination — p. 37–38
- Resolution (unit and generalized); CNF and its conversion — p. 39–44
- Horn clauses, definite clauses; forward and backward chaining — p. 45–54
- DPLL (pure symbol, unit clause) — p. 55
- WalkSAT; m/n clause-to-symbol ratio — p. 56–57

---

## 4. Important formulas and pseudocode

### 4.1 Agents
- Agent function: `f : P* → A` (PDF 2, p. 14, 28)
- Utility function: `U : S → ℝ` (PDF 2, p. 48)
- Vacuum world with n locations: total states = `n × 2^n` (PDF 2, p. 37)
- Table size example: `2^(60 × 60 × 50M)` (PDF 2, p. 38)

**REFLEX-VACUUM-AGENT** (PDF 2, p. 35):
```
function REFLEX-VACUUM-AGENT([location, status]) returns an action
    if status = Dirty then return Suck
    else if location = A then return Right
    else if location = B then return Left
```

**Vacuum agent program** (PDF 2, p. 39):
```
Action MyAgent(Location, State) {
    if (State == Dirty) return Suck;
    else if (Location == A) return Right;
    else if (Location == B) return Left;
}
```

### 4.2 Search (PDF 3)
- General evaluation: `f(n) = g(n) + h(n)` and `f*(n) = g(n) + h*(n)` (p. 77)
- BFS: time `O(b^(d+1))`, space `O(b^(d+1))`; total nodes `1 + b + b² + … + b^d` (p. 42–43)
- UCS: time/space `O(b^⌈C*/ε⌉)` (p. 49)
- DFS: time `O(b^m)`, space `O(bm)` (p. 54)
- DLS: time `O(b^L)`, space `O(bL)` (p. 57)
- IDS: time `O(b^d)`, space `O(bd)`; node regeneration:
  `N_DLS = b^0 + b^1 + … + b^d`
  `N_IDS = (d+1)b^0 + d·b^1 + (d−1)b^2 + … + 1·b^d` (p. 62–63)
- Bidirectional: time/space `O(b^(d/2))` (p. 66)
- Greedy: `f(n) = h(n)`; time/space `O(b^m)` (p. 79, 87)
- Admissibility: `0 ≤ h(n) ≤ h*(n)` (p. 90)
- Consistency: `h(n) ≤ c(n, a, n′) + h(n′)` (p. 104)
- Monotonicity: `f(n1) ≤ f(n2) ≤ f(n3) ≤ …` (p. 78)
- IDA*: threshold on `f = g + h`; expand only `f < f-limit`; space `O(bd)` (p. 115–116)
- Heuristic dominance: `h2(n) ≥ h1(n)` for all n (p. 126)
- Effective branching factor: `N + 1 = 1 + b* + (b*)² + … + (b*)^d` (p. 130)
- 8-puzzle heuristics: `h1` misplaced tiles, `h2` sum of Manhattan distances (p. 125)

**BFS algorithm with queue** (PDF 3, p. 40):
1. Create an empty queue and put the initial state in it.
2. If the queue is empty, there is no solution; otherwise read the front element.
3. If the element is the goal, return the path as the answer.
4. Otherwise remove it from the queue, add its children (if any and not visited) to the end of the queue, and go to step 2.

**General tree search** (PDF 3, p. 19, described in text; figure is an image): all algorithms differ only in the choice of which node from the fringe to expand next.

**A* optimality proof steps** (PDF 3, p. 103):
```
f(G2) = g(G2)            because G2 is a goal and h = 0
g(G2) > g(G)             because G2 is suboptimal
f(G) = g(G)
f(G2) > f(G)
h(n) ≤ h*(n)             because h is admissible
g(n) + h(n) ≤ g(n) + h*(n)
f(n) ≤ f(G) < f(G2)      for n on the optimal path
```

### 4.3 Local search (PDF 4)
- Gradient ascent: `x ← x + α · ∇f(x)` (p. 58)
- Simulated annealing acceptance: `P = e^(ΔE / T)`, `ΔE < 0` for worsening, `T` decreases (p. 26)
- Roulette selection: `p_i = f_i / Σ_j f_j` (p. 42)
- GA fitness example: `error = |X + 2Y + 3Z + 4Q + 5W − 40|`, `fitness = 1 / (1 + error)` (p. 46)
- LRTA*: `H(s) ← min_a [ c(s, a, s′) + H(s′) ]`, with `H(s) = h(s)` initially (p. 63)
- Typical GA parameters: population 20–200; crossover 0.6–0.9; mutation 0.01 or 1/chromosome length (p. 43)

**Hill climbing (described in text, PDF 4, p. 12; pseudocode slide is an image):**
```
current ← random initial state
loop:
    neighbor ← best among current's neighbors
    if neighbor is not better than current: return current
    current ← neighbor
```

**GA skeleton** (PDF 4, p. 36):
```
1. Start: generate n random chromosomes
2. Fitness: evaluate fitness of each chromosome
3. Selection: choose two parents by fitness
4. Crossover: combine parents with probability pc
5. Mutation: mutate each gene of the child with probability pm
6. Accept/Replace: put children in the new population
7. Test: if termination condition holds, return the best answer
8. Loop: go back to step 2
```

### 4.4 Games (PDF 5)
- Minimax:
```
MINIMAX(s) = UTILITY(s)                 if terminal
             max_a MINIMAX(RESULT(s,a))   if MAX's turn
             min_a MINIMAX(RESULT(s,a))   if MIN's turn
```
- Minimax costs: time `O(b^m)`, space `O(bm)` (p. 14)
- Alpha–beta: α = best (highest) value so far for MAX on the path; β = best (lowest) value so far for MIN on the path (p. 17)
- Alpha–beta pruning rule: if a player at an ancestor has a better choice, node n is never reached and its subtree is pruned (p. 18)
- Alpha–beta complexity: `O(b^(m/2))` with perfect ordering; `O(b^(3m/4))` with random ordering (p. 20)
- H-Minimax: `H-MINIMAX(s, d) = EVAL(s) if CUTOFF-TEST(s, d)` (p. 25)
- Chess EVAL: `Eval(s) = w1 f1(s) + w2 f2(s) + … + wn fn(s)`; values pawn 1, knight/bishop 3, rook 5, queen 9 (p. 27)
- Expectiminimax (p. 31):
```
EXPECTIMINIMAX(s) =
    UTILITY(s)                                     if TERMINAL
    max_a EXPECTIMINIMAX(RESULT(s, a))             if MAX
    min_a EXPECTIMINIMAX(RESULT(s, a))             if MIN
    Σ_r P(r) · EXPECTIMINIMAX(RESULT(s, r))        if CHANCE
```
  Example: `0.9 × 2 + 0.1 × 3 = 2.1`

### 4.5 CSP (PDF 6)
- Solution = complete + consistent assignment (p. 5)
- Naive tree leaves: `n! · d^n`; complete assignments: `d^n` (p. 15)
- Tree-structured CSP: `O(n · d²)` (p. 37)
- Independent subproblems: `d^n → (n/c) · d^c` (p. 37)
- Alldiff constraint; cryptarithmetic equations `O + O = R + 10·X1`, `X1 + W + W = U + 10·X2`, `X2 + T + T = O + 10·X3`, `X3 = F`, `F ≠ 0` (p. 11)
- Min-conflicts: select the value with the fewest conflicts (p. 38)

**Backtracking search steps** (PDF 6, p. 18):
1. Pick an unassigned variable (which one? → MRV and degree).
2. For each value in the domain, in some order (which order? → least-constraining value):
   - if consistent with the assignment, assign it and recurse.
   - if the assignment is complete, return it.
3. If no value works, return failure (backtrack).

**Forward checking** (PDF 6, p. 28): after assigning X, for each unassigned Y connected to X by a constraint, delete from Y's domain every value inconsistent with X's value; if any domain becomes empty, backtrack immediately.

**Arc consistency** (PDF 6, p. 32): edge `Y → X` is consistent if for every value of X there is a consistent value in Y; after X loses a value, recheck all arcs `X → Z`.

### 4.6 Logic (PDF 7)
- Entailment: `KB ╞ α`; derivation: `KB ⊢ α` (p. 27)
- Soundness: if `KB ⊢ Q` then `KB ╞ Q`; completeness: if `KB ╞ Q` then `KB ⊢ Q` (p. 28)
- `KB ╞ α` iff `(KB ⇒ α)` is valid (p. 36)
- `KB ╞ α` iff `(KB ∧ ¬α)` is unsatisfiable (p. 36)
- Modus ponens: `α ⇒ β, α / β`; And-elimination: `α ∧ β / α` (p. 37–38)
- Unit resolution: `l1 ∨ … ∨ lk, m` → `l1 ∨ … ∨ l(i−1) ∨ l(i+1) ∨ … ∨ lk`; generalized resolution: resolve two clauses on complementary literals (p. 39)
- CNF conversion: `α ⇔ β` → `(α ⇒ β) ∧ (β ⇒ α)`; `α ⇒ β` → `¬α ∨ β`; move ¬ inwards (De Morgan, double negation); distribute ∧ over ∨ and flatten (p. 42)
- Resolution refutation: convert `KB ∧ ¬α` to CNF; resolve pairs with complementary literals; add new clauses; stop at empty clause (`KB ╞ α`) or saturation (`KB` does not entail α) (p. 43)
- Horn clause: at most one positive literal; definite clause: exactly one positive literal; head = positive literal, body = negative literals (p. 45)
- DPLL: CNF input; pure symbol (same sign in all clauses); unit clause (all literals except one already false) (p. 55)
- WalkSAT: evaluation = number of unsatisfied clauses; flip a symbol in an unsatisfied clause until a model is found or the flip limit is reached (p. 56)

### 4.7 Pseudocode shown as images (not extractable)
The following algorithm slides exist but are images in the PDF; the text layer is empty or only the title:
- PDF 3: general tree search (p. 29), RBFS algorithm (p. 118), SMA* step-by-step (p. 122).
- PDF 4: hill-climbing pseudocode (p. 12), simulated-annealing pseudocode (p. 26).
- PDF 5: textbook minimax algorithm (p. 12), minimax tree example (p. 13).
- PDF 6: backtracking on Australia (p. 19), 4-queens forward checking (p. 30).
- PDF 7: forward chaining algorithm (p. 46) and its step-by-step figures (p. 47–54).
The formulas that are repeated in text slides (minimax, expectiminimax, CNF conversion, etc.) were captured above.

---

## 5. Comparison of algorithms and techniques

### 5.1 Uninformed search (PDF 3, p. 67 and p. 134)

| Criterion | BFS | UCS | DFS | DLS | IDS | Bidirectional |
|---|---|---|---|---|---|---|
| Complete? | Yes* | Yes* | No | Yes if L ≥ d | Yes* | Yes* |
| Time | `O(b^(d+1))` | `O(b^⌈C*/ε⌉)` | `O(b^m)` | `O(b^L)` | `O(b^d)` | `O(b^(d/2))` |
| Space | `O(b^(d+1))` | `O(b^⌈C*/ε⌉)` | `O(bm)` | `O(bL)` | `O(bd)` | `O(b^(d/2))` |
| Optimal? | Yes* (equal step costs) | Yes | No | No (unless L = d) | Yes* (equal step costs) | Yes* (equal step costs) |
| Data structure | Queue (FIFO) | Priority queue by g(n) | Stack (LIFO) | Stack with depth limit | Repeated DLS | Two searches |

`*` under conditions: finite b, positive or constant step costs, etc. (PDF 3, p. 67).

### 5.2 Informed search (PDF 3, p. 134, 105–106, 120–121)

| Method | Evaluation | Complete | Optimal | Memory |
|---|---|---|---|---|
| Greedy best-first | `f(n) = h(n)` | No (loops possible) | No | `O(b^m)` |
| A* | `f(n) = g(n) + h(n)` | Yes with finite f contour | Yes if h admissible (graph search: consistent) | exponential |
| IDA* | f-cost threshold | Yes with admissible h | Yes with admissible h | `O(bd)` (linear) |
| RBFS | f-value + best alternative | Yes with admissible h | Yes with admissible h | linear in depth |
| SMA* | A* with memory bound | Yes if goal within memory | Yes under conditions | bounded by memory |

### 5.3 Local search methods (PDF 4, p. 66)

| Method | Core idea | Strength | Weakness |
|---|---|---|---|
| Hill climbing | Always move to best neighbor | Simple, fast, `O(1)` memory | Local maximum, plateau, ridge; incomplete; not optimal |
| Random-restart HC | Repeat HC from random states, keep best | Almost complete | Repeats work; tuning of restarts |
| Simulated annealing | Accept bad moves with probability `e^(ΔE/T)`, decrease T | Escapes local maxima; simple, fast, `O(1)` memory | Schedule tuning; repeated work |
| Local beam search | Keep k states in parallel, select best successors | Focuses on promising regions; k × parallelism / diversity | Parameters; can converge to one region |
| Genetic algorithm | Population + selection + crossover + mutation | Parallel, diverse; good for optimization; continuous and discrete | Parameter tuning; repeated work; no guarantee |
| LRTA* | HC with learned memory `H(s)` | Works in unknown/online environments | Not complete in infinite spaces; `O(n²)` worst case |

### 5.4 Games (PDF 5, p. 33)

| Method | When to use | Main idea |
|---|---|---|
| Minimax | Small game trees, optimal opponent | Alternate max/min to leaves |
| Alpha–beta | Larger trees, same result as minimax | Prune branches that cannot affect the decision; doubles search depth for the same time |
| H-Minimax + EVAL | Real games with limited time | Cutoff test at depth d + heuristic evaluation |
| Expectiminimax | Games with chance (dice, cards) | Chance nodes = weighted average of children |
| MCTS + neural networks | Go, AlphaGo (named only, not detailed) | Monte Carlo tree search + neural networks (PDF 5, p. 2, 29, 34; PDF 2, p. 58) |

### 5.5 CSP techniques (PDF 6, p. 40)

| Method | What it does | Advantage |
|---|---|---|
| Backtracking | DFS assigning one variable per step | Foundation of all methods |
| MRV | Choose variable with fewest remaining values | Early failure detection |
| Degree heuristic | Choose most constrained variable | Branching factor reduction; tie-break for MRV |
| LCV | Try least-constraining value first | More flexibility for remaining variables |
| Forward checking | Delete inconsistent neighbor values | Early failure, removes more values |
| Arc consistency (MAC) | Propagate constraints across arcs of the graph | Stronger than forward checking; detects inconsistency earlier |
| Min-conflicts | Local search on complete assignments | Very large problems; online changes |
| Tree/independent structure | Solve components or trees separately | Linear time for tree CSP |

### 5.6 Agent types (PDF 2, p. 55)

| Agent type | What it uses | How it decides |
|---|---|---|
| Simple reflex | Only current percept | Condition–action rules |
| Model-based reflex | Current state + world model | Rules on internal state |
| Goal-based | State + goals | Search and planning |
| Utility-based | State + utility function | Maximise expected utility |
| Learning | All of the above + feedback from critic | Improves with experience |

---

## 6. Relationships and dependencies between the concepts

1. **Agents → search**: the goal-based agent (PDF 2, p. 43–45) is implemented by problem-solving search (PDF 3, p. 6–7). The A* example in PDF 1 (p. 11) is a goal-based agent that finds a path.
2. **Environment properties → algorithm choice**: partially observable → model-based agents; deterministic → search; partially observable/dynamic → online search and LRTA*; multi-agent competitive → games; static → CSP and local search.
3. **Uninformed search → informed search**: BFS/UCS/DFS/IDS are the base; heuristics add problem knowledge. A* = UCS (`g`) + greedy (`h`). IDS → IDA* (depth limit → f-cost limit); DFS → RBFS; A* → SMA*.
4. **Search complexity → local search**: when the state space is too large and the path is irrelevant, systematic search is replaced by local search (PDF 4, p. 5–6; PDF 3, p. 76 cross-reference).
5. **Heuristic in search → EVAL in games**: PDF 4/PDF 3 h(n) estimates cost to goal; PDF 5 EVAL estimates utility of a game position (PDF 5, p. 26 explicitly compares EVAL with the Chapter 3 heuristic).
6. **State-space landscape → simulated annealing → genetic algorithm**: HC fails on local maxima/plateaus; SA accepts bad moves; stochastic beam search preserves diversity → GA with crossover/mutation (PDF 4, p. 25–31).
7. **Search/CSP/local search**: local search is applied to CSP as min-conflicts (PDF 6, p. 38); CSP combines DFS backtracking with heuristics and propagation.
8. **CSP → logic**: CSP solves structured constraint problems; logic agents represent knowledge as sentences and infer new facts (PDF 6, p. 41 → PDF 7). The Wumpus world is used in both PDF 6 exercise (p. 41) and PDF 7 (p. 7–16).
9. **Logic pipeline**: syntax/semantics → entailment → inference rules (modus ponens, resolution) → CNF → resolution refutation → Horn clauses + forward/backward chaining → SAT (DPLL, WalkSAT). Wumpus KB is the running example.
10. **Search → games**: minimax is depth-first search on a game tree; alpha–beta is minimax with pruning; H-Minimax = depth-limited search + EVAL; expectiminimax adds chance nodes; MCTS/neural networks are named for AlphaGo only.

**Dependency/order for study (from course roadmap and prerequisites):**
PDF 1 → PDF 2 → PDF 3 (needs state space and trees) → PDF 4 (local search, refers to Ch. 3) → PDF 5 (games, refers to Ch. 3 heuristics) → PDF 6 (CSP, refers to backtracking/search) → PDF 7 (logic, uses Wumpus world and the CSP example from Ch. 6).

---

## 7. Potential implementation approaches (based only on these materials)

The materials do **not** name a programming language or library. They name only the reference book (Russell & Norvig, AIMA) and the course projects (PDF 1, p. 13–14). Any implementation must follow the algorithms exactly as given in the slides. Suggested structure:

### 7.1 Agents (PDF 2)
- Implement the vacuum-world state space (`n × 2^n`), the two-location agent function (PDF 2, p. 39), and the five agent types (simple reflex, model-based, goal-based, utility-based, learning).
- Use the PEAS table (PDF 2, p. 8) to describe each scenario.
- A learning agent needs four separate components (performance element, critic, learning element, problem generator).

### 7.2 Uninformed search (PDF 3)
- **BFS**: queue (FIFO) as in PDF 3, p. 40; test on 8-puzzle, Romania map, or maze.
- **UCS**: priority queue by `g(n)`.
- **DFS / DLS / IDS**: stack (LIFO), depth limit L, repeated depth limit 0,1,2,…; verify the overhead example `N_DLS = 111,111` vs `N_IDS = 123,456` (b=10, d=5).
- **Bidirectional**: forward from start and backward from goal; requires reversible actions.
- Track expanded vs generated nodes, max frontier size, path cost, and optimality, matching the comparison table (PDF 3, p. 67, 134).

### 7.3 Informed search (PDF 3)
- **Greedy best-first** with `f = h`; **A\*** with `f = g + h`; **IDA\*** with f-cost threshold; **RBFS** and **SMA\***.
- Implement 8-puzzle with `h1` (misplaced tiles) and `h2` (Manhattan distance) and reproduce the comparison table (PDF 3, p. 127) and effective branching factor (p. 130).
- Verify admissibility on small examples (`0 ≤ h ≤ h*`) and the A* optimality argument (PDF 3, p. 103).
- Test on the Romania map and the maze (PDF 3, p. 110–111).
- Graph search with Open/Closed lists (PDF 3, p. 69–70) and repeated-state handling (p. 68).

### 7.4 Local search (PDF 4)
- **8-queens** with hill climbing: complete-state formulation, 56 successors per state, `h` = attacking pairs; include steepest-ascent, stochastic, first-choice, sideways moves, random restarts; reproduce 14 % / 94 % statistics (PDF 4, p. 20).
- **Simulated annealing** with acceptance `P = e^(ΔE/T)` and a cooling schedule; reproduce the probability table (PDF 4, p. 27).
- **Local beam search** with k states; **stochastic beam search**.
- **GA** for the equation `X + 2Y + 3Z + 4Q + 5W = 40` (PDF 4, p. 44–54) and for 8-queens (PDF 4, p. 35) or TSP (permutation encoding, order crossover). Report best fitness per generation (PDF 4, p. 43).
- **Continuous optimization**: discretisation ±δ and gradient ascent `x ← x + α∇f(x)` (PDF 4, p. 58).
- **Online search / LRTA\*** on a small maze/1-D example (PDF 4, p. 62–64).

### 7.5 Games (PDF 5)
- **Minimax** on Tic-Tac-Toe (≤ 9! = 362,880 terminal nodes) and **alpha–beta** with move ordering; count evaluated leaves (PDF 5, p. 20–22).
- **H-Minimax + EVAL** at fixed depth d, with cutoff test and chess-style linear EVAL (PDF 5, p. 25–27).
- **Expectiminimax** on a small dice game with chance nodes (PDF 5, p. 30–31).
- Course Project 2 (PDF 1, p. 13): intelligent opponent for Tic-Tac-Toe or Connect Four using minimax + alpha–beta.
- The slides do not give details of MCTS or neural networks; only the names and the AlphaGo/AlphaZero reference.

### 7.6 CSP (PDF 6)
- Build a general CSP solver: variables, domains, binary/global constraints, constraint graph.
- Implement **backtracking** with selectable variable order (MRV, degree) and value order (LCV); forward checking; arc consistency / MAC; min-conflicts.
- Test problems: Australia map coloring, `TWO + TWO = FOUR` (answer 734 + 734 = 1468), 8-queens, 4-queens forward checking, Sudoku (81 variables, 27 Alldiff constraints), exam scheduling (PDF 6, p. 39).
- Compare solutions with and without MRV/LCV/forward checking/arc consistency.

### 7.7 Logic agent (PDF 7)
- Implement a **knowledge base** with TELL/ASK.
- Encode the **Wumpus world** (PDF 7, p. 7–8) and KB rules such as `B1,1 ⇔ (P1,2 ∨ P2,1)`, `R1: ¬P1,1`.
- Implement **model checking** entailment for small KBs; verify `KB ╞ α1`, `KB ╞ α2` (PDF 7, p. 23, 25).
- Implement **CNF conversion**, **resolution refutation** (`KB ∧ ¬α` unsatisfiable; derive empty clause), **Horn forward chaining** (and backward chaining as named), **DPLL**, and **WalkSAT**; use the Wumpus KB example on PDF 7, p. 44.

### 7.8 Suggested project sequence (from PDF 1, p. 13 and roadmap)
1. Search project: solve a problem with BFS and A* (8-puzzle or maze); compare expanded nodes (expected: A* expands far fewer nodes, cf. PDF 3, p. 111, 127).
2. Game project: Tic-Tac-Toe or Connect Four opponent with minimax + alpha–beta.
3. Optional mini-tasks from the slides: 8-queens local search, GA equation example, CSP solver (map coloring/Sudoku), Wumpus logic agent.
4. Final exam topics: tracing algorithms on paper, designing heuristics, logic (PDF 1, p. 13).

---

## 8. Unreadable or unclear content (reported, not guessed)

### 8.1 General extraction limits
- The PDFs are Persian slide decks; the text layer extracts with some displaced Persian letters and glyphs (e.g. "میگ رتیم", "ماش ر نی", "مس ری"). Meaning was read from context; exact Persian wording is not guaranteed.
- All **images, diagrams, screenshots, tables drawn as pictures, and pseudocode images** have no text layer. They are listed below.
- The PDF files include an extra blank page after the last slide (PDF 1–7).
- No OCR tool was available in the workspace, so image-only slides were not converted to text.

### 8.2 Per-PDF unclear pages
**PDF 1**
- p. 4: Turing-test room diagram is an image; only the dialogue text is readable.
- p. 10: roadmap numbers/layout partially interleaved; the eight station names and their topics are readable.
- p. 13: the "دو پروژه ۶" heading and score split (20 marks, final exam 14, projects 6) are partly interleaved; the project descriptions are readable.

**PDF 2**
- p. 16: vacuum state graph is an image.
- p. 25: environment classification table has interleaved columns; the row labels and the hardest case (partially observable, nondeterministic, sequential, dynamic, continuous, multi-agent, e.g. taxi driving) are readable, but some individual cells are garbled.
- p. 32, 41, 44, 47, 52: architecture diagrams are images (structure labels only).
- p. 36: the storage-table slide is cut/overlapped ("…" rows); the state count `n × 2^n` is on p. 37.
- p. 58: layout is interleaved, but the text (move 37, move 78, Deep Blue vs AlphaGo) is readable.

**PDF 3**
- p. 11: diagram/photo not readable.
- p. 19–20: general tree-search algorithm figure is an image (only captions readable).
- p. 29: tree-search algorithm image, not readable.
- p. 48, 50, 52, 55, 59, 61, 82–85, 93, 95–101, 107–109, 111: graph/tree figures with numerical labels are images; the surrounding text and some numbers are readable, but step-by-step values in the figures cannot be verified from text.
- p. 110: the Romania A* trace text is badly interleaved; selected f-values (e.g. Arad 366, Sibiu 393, Bucharest 450) are readable, the full step order is not reliably readable.
- p. 118: RBFS algorithm is an image (only the caption is readable).
- p. 119: RBFS step text is garbled.
- p. 122: SMA* step-by-step figure is an image.
- p. 128, 129, 131: heuristic figures/tables are images; the comparison numbers on p. 127 are readable.
- p. 134: summary table labels are interleaved with values, but the row/column content is readable.

**PDF 4**
- p. 7, 15: landscape figures are images.
- p. 12: hill-climbing pseudocode is an image (text description on p. 11–12).
- p. 14: two 8-queens states are figures.
- p. 26: simulated-annealing pseudocode is an image (formula and description on p. 26 are readable).
- p. 35: GA on 8-queens figure is an image.
- p. 58–66: diagrams are images; the gradient formula and LRTA* update are readable.
- p. 64: the 1-D LRTA* example explanation is heavily interleaved; the state values and `H` update are partly readable, the exact step narrative is not reliable.

**PDF 5**
- p. 12: textbook minimax algorithm is an image — no pseudocode text readable (formula version on p. 10 is readable).
- p. 13: minimax tree example figure is an image.
- p. 19: subtree figure and explanation are interleaved; the leaf values and the pruning marks (✕) are partly readable, but the full step-by-step narrative cannot be recovered reliably.
- p. 20–22: pruning figures; the textual conclusions (0 of 9, 2 of 9, 4 of 9 pruned; orders) are readable.
- p. 32: game-size table has interleaved columns; the game names and approximate sizes are readable, some status labels (e.g. which game is imperfect-information) are partly garbled.
- p. 33: summary table layout is interleaved; the four methods and their core ideas are readable.

**PDF 6**
- p. 10, 13, 14: map/Sudoku/8-queens figures are images; their textual descriptions are readable.
- p. 19: backtracking step-by-step on Australia is garbled ("گاگامم WNQTA:۳::۲۱…") — not readable.
- p. 24: exercise answer text is partly interleaved ("درجه گره 2 = 6", "درجه گره 3 = 4", etc.); the method (degree then MRV → node 4) is readable but the exact degree numbers are inconsistent in the text.
- p. 29: forward-checking step text is garbled (only "domain of SA became empty!" fragment readable).
- p. 30: 4-queens forward-checking steps are garbled; only the procedure and "backtrack to X1" are readable.
- p. 33: arc-consistency step text is garbled.
- p. 37: explanation of tree CSP/independent subproblems is partly interleaved; the formulas `O(n·d²)` and `d^n → (n/c)·d^c` are readable.

**PDF 7**
- p. 1–2: blank/cover with no readable text.
- p. 9–16: Wumpus exploration grids are images; only the legend and page titles are readable.
- p. 20, 32, 35, 40, 44: diagrams/truth tables are images or empty in text; content inferred only where repeated in adjacent text (truth table on p. 33, resolution example on p. 43–44 heading).
- p. 21: "تعداد حالت ها = ۲۳" is ambiguous in extraction (probably `2^3`); the model diagram is not readable.
- p. 22–25: Wumpus KB/model figures are images; the statements `KB ╞ α1` and `KB ╞ α2` are readable.
- p. 42: CNF conversion lines are partially garbled by symbol encoding (⇒, ∨, ∧ show as blank or wrong glyphs); the four steps and final clause set are readable from the English text and the formula.
- p. 46: forward-chaining algorithm is an image.
- p. 47–54: forward-chaining step-by-step slides have only titles ("زنجیر پیشرو") and page numbers — no readable content.
- p. 55: DPLL description is readable but the pseudocode/algorithm figure (if present) is not.
- p. 56: WalkSAT description is readable; no pseudocode text.
- p. 57: the `m/n` ratio discussion is readable but its graph/figure is not.

### 8.3 Content named but not taught in detail
- **MCTS (Monte Carlo Tree Search)**, **AlphaGo/AlphaZero neural networks**, and **self-play** are mentioned only as context (PDF 2, p. 58; PDF 5, p. 2, 29, 34) — no algorithm details are given.
- **Forward/backward chaining** is defined and named (PDF 7, p. 45–46), but the forward-chaining algorithm itself is an image and not readable.
- **First-order logic** is listed in the roadmap (PDF 1, p. 10) but is not covered in PDF 7 (only propositional logic and Horn clauses).
- **DPLL and WalkSAT** details are brief (PDF 7, p. 55–57); the full algorithms are not given as readable pseudocode.
- **AIMA "Figure" examples** (minimax textbook listing, hill-climbing pseudocode, simulated-annealing pseudocode, RBFS, SMA*, forward chaining) are present as images only.
