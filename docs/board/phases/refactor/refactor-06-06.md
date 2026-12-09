#### Phase 06.06: Goal Decomposition

**Overview**

Elevate Ontology's Sprite AI from a single-method reactive policy into a stratified two-layer deliberative architecture grounded in HTN task decomposition and Utility-scored finite-state selection—while strictly preserving epistemic boundedness and Separation of Duties.

At the **Goal layer** (`CognitionMechanics` / `GoalResolver`), generalize `memory.stack` subsumption beyond spatial `LAYERED` door traversal into a declarative, multi-method online decomposition framework (`PREREQUISITE` outcomes, pluggable `Locator` operators, Motivation-weighted method selection, and failed-method rollback exclusion). At the **Intention layer** (`TransitionMechanics` / `TransitionExecutor`), replace first-match transition short-circuiting with candidate-set evaluation and Motivation-driven tactical selection across competing loops that satisfy the *same* active `Goal`, while removing cross-Goal category transitions (`mine` to `build`, `barter` to `threaten`) that violate Separation of Duties.

##### Specification

**1. Architectural Separation of Planning Concerns**

| Planning Construct | Ontology Layer | Mechanism |
| --- | --- | --- |
| Compound Task | `CognitionMechanics` | Active `sprite.state.goal` with unmet preconditions |
| Decomposition Methods ($M$) | `GoalResolver` + `automata/goals/main.yaml` | Ordered/scored `MethodConfiguration` entries under `Outcomes.PREREQUISITE` (and `Outcomes.LAYERED`) |
| Task Stack (`TasksToProcess`) | `SpriteState.memory.stack` | LIFO `PUSH` on decomposition, `Recall.remember()` pop on `COMPLETE`, `UNWIND` on `LOST` |
| Online Backtracking | `Perception` + `ResolutionContext` | Per-parent excluded method/asset sets populated when a pushed subgoal resolves `LOST` |
| Leaf Primitive Execution | `TransitionMechanics` + `automata/intentions/main.yaml` | Single-goal reactive Intention loop rooted at `idle` |
| Tactical Style Selection | `TransitionExecutor` + `TacticalSelector` | Exhaustive outer candidate evaluation over competing same-Goal loops weighted by `Psyche.motivation` |

**2. Outcome Precedence & Generalized Decomposition**

Extend `OUTCOME_PRECEDENCE` in `app.services.automaton.executors.resolutions`:

$$\text{COMPLETE} \succ \text{LAYERED} \succ \text{PREREQUISITE} \succ \text{LOST}$$

* `COMPLETE`: Objective satisfied; evicts active Goal (`TerminalOutcome`) so `Recall.remember` pops any suspended parent from `memory.stack`.
* `LAYERED`: Cross-layer mismatch; retains specialized `DoorLocator` BFS routing over `memory.doors`.
* `PREREQUISITE`: Same-layer compound Goal missing material, inventory, or relational preconditions (e.g., `Goals.PROPERTY` lacking build materials in `inventory.pack`). Its top-level ISL guard must be an $O(1)$ state check (no Board scans) so satisfied Goals incur zero `Locator` overhead. When triggered, `PrerequisiteOutcome` evaluates candidate `MethodRule` entries, filters out excluded/unlocatable/inadmissible methods, selects the highest-utility method via `Psyche.motivation`, pushes the parent onto `memory.stack`, and installs the located child `Goal`.
* `LOST`: Unreachable or stalled Goal; executes `UNWIND` and records the failed method/asset against the unwound parent so subsequent ticks select an alternate method instead of oscillating.

**3. Multi-Candidate Transition Evaluation & Performance Guardrails**

* **Preserve inner short-circuiting:** `Backend.evaluate(conditions, locals)` continues to short-circuit on the first falsy conjunct (mandatory for ISL null-safety and fast category rejection).
* **Exhaustive outer collection (`candidates`) scoped to `TransitionMechanics`:**
* `TransitionExecutor.evaluate(...)` remains short-circuited for single-path automata (`PlotMechanics`, `SeasonMechanics`).
* `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` evaluates all outgoing transitions from `current_state` and returns every satisfied `Transition`.
* In `TransitionMechanics.update`:
1. **Idle-no-goal fast path:** If `current_state == Intentions.IDLE and sprite.state.goal is None`, skip `candidates()` entirely (zero `eval()`/lambda calls for idle unengaged sprites).
2. **Reuse `locals` dict per tick:** Mutate `'sprite'` and `'assets'` keys in a single pre-allocated dict across the sprite loop instead of constructing a fresh dict per sprite per tick, and cache `board.states(layer)` per layer per tick.
3. **Zero-allocation fast path on singleton matches:** Filter candidates via `AnimationMap.action(..., intention=t.next)`; bypass `TacticalSelector` whenever `len(admissible) <= 1`.
4. **Explicit self-loop contract:** Audit and remove short-circuit-only self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) where exit rules are already disjoint, ensuring `candidates()` only returns genuine state-change alternatives.

**4. Epistemic Constraint (No Offline Lookahead)**

Decomposition remains strictly **online and epistemically bounded**: method preconditions and `Locator` queries read solely from `sprite.state` (`inventory`, `memory`, `slots`) and same-layer `vision.radius` perceptions.

##### Architectural Analysis I

Comparing Ontology's current cognitive stack against Classical Planning (STRIPS), GOAP, and HTN reveals three structural findings:

1. **Ontology Is Currently a Teleo-Reactive Policy Over a 1-Method Stack Decomposer:** `TransitionMechanics` senses live `Board` state each tick and selects the first matching edge without lookahead. While `Goal` loops resemble task lists, implicit traversal through `automata/intentions/main.yaml` cannot perform multi-step Goal decomposition because `TransitionMechanics` is prohibited from mutating `sprite.state.goal`.
2. **Cross-Goal Leakage Already Exists in `automata/intentions/main.yaml`:**
  * `mine` transitions to `build` while `sprite.goal.category == RESOURCE`, but `build` immediately aborts to `idle` unless `sprite.goal.category == PROPERTY`.
  * `barter` transitions to `threaten` while `sprite.goal.category == RESOURCE`, but `threaten` immediately aborts to `idle` unless `sprite.goal.category == TARGET`.
  * Because changing from "gather wood" to "build structure" or from "buy resource" to "rob merchant" changes the *target entity and Goal category*, these transitions belong to `GoalResolver` method decomposition rather than `TransitionMechanics`.
3. **1-Step Transition Scoring Alone Is Insufficient:** Returning the set of valid next Intentions from `TransitionExecutor` and applying decision criteria solves *tactical style branching* for a fixed Goal (e.g., choosing among `{hunt, mock, threaten}` for `Goals.TARGET`), but cannot decompose compound Goals into prerequisite subgoals. Splitting the upgrade cleanly across `GoalResolver` (multi-method HTN stack subsumption) and `TransitionExecutor` (multi-candidate Motivation-weighted selection) resolves both limitations without weakening Separation of Duties.

##### Architectural Analysis II

Empirical profiling via `cProfile` / `gprof2dot` (`world-01` UAT, 6,337 ticks, 6,059 frames, $N = 1$ Sprite) establishes the performance context for Phase 06.06:

1. **Exhaustive Outer Transition Evaluation Is Safe Within the Current Budget:** `TransitionMechanics.update` falls below the 1.0% node / 0.5% edge reporting threshold (under 0.5% total wall time). Because steady-state navigation ticks already evaluate all outgoing transitions to `False`, switching to `candidates()` adds marginal cost only on transition ticks (roughly $1.2\times\text{--}2.5\times$ on a sub-0.5% baseline).
2. **Scale-Sensitivity Requires Lightweight Guardrails:** Because `world-01` profiles $N = 1$ Sprite, linear $O(N)$ costs in `TransitionMechanics` and `CognitionMechanics` must be kept lean ahead of multi-agent worlds ($N \ge 20$). Preserving inner short-circuiting, skipping `candidates()` on goal-less `IDLE` ticks, reusing the `locals` dictionary, and enforcing $O(1)$ top-level `PREREQUISITE` guards ensure Phase 06.06 does not introduce a new bottleneck alongside `navigation:obstacles` (1.94% at $N = 1$) or `crafts` hitbox queries (3.43%).
3. **Engine Hotspots Outside Phase 06.06 Scope:** The dominant active CPU costs (`CollisionMechanics` 6.05%, `Screen.interface` 3.90%, `Screen._assemble` 3.55%, `fields.update` 2.40%, `navigation:obstacles` 1.94%) are independent caching/batching issues that should be tracked in a dedicated optimization pass rather than conflated with Phase 06.06.

##### Goals

###### Goal: Generalized Multi-Method Prerequisite Decomposition (`GoalResolver`)

Extend the declarative Goal schema (`app.models.configurations.automata.goals`) and `GoalEvaluator` so a Goal category can declare multiple named decomposition methods under `Outcomes.PREREQUISITE`, each binding a `Locator`, child `Goals` category, ISL preconditions, and `Motivations` affinity weights. Top-level `PREREQUISITE` conditions must remain $O(1)$ state checks so `Locator` scans execute strictly on unsatisfied compound Goals.

###### Goal: Online Rollback & Failed-Method Exclusion (`Perception` + `UnwindResponse`)

Generalize `Perception._stalled_doors` into parent-scoped method/asset failure tracking (`_failed_methods`, `_active_method`) so `LOST` child Goals unwind cleanly, exclude the failed method, and fall back to the next highest-ranked method before demoting the parent to `dormant = True`.

###### Goal: Multi-Candidate Transition Selection (`TransitionExecutor` + `TransitionMechanics`)

Add `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` while keeping `evaluate()` intact for single-path automata (`plot`, `season`) and preserving inner conjunction short-circuiting in `Backend.evaluate`. Filter candidates through `AnimationMap.action` and dispatch multi-candidate sets through `TacticalSelector` using `Psyche.motivation` weights with declaration-order tie-breaking, short-circuiting `TacticalSelector` whenever at most one admissible transition exists.

###### Goal: Clean Single-Goal Intention Topology & Self-Loop Audit (`automata/intentions/main.yaml`)

Normalize `src/data/configurations/automata/intentions/main.yaml` so every Intention loop strictly preserves its Goal category invariant, removes cross-category bridges (`mine` to `build`, `barter` to `threaten`), eliminates short-circuit-dependent self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) in favor of disjoint exit guards, and exposes Motivation-weighted competing loops where applicable (e.g., `idle` to `{hunt, threaten, mock}` for `Goals.TARGET`).

##### Tasks

**1. Task: Extend Automata Configuration & Executor Models**

*Objective*: Add typed `MethodConfiguration` / `MethodRule` support for `Outcomes.PREREQUISITE` and Motivation `weights` on `IntentionConfiguration` / `Transition`.

* [ ] Subtask: Add `Outcomes.PREREQUISITE` and new `Locators` keys (`RESOURCE`, `MERCHANT`, `RIVAL`) to `app.static.semantics`.
* [ ] Subtask: Define frozen `dataclass(slots=True)` `MethodConfiguration` (`key`, `locator`, `category`, `weights`, `conditions`) and add `methods: List[MethodConfiguration]` to `GoalConfiguration` in `src/app/models/configurations/automata/goals.py`.
* [ ] Subtask: Add `weights: Dict[Enumerated[Motivations], float]` to `IntentionConfiguration` in `src/app/models/configurations/automata/transitions.py`.
* [ ] Subtask: Update `OUTCOME_PRECEDENCE`, `GoalRule`, and `GoalTranslator.compile` in `src/app/services/automaton/executors/resolutions.py` to compile `MethodRule` tuples via the active `Backend` (`Compiler` / `Lambda`) with fail-fast validation.
* [ ] Subtask: Add `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` alongside short-circuiting `evaluate()` in `src/app/services/automaton/executors/transitions.py`, preserving inner conjunction short-circuiting and AST/Lambda backend parity.

**2. Task: Implement Generalized Stack Subsumption & Locators**

*Objective*: Enable `GoalResolver` to decompose compound Goals into prerequisite subgoals via pluggable `Locator` strategies and Motivation-weighted method ranking without per-tick scan overhead.

* [ ] Subtask: Implement `ResourceLocator` (nearest visible/remembered matching `AssetCategories.RESOURCES` on the current layer) and register it in `LocatorOperator.defaults()` in `src/app/game/logic/modules/cognition/goals/locators.py`.
* [ ] Subtask: Implement `MethodSelector` in `src/app/game/logic/modules/cognition/goals/` to score viable `(MethodRule, Asset)` candidates using `Psyche.motivation` weights, `AnimationMap` equipment admissibility, and distance tie-breaking.
* [ ] Subtask: Implement `PrerequisiteOutcome` in `src/app/game/logic/modules/cognition/goals/outcomes.py` and register it under `Outcomes.PREREQUISITE` in `OutcomeOperator.defaults()`, pushing the parent onto `memory.stack` on success and demoting via `Responses.STORE` when all methods fail.
* [ ] Subtask: Extend `ResolutionContext` in `src/app/game/logic/modules/cognition/goals/base.py` with `excluded_methods: FrozenSet[str]` and record selected method provenance for rollback tracking.

**3. Task: Implement Online Rollback & Method-Failure Tracking**

*Objective*: Prevent infinite decomposition loops by recording failed methods on `LOST` child Goals and allowing `CognitionMechanics` to fall back to alternate methods before marking a parent Goal dormant.

* [ ] Subtask: Add parent-scoped failed-method tracking (`mark_failed_method`, `failed_methods`, `clear_failed_methods`) and active subgoal provenance to `Perception` in `src/app/game/logic/modules/cognition/perception.py`.
* [ ] Subtask: Update `CognitionMechanics._resolve` and `_sync` in `src/app/game/logic/mechanics/intentional/cognition.py` to pass `excluded_methods` into `GoalResolver.resolve` and record method failures when a pushed child resolves `Outcomes.LOST`.
* [ ] Subtask: Update `UnwindResponse` (or add a retry-aware unwind policy) so unwound parent Goals remain eligible for immediate `Recall` if untried methods exist, and become `dormant = True` once all methods are exhausted.
* [ ] Subtask: Expose $O(1)$ domain predicates (e.g., `has_materials`) in `app.services.automaton.environ.Environ.functions` so `PREREQUISITE` conditions evaluate in ISL without Board scans.

**4. Task: Upgrade `TransitionMechanics` for Multi-Candidate Tactical Selection**

*Objective*: Evaluate all satisfied transitions, filter by equipment admissibility, and select among competing same-Goal loops using `Psyche.motivation` with minimal per-tick allocation overhead.

* [ ] Subtask: Implement `TacticalSelector` to select the highest-scoring admissible `Transition` using `sprite.state.psyche.motivation` with declaration-order tie-breaking.
* [ ] Subtask: Refactor `TransitionMechanics.update` in `src/app/game/logic/mechanics/intentional/transition.py` to query `self.executor.candidates(...)`, filter candidates through `AnimationMap.action(..., intention=t.next)`, skip `candidates()` on goal-less `IDLE` ticks, reuse the `locals` dict and per-layer `board.states(layer)` reference across the loop, and bypass `TacticalSelector` when at most one admissible transition exists.
* [ ] Subtask: Ensure rejecting an inadmissible high-priority transition falls through to remaining admissible candidates instead of stalling the Sprite in its current Intention.

**5. Task: Refactor Declarative Automata Configurations (`goals/main.yaml` & `intentions/main.yaml`)**

*Objective*: Align YAML matrices with strict single-Goal intention loops, exhaustive-evaluation safety, and multi-method prerequisite decomposition.

* [ ] Subtask: Remove cross-Goal category transitions (`mine` to `build`, `barter` to `threaten`) from `src/data/configurations/automata/intentions/main.yaml`.
* [ ] Subtask: Audit and remove short-circuit-dependent self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) in `src/data/configurations/automata/intentions/main.yaml`, verifying every `-> idle` exit condition is strictly disjoint from active loop continuation.
* [ ] Subtask: Add `idle` entrypoints for `mine` (`Goals.RESOURCE`) and `build` (`Goals.PROPERTY`), and add Motivation-weighted competing loops for `Goals.TARGET` (`idle` to `{hunt, threaten, mock}`).
* [ ] Subtask: Add `prerequisite` multi-method decomposition blocks (starting with `property` $\to$ `resource` / `subject`) to `src/data/configurations/automata/goals/main.yaml`.

**6. Task: End-to-End Verification, Profiling Regression Check & Documentation**

*Objective*: Validate multi-method decomposition, online backtracking, Motivation-weighted transition selection, and multi-sprite CPU impact using real dependency-tree `pytest` fixtures and `cProfile`.

* [ ] Subtask: Add unit and integration tests using shared `conftest.py` Board/Orchestrator fixtures covering: (a) `PROPERTY` pushing `RESOURCE` onto `memory.stack`, mining to `COMPLETE`, popping `PROPERTY`, and entering `build`; (b) stalling on method 1, unwinding, excluding method 1, and succeeding via method 2; (c) exhausting all methods and demoting the parent cleanly without oscillation.
* [ ] Subtask: Add tests verifying that two identical Sprites with different `Psyche.motivation` values (`CONQUEST` vs. `REBELLION`) select distinct admissible Intention loops from `idle` for the same `Goals.TARGET`, that missing weapon admissibility falls through to non-weapon candidates, and that removing self-loops produces no spurious `-> idle` exits.
* [ ] Subtask: Re-run `cProfile` / `gprof2dot` on `world-01` (and a multi-sprite stress fixture with $N \ge 10$ Sprites) to verify `TransitionMechanics.update` and `CognitionMechanics.update` remain well below frame-budget thresholds under exhaustive outer candidate evaluation.
* [ ] Subtask: Update `docs/04-intentions.md` and `docs/05-mechanics.md` to document `Outcomes.PREREQUISITE`, multi-method decomposition, failed-method rollback, and Motivation-weighted multi-transition selection.








------------






#### Refactor: Phase 06.06 - Goal Decomposition

**Overview**

Elevate Ontology's Sprite AI from a single-method reactive policy into a stratified two-layer deliberative architecture grounded in lifted HTN Task / Goal-sequence decomposition and Utility-scored finite-state selection—built directly atop Phase 06.05's subjective `Beliefs`, `OutcomeBelief`, and `BeliefDelta` foundation while strictly preserving epistemic boundedness and Separation of Duties.

At the **Goal layer** (`CognitionMechanics` / `GoalResolver`), generalize `memory.stack` subsumption beyond spatial `LAYERED` door traversal into a declarative, lifted multi-method online decomposition framework (`PREREQUISITE` outcomes supporting single- and multi-step Goal sequences $[g_1, \dots, g_m]$, belief-backed `Locator` operators, Motivation- and `OutcomeBelief`-weighted method selection, and Bottom-Up Learning credit assignment with non-stationary recovery). At the **Intention layer** (`TransitionMechanics` / `TransitionExecutor`), replace first-match transition short-circuiting with candidate-set evaluation over `(sprite, beliefs)` and Motivation-driven tactical selection across competing loops that satisfy the *same* active `Goal`, while removing cross-Goal category transitions (`mine -> build`, `barter -> threaten`) and short-circuit-dependent self-loops that violate Separation of Duties.

##### Specification

###### 1. Architectural Separation of Planning Concerns

| Planning Construct | Ontology Layer | Mechanism |
| --- | --- | --- |
| Compound Task | `CognitionMechanics` | Active `sprite.state.goal` with unmet preconditions ($B_s \not\models \Phi_{\text{pre}}$) |
| Lifted Decomposition Methods ($M$) | `GoalResolver` + `automata/goals/main.yaml` | Declarative `MethodConfiguration` entries under `Outcomes.PREREQUISITE` (and `Outcomes.LAYERED`), parameterized by semantic types (`Goals`, `AssetCategories`, `AssetInstances`, `Equipment`, `Relationships`) |
| Task Stack (`TasksToProcess`) | `SpriteState.memory.stack` | LIFO `PUSH` of parent and remaining sequence $[g_m, \dots, g_2]$ on decomposition; `Recall.remember()` pop on `COMPLETE`; `UNWIND` on `LOST` |
| Online Backtracking & Credit Assignment | `Beliefs.outcomes` + `BeliefReviser` + `ResolutionContext` | Decayed Beta `OutcomeBelief` records keyed by `(method_key, context_signature)` and per-instance reachability, separating tactical stalls from strategic schema failure |
| Leaf Primitive Execution | `TransitionMechanics` + `automata/intentions/main.yaml` | Single-Goal reactive Intention loop rooted at `idle`, evaluated strictly over `(sprite, beliefs)` |
| Tactical Style Selection | `TransitionExecutor` + `TacticalSelector` | Exhaustive outer candidate evaluation over competing same-Goal loops weighted by `Psyche.motivation` |

###### 2. Lifted Task Schemas, Outcome Precedence & Generalized Decomposition

Formally, a lifted decomposition method / Task $P = \langle \Phi_{\text{pre}}, \; [g_1, \dots, g_m], \; \Phi_{\text{post}} \rangle$ executes over a multi-tick horizon ($k \ge 1$) against subjective beliefs rather than total world-state equality:

$$B_s(t_0) \models \Phi_{\text{pre}}(P) \;\xrightarrow{\;P = [g_1, \dots, g_m]\;}\; B_s(t_0 + k) \models \Phi_{\text{post}}(P)$$

When $P$ is selected for a parent Goal $g_{\text{parent}}$, `PrerequisiteOutcome` pushes $g_{\text{parent}}$ followed by $[g_m, \dots, g_2]$ onto `sprite.state.memory.stack` and installs $g_1$ as `sprite.state.goal` (single-prerequisite methods are the $m = 1$ base case). `TransitionMechanics` remains completely unaware of Task structure, preserving strict Separation of Duties.

Extend `OUTCOME_PRECEDENCE` in `app.services.automaton.executors.resolutions`:

$$\text{COMPLETE} \succ \text{LAYERED} \succ \text{PREREQUISITE} \succ \text{LOST}$$

* `COMPLETE`: Objective satisfied; evicts active Goal (`TerminalOutcome`) and records positive outcome + observed `BeliefDelta` in `Beliefs.outcomes` so `Recall.remember` pops the next step or suspended parent from `memory.stack`.
* `LAYERED`: Cross-layer mismatch; retains specialized `DoorLocator` BFS routing over `sprite.state.beliefs.doors` (Phase 06.05), filtering doors by `beliefs.reliability(...) >= settings.OUTCOME_SUPPRESSION_THRESHOLD`.
* `PREREQUISITE`: Same-layer compound Goal missing material, inventory, equipment, or relational preconditions (e.g., `Goals.PROPERTY` lacking build materials in `inventory.pack`). Its top-level ISL guard must be an $O(1)$ state check (no Board scans) so satisfied Goals incur zero `Locator` overhead. When triggered, `PrerequisiteOutcome` evaluates candidate `MethodRule` entries, filters out suppressed/unlocatable/inadmissible methods, selects the highest-utility method via `MethodSelector` (`Psyche.motivation` weights modulated by `Beliefs.outcomes` reliability), pushes the parent (and tail steps if $m > 1$) onto `memory.stack`, and installs the located child `Goal`.
* `LOST`: Unreachable or stalled Goal; executes `UNWIND`, records decayed failure evidence in `Beliefs.outcomes` via `BeliefReviser.record_outcome(...)`, and allows the unwound parent to retry alternate non-suppressed methods before demoting to `dormant = True`.

###### 3. Belief-Conditioned Method Selection, BUL Credit Assignment & Non-Stationary Recovery

To prevent combinatorial explosion and permanent lockout in non-stationary worlds (where Plates toggle Gates, Seasons regrow Resources, and Characters move):

1. **Lifted, Lazy Expansion:** The Task Space is parameterized by semantic types (`Goals`, `AssetCategories`, `AssetInstances`, `Equipment`, `Relationships`) rather than grounded entity `name`s, and expanded lazily only when an active Goal's $O(1)$ `PREREQUISITE` guard fires.
2. **Reliability-Modulated Utility Scoring (`MethodSelector`):** Candidate `(MethodRule, EntityBelief)` pairs are scored by combining `Psyche.motivation` affinity weights with the method's decayed Beta reliability $\hat{p} = \text{beliefs.reliability}(\text{key})$ (from Phase 06.05's `Beliefs.outcomes`), equipment admissibility (`AnimationMap.action`), and squared distance tie-breaking. Methods whose reliability falls below `settings.OUTCOME_SUPPRESSION_THRESHOLD` are suppressed rather than permanently nulled.
3. **Bottom-Up Learning (BUL) Credit Assignment:** When a pushed subgoal resolves `LOST` due to a transient navigation stall (`sprite.state.trajectory.stalled`), failure evidence is attributed first to the **instance-level reachability key** (e.g., a blocked specific resource node) rather than immediately penalizing the **lifted method schema**; strategic schema reliability is decremented only when subgoal failure persists across available instances or fails its postcondition $\Phi_{\text{post}}$ (`effect_delta` mismatch).
4. **Automatic Non-Stationary Recovery:** Suppressed methods and blocked instances automatically regain eligibility as `OutcomeBelief.last_tick` decays under `OUTCOME_DECAY_RATE`, or immediately when `Perception` emits a fresh positive `BeliefDelta` affecting the obstructing entity or resource class.
5. **Bounded Macro-Task Discipline:** Any future compilation of recurring successful Goal traces into reusable macro-Tasks is gated by Minimum Description Length (MDL) compression gain and counterfactual necessity so the Task Space remains compact and auditable.

###### 4. Multi-Candidate Transition Evaluation & Performance Guardrails

* **Preserve inner short-circuiting:** `Backend.evaluate(conditions, locals)` continues to short-circuit on the first falsy conjunct (mandatory for ISL null-safety and fast category rejection).
* **Exhaustive outer collection (`candidates`) scoped to `TransitionMechanics`:**
  * `TransitionExecutor.evaluate(...)` remains short-circuited for single-path automata (`PlotMechanics`, `SeasonMechanics`).
  * `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` evaluates all outgoing transitions from `current_state` and returns every satisfied `Transition`.
* **In `TransitionMechanics.update`:**
  1. **Idle-no-goal fast path:** If `current_state == Intentions.IDLE and sprite.state.goal is None`, skip `candidates()` entirely (zero `eval()`/lambda calls for idle unengaged sprites).
  2. **Reuse `locals` dict per tick:** Mutate `'sprite'` and `'beliefs'` keys in a single pre-allocated dict across the sprite loop instead of constructing a fresh dict per sprite per tick (zero `board.characters()` or `board.states(layer)` calls, preserving Phase 06.05's epistemic boundary).
  3. **Zero-allocation fast path on singleton matches:** Filter candidates via `AnimationMap.action(..., intention=t.next)` (deduplicating identical `t.next` targets where multiple exit rules point to `idle`); bypass `TacticalSelector` whenever `len(admissible) <= 1`.
  4. **Explicit self-loop & exit-rule contract:** Audit and remove short-circuit-only self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) where exit rules are already disjoint, and consolidate `speak -> idle`'s four separate `-> idle` entries so `candidates()` only returns genuine, non-redundant state-change alternatives.

###### 5. Epistemic Constraint (No Offline Lookahead)

Decomposition remains strictly **online and epistemically bounded**: `GoalResolver`, `LocatorOperator`, `MethodSelector`, and `TransitionMechanics` operate exclusively over `(sprite.state, sprite.state.beliefs)` — zero direct `Board` scans (`board.instances`, `board.characters`, `board.states`) and zero offline world-model simulation.

##### Architectural Analysis I

Comparing Ontology's current cognitive stack against Classical Planning (STRIPS), GOAP, and HTN reveals four structural findings:

1. **Ontology Is Currently a Teleo-Reactive Policy Over a 1-Method Stack Decomposer:** `TransitionMechanics` senses state each tick and selects the first matching edge without lookahead. While `Goal` loops resemble task lists, implicit traversal through `automata/intentions/main.yaml` cannot perform multi-step Goal decomposition because `TransitionMechanics` is prohibited from mutating `sprite.state.goal`.
2. **Cross-Goal Leakage & Redundant Exit Rules Exist in `automata/intentions/main.yaml`:**
   * `mine -> build` fires while `sprite.goal.category == RESOURCE`, but `build` immediately aborts to `idle` unless `sprite.goal.category == PROPERTY`.
   * `barter -> threaten` fires while `sprite.goal.category == RESOURCE`, but `threaten` immediately aborts to `idle` unless `sprite.goal.category == TARGET`.
   * `speak` declares four separate `-> idle` transitions; under `candidates()`, multiple satisfied exit rules would emit duplicate `Transition(next='idle')` candidates unless consolidated into a single disjunctive `-> idle` rule or deduplicated by `next`.
   * Because changing from "gather wood" to "build structure" or from "buy resource" to "rob merchant" changes the *target entity and Goal category*, these transitions belong to `GoalResolver` method decomposition rather than `TransitionMechanics`.
3. **1-Step Transition Scoring Alone Is Insufficient:** Returning the set of valid next Intentions from `TransitionExecutor` and applying decision criteria solves *tactical style branching* for a fixed Goal (e.g., choosing among `{hunt, threaten, mock}` for `Goals.TARGET`), but cannot decompose compound Goals into prerequisite subgoals. Splitting the upgrade cleanly across `GoalResolver` (multi-method HTN stack subsumption) and `TransitionExecutor` (multi-candidate Motivation-weighted selection) resolves both limitations without weakening Separation of Duties.
4. **Continuity with Phase 06.05 (`Beliefs` & `OutcomeBelief`):**
   * Re-introducing unserialized side-channel failure dicts (`_failed_methods`, `_active_method`) on `Perception` would duplicate Phase 06.05's `Beliefs.outcomes` and break `Board.serialize` persistence.
   * Routing all `Locator` strategies (`DoorLocator`, `ResourceLocator`, `MerchantLocator`, `RivalLocator`) over `sprite.state.beliefs` and recording method/instance failures in `sprite.state.beliefs.outcomes` keeps the entire cognitive stack epistemically isolated, serializable, and capable of non-stationary recovery.

##### Architectural Analysis II

Empirical profiling via `cProfile` / `gprof2dot` (`world-01` UAT, 6,337 ticks, 6,059 frames, $N = 1$ Sprite) establishes the performance context for Phase 06.06:

1. **Exhaustive Outer Transition Evaluation Is Safe Within the Current Budget:** `TransitionMechanics.update` falls below the 1.0% node / 0.5% edge reporting threshold (under 0.5% total wall time). Because steady-state navigation ticks already evaluate all outgoing transitions to `False`, switching to `candidates()` adds marginal cost only on transition ticks (roughly $1.2\times\text{--}2.5\times$ on a sub-0.5% baseline).
2. **Scale-Sensitivity Requires Lightweight Guardrails:** Because `world-01` profiles $N = 1$ Sprite, linear $O(N)$ costs in `TransitionMechanics` and `CognitionMechanics` must be kept lean ahead of multi-agent worlds ($N \ge 20$). Preserving inner short-circuiting, skipping `candidates()` on goal-less `IDLE` ticks, reusing the `{'sprite': ..., 'beliefs': ...}` dictionary, and enforcing $O(1)$ top-level `PREREQUISITE` guards ensure Phase 06.06 does not introduce a new bottleneck alongside `navigation:obstacles` (1.94% at $N = 1$) or `crafts` hitbox queries (3.43%).
3. **Engine Hotspots Outside Phase 06.06 Scope:** The dominant active CPU costs (`CollisionMechanics` 6.05%, `Screen.interface` 3.90%, `Screen._assemble` 3.55%, `fields.update` 2.40%, `navigation:obstacles` 1.94%) are independent caching/batching issues that should be tracked in a dedicated optimization pass rather than conflated with Phase 06.06.

##### Goals

###### Goal: Generalized Lifted Multi-Method Decomposition (`GoalResolver`)

Extend the declarative Goal schema (`app.models.configurations.automata.goals`) and `GoalEvaluator` so a Goal category can declare multiple named lifted decomposition methods under `Outcomes.PREREQUISITE`, each binding one or more ordered child step templates (`locator`, child `Goals` category), ISL preconditions, postcondition delta tags, and `Motivations` affinity weights. Top-level `PREREQUISITE` conditions must remain $O(1)$ state checks so `Locator` queries over `Beliefs` execute strictly on unsatisfied compound Goals.

###### Goal: Belief-Backed Rollback, BUL Credit Assignment & Non-Stationary Recovery (`Beliefs.outcomes` + `UnwindResponse`)

Build method-failure exclusion and online backtracking directly on Phase 06.05's serialized `Beliefs.outcomes` (`OutcomeBelief` + `BeliefDelta`), separating tactical instance stalls from strategic method-schema failures via Bottom-Up Learning credit assignment so `LOST` child Goals unwind cleanly, fall back to the next highest-utility non-suppressed method, and recover eligibility automatically upon decay or world change without permanent nulling.

###### Goal: Multi-Candidate Transition Selection (`TransitionExecutor` + `TransitionMechanics`)

Add `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` while keeping `evaluate()` intact for single-path automata (`plot`, `season`) and preserving inner conjunction short-circuiting in `Backend.evaluate`. Filter candidates through `AnimationMap.action` over the reused `(sprite, beliefs)` locals dict and dispatch multi-candidate sets through `TacticalSelector` using `Psyche.motivation` weights with declaration-order tie-breaking, bypassing `TacticalSelector` whenever at most one admissible transition exists.

###### Goal: Clean Single-Goal Intention Topology & Self-Loop Audit (`automata/intentions/main.yaml`)

Normalize `src/data/configurations/automata/intentions/main.yaml` so every Intention loop strictly preserves its Goal category invariant, removes cross-category bridges (`mine -> build`, `barter -> threaten`), eliminates short-circuit-dependent self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) and redundant `speak -> idle` exit rules in favor of disjoint exit guards, and exposes Motivation-weighted competing loops where applicable (e.g., `idle` to `{hunt, threaten, mock}` for `Goals.TARGET`).

##### Tasks

**1. Task: Extend Automata Configuration & Executor Models**

*Objective*: Add typed lifted `MethodConfiguration` / `MethodRule` support (supporting single- and multi-step Goal sequences) for `Outcomes.PREREQUISITE` and Motivation `weights` on `IntentionConfiguration` / `Transition`.

* [ ] Subtask: Add `Outcomes.PREREQUISITE` and new `Locators` keys (`RESOURCE`, `MERCHANT`, `RIVAL`) to `app.static.semantics.intentions` (re-exported via `app.static.semantics`).
* [ ] Subtask: Define frozen `@dataclass(slots=True)` `MethodStepConfiguration` (`locator`, `category`) and `MethodConfiguration` (`key`, `steps`, `weights`, `conditions`, `postconditions`) and add `methods: List[MethodConfiguration] = field(default_factory=list)` to `GoalConfiguration` in `src/app/models/configurations/automata/goals.py`.
* [ ] Subtask: Add `weights: Dict[Enumerated[Motivations], float] = field(default_factory=dict)` to `IntentionConfiguration` in `src/app/models/configurations/automata/transitions.py` and propagate `weights` onto compiled `Transition` records in `src/app/services/automaton/executors/transitions.py`.
* [ ] Subtask: Update `OUTCOME_PRECEDENCE`, `GoalRule`, and `GoalTranslator.compile` in `src/app/services/automaton/executors/resolutions.py` to compile `MethodRule` tuples via the active `Backend` (`Compiler` / `Lambda`) with fail-fast validation.
* [ ] Subtask: Add `TransitionExecutor.candidates(current_state, locals) -> List[Transition]` alongside short-circuiting `evaluate()` in `src/app/services/automaton/executors/transitions.py`, preserving inner conjunction short-circuiting and AST/Lambda backend parity.

**2. Task: Implement Belief-Backed Locators, `MethodSelector` & Generalized Stack Subsumption**

*Objective*: Enable `GoalResolver` to decompose compound Goals into prerequisite Goal sequences strictly over `sprite.state.beliefs` via pluggable `Locator` strategies and Motivation + `OutcomeBelief` utility ranking without `Board` scans.

* [ ] Subtask: Refactor `Locator.locate` (`cognition/goals/base.py`) to operate strictly over `(sprite, beliefs)` (returning matching `EntityBelief` records rather than raw `Board` `Asset`s), implement `ResourceLocator` (nearest same-layer `AssetBelief` of `AssetCategories.RESOURCES` with `exists == True` and reliability $\ge$ `OUTCOME_SUPPRESSION_THRESHOLD`), and register it in `LocatorOperator.defaults()` in `src/app/game/logic/modules/cognition/goals/locators.py`.
* [ ] Subtask: Implement `MethodSelector` in `src/app/game/logic/modules/cognition/goals/` to score viable `(MethodRule, EntityBelief)` candidates using `Psyche.motivation` weights modulated by `sprite.state.beliefs.reliability(method_key)`, `AnimationMap` equipment admissibility, and squared-distance tie-breaking—filtering out methods suppressed below `OUTCOME_SUPPRESSION_THRESHOLD`.
* [ ] Subtask: Implement `PrerequisiteOutcome` in `src/app/game/logic/modules/cognition/goals/outcomes.py` and register it under `Outcomes.PREREQUISITE` in `OutcomeOperator.defaults()`, pushing the parent (and tail steps $[g_m, \dots, g_2]$ when $m > 1$) onto `memory.stack`, installing $g_1$ with active method provenance, and demoting via `Responses.STORE` when all methods are suppressed or unlocatable.
* [ ] Subtask: Extend `ResolutionContext` in `src/app/game/logic/modules/cognition/goals/base.py` with active method/task provenance metadata (`active_method`, `active_step`) so `GoalResolver` and `BeliefReviser` can attribute terminal outcomes cleanly.

**3. Task: Implement BUL Credit Assignment, Rollback & Non-Stationary Recovery**

*Objective*: Prevent infinite decomposition loops by recording decayed failure evidence in `Beliefs.outcomes` on `LOST` child Goals, separating tactical navigation stalls from strategic method-schema failure, and allowing `CognitionMechanics` to fall back to alternate methods before marking a parent Goal dormant.

* [ ] Subtask: Extend `Goal` (`src/app/models/state/assets/sheets.py`) or `Memory` with lightweight optional provenance (`method_key: Optional[str] = None`) so pushed subgoals carry their originating method key across ticks and `Board.serialize` without unserialized side-channel dicts on `Perception`.
* [ ] Subtask: Update `CognitionMechanics._resolve` and `_sync` (`src/app/game/logic/mechanics/intentional/cognition.py`) to attribute `LOST` outcomes via `BeliefReviser.record_outcome(...)` using Bottom-Up Learning credit assignment: attribute `trajectory.stalled` to the per-instance reachability `OutcomeBelief` first, and decrement the lifted `method_key` `OutcomeBelief` when no viable instance remains or when a completed subgoal fails its `postconditions` delta check.
* [ ] Subtask: Update `UnwindResponse` (or add a retry-aware unwind policy in `cognition/goals/responses.py`) so unwound parent Goals remain non-dormant for immediate `Recall` while at least one non-suppressed candidate method remains in `Beliefs.outcomes`, and transition to `dormant = True` once all methods are suppressed (waking automatically on decay or fresh `BeliefDelta`).
* [ ] Subtask: Expose $O(1)$ domain predicates (e.g., `has_materials(sprite, recipe_or_requirements)`) in `app.services.automaton.environ.Environ.functions` so `PREREQUISITE` top-level guards evaluate in ISL without `Board` scans.

**4. Task: Upgrade `TransitionMechanics` for Multi-Candidate Tactical Selection**

*Objective*: Evaluate all satisfied transitions over `(sprite, beliefs)`, filter by equipment admissibility, and select among competing same-Goal loops using `Psyche.motivation` with minimal per-tick allocation overhead.

* [ ] Subtask: Implement `TacticalSelector` to select the highest-scoring admissible `Transition` using `sprite.state.psyche.motivation` weights with declaration-order tie-breaking.
* [ ] Subtask: Refactor `TransitionMechanics.update` (`src/app/game/logic/mechanics/intentional/transition.py`) to query `self.executor.candidates(...)`, filter candidates through `AnimationMap.action(..., intention=t.next)` (deduplicating identical `t.next` targets), skip `candidates()` on goal-less `IDLE` ticks, reuse a single `{'sprite': ..., 'beliefs': ...}` locals dict across the sprite loop, and bypass `TacticalSelector` when at most one admissible transition exists.
* [ ] Subtask: Ensure rejecting an inadmissible high-priority transition falls through to remaining admissible candidates instead of stalling the Sprite in its current Intention.

**5. Task: Refactor Declarative Automata Configurations (`goals/main.yaml` & `intentions/main.yaml`)**

*Objective*: Align YAML matrices with strict single-Goal intention loops, exhaustive-evaluation safety, and lifted multi-method prerequisite decomposition over `Beliefs`.

* [ ] Subtask: Remove cross-Goal category transitions (`mine -> build`, `barter -> threaten`) from `src/data/configurations/automata/intentions/main.yaml`.
* [ ] Subtask: Audit and remove short-circuit-dependent self-loops (`attack -> attack`, `escape -> escape`, `mine -> mine`) and consolidate `speak`'s four separate `-> idle` rules in `src/data/configurations/automata/intentions/main.yaml`, verifying every `-> idle` exit condition is strictly disjoint from active loop continuation.
* [ ] Subtask: Add `idle` entrypoints for `mine` (`Goals.RESOURCE`) and `build` (`Goals.PROPERTY`), and add Motivation-weighted competing loops for `Goals.TARGET` (`idle` to `{hunt, threaten, mock}`).
* [ ] Subtask: Add `prerequisite` multi-method decomposition blocks (starting with `property` $\to$ `resource` / `subject`) to `src/data/configurations/automata/goals/main.yaml` using $O(1)$ guards over `(sprite, beliefs)`.

**6. Task: End-to-End Verification, Profiling Regression Check & Documentation**

*Objective*: Validate lifted multi-method decomposition, BUL credit assignment and non-stationary recovery, Motivation-weighted transition selection, and multi-sprite CPU impact using real dependency-tree `pytest` fixtures and `cProfile`.

* [!: Dependent on User Acceptance Tests] Subtask: Add unit and integration tests using shared `conftest.py` Board/Orchestrator fixtures covering: (a) `PROPERTY` pushing `RESOURCE` onto `memory.stack`, mining to `COMPLETE`, popping `PROPERTY`, and entering `build`; (b) stalling on method 1's resource node, recording instance vs. method `OutcomeBelief` evidence, unwinding, and succeeding via method 2; (c) exhausting all methods, demoting the parent cleanly without oscillation, and recovering eligibility after decay or a fresh positive `BeliefDelta`.
* [!: Dependent on User Acceptance Tests] Subtask: Add tests verifying that two identical Sprites with different `Psyche.motivation` values (`CONQUEST` vs. `REBELLION`) select distinct admissible Intention loops from `idle` for the same `Goals.TARGET`, that missing weapon admissibility falls through to non-weapon candidates, and that removing self-loops and consolidating `speak -> idle` produces no spurious `-> idle` exits.
* [!: Dependent on User Acceptance Tests] Subtask: Re-run `cProfile` / `gprof2dot` on `world-01` (and a multi-sprite stress fixture with $N \ge 10$ Sprites) to verify `TransitionMechanics.update` and `CognitionMechanics.update` remain well below frame-budget thresholds under exhaustive outer candidate evaluation.
* [ ] Subtask: Update `docs/04-intentions.md`, `docs/05-mechanics.md`, and `docs/11-emergence.md` to document `Beliefs`, `Outcomes.PREREQUISITE`, lifted multi-method decomposition, `OutcomeBelief`-backed rollback, and Motivation-weighted multi-transition selection.