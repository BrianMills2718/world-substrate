---
description: ODD-style model of the World Substrate software system, its entities, processes and enforced rules.
---

# World Substrate as a software system: an ODD-style model

Status: implemented-system description at commit `d18ead6` (2026-10-06); the any-scenario pipeline, information items and linked process participants added at `2e409ab` (2026-10-08); people worlds on the live path, the group-decision family, task tracking, live residents, readout and share links added at `6a8e37e` (2026-10-24, section 11). It describes what the code does, not target architecture. Machine-readable twin: [world_substrate_model.toml](world_substrate_model.toml), checked against the code by `tests/test_system_model.py`. What each view shows of this model: [VIEW_COVERAGE.md](VIEW_COVERAGE.md).

**Two levels, kept apart.** World Substrate *hosts* world models: Kitchen, Orchard, Repair Bay, Waltzman, each with its own entities, rules and outcomes. This document is **not** about any of those worlds. It models the *software system that holds them*: what it stores (worlds, rule proposals, approvals, runs, logs), the processes that change what it stores, and the records each process writes. A "rule" below is a stored object the system compiles and enforces; what a particular rule means inside a particular world is out of scope.

The format follows ODD (Overview, Design concepts, Details), the standard protocol for describing agent-based models, applied here to the system rather than to a simulated world.

## 1. Purpose and the questions the system answers

**Purpose.** Let a person describe a small world in plain words, get a proposed set of executable rules, check and approve them, and then watch a fresh simulation in which only those approved rules decide what happens, with a recorded reason for every outcome. Decision 006 narrows the product to this **governed-rules layer**: rules as data -> compiler-derived authority -> explicit human approval -> atomic commit or refusal with recorded cause, plus the authoring and review path that produces those rules.

Questions the system is built to answer, for a person or an investigating agent:

1. What exists in this world, and what may each actor try? (bundle, offered actions)
2. Exactly which rules will run, what may each one read and write, and what limits does it carry? (causal review)
3. Did a person approve these rules before they ran? (approval gate)
4. For any attempt: was it allowed or refused, and which check decided it? (engine event status and checks)
5. What changed in the world, and what changed by itself (processes) rather than by an actor? (event changes, `world_changes`)
6. Which exact law ran? (frozen mechanic profile id, world fingerprint)
7. What happened in a visitor's session, what did it cost, and what failed? (run log, budget ledger)
8. What changes if one parameter changes? (native-coordination comparison)
9. For a scenario described in plain words (any-scenario pipeline): what conceptual model was written, which checks failed and which repairs were kept, what each resident believed, attempted and expected, and which rules were written mid-run? (`model.json`, `checks.json`, `attempts.jsonl`, `summary.json`)
10. Which kinds of things can a world represent at all, and which path can produce each? (section 4.1)

The 2026-11-13 world workspace adds a private owner catalog outside canonical simulation state: saved definitions, logical runs and complete end-round checkpoints. Continue hydrates exact actor/material/authority state on the server; branches link an unchanged parent prefix. Scene reads bridge retained authored data into the existing composed renderer, with illustrative geometry. Replay-only historical records never acquire invented actor memories. Natural-language fork interventions and configuring saved starting conditions remain future features ([product scope](../../PRODUCT.md)).

## 2. Expected observable patterns (if the system works)

Each pattern is something a check or a person could observe. VIEW_COVERAGE.md records where a view breaks one.

| # | Pattern | Where it is observable |
| --- | --- | --- |
| P1 | Every submitted attempt produces exactly one Engine event and one command; commands replay to identical statuses. | `World.events`, `World.commands`, `Engine.replay_commands` (`src/world_substrate/engine.py:879`) |
| P2 | A refused attempt leaves `hash_before == hash_after` and the revision unchanged. | event `changes` empty; `hash_*` (`engine.py:529-580`) |
| P3 | `revision` rises by exactly one per committed event; `tick` rises by one per round. | `engine.py:667`, `:842`, `advance` |
| P4 | No `/run` or `/compare-native-coordination` executes without `approved: true`; every `/run` recompiles the causal model before any policy or model call. | HTTP 409 (`scripts/world_builder_service.py:2473-2475`); compile at `:2480-2482` |
| P5 | Causal-model action kinds equal the bundle's action kinds, exactly. | `src/world_substrate/action_authoring.py:383-391` |
| P6 | A continued round uses the same law: world identity and rule versions match. | `scripts/run_authored_world.py:545-552` |
| P7 | Every logged request leaves one run-log line; LLM spend never exceeds the day's cap. | `runs_<date>.jsonl`; budget ledger (`world_builder_service.py:183-220`) |
| P8 | Presentation never writes canonical state; two renders of the same projection give the same logical frames. | `living_scene.py` frame builder; renderers read-only |
| P9 | Counts a view prints equal counts of the model element they name (allowed = accepted events; refused = refused attempts). | home outcome line (refused = submitted attempts that did not go through; held back by the rules counted separately; fixed 2026-10-06, see G2) |

## 3. Boundary

**Context (C4 level 1).** The rules each process enforces, with their owner files and tests, are in [trace.yaml](trace.yaml).

```mermaid
C4Context
  title World Substrate system context
  Person(author, "World author", "Describes a world, reviews and approves its rules, watches runs")
  System(ws, "World Substrate", "Compiler, approval gate, Engine, World Builder service, projections")
  System_Ext(llm, "LLM providers", "Reached only through llm_client; proposals and move choices")
  System_Ext(runtimes, "Concordia / Mesa / PDDL", "Resident cognition, grids and sweeps, plan validation")
  System_Ext(host, "Cloudflare + personal VPS", "Serve the pages and the API")
  Rel(author, ws, "Describes, approves, inspects")
  Rel(ws, llm, "Requests proposals and choices")
  Rel(runtimes, ws, "Submit intents; read observations")
  Rel(host, ws, "Hosts")
```

**Containers (C4 level 2).**

```mermaid
C4Container
  title World Substrate containers
  Person(author, "World author")
  Container(builder, "World Builder service", "scripts/world_builder_service.py", "Approval gate, budget ledger, run log")
  Container(compiler, "Authoring compiler", "src/world_substrate/action_authoring.py", "Proposal to rules with derived authority")
  Container(installer, "Installer and run loop", "scripts/run_authored_world.py + profile.py", "Freezes the approved profile, runs residents")
  Container(engine, "Engine", "src/world_substrate/engine.py", "Atomic commit or refusal, write scopes, events")
  Container(projection, "Projections", "projection.py, information.py", "Live view and observer visibility from canonical state")
  Rel(author, builder, "HTTP")
  Rel(builder, compiler, "Compile and review")
  Rel(builder, installer, "Run approved mechanics")
  Rel(installer, engine, "Submit envelopes, tick processes")
  Rel(engine, projection, "Snapshot and event deltas")
```

**Inside World Substrate** (Decision 006):

- Authoring structure: description, dialogue helper, authoring bundle, native-coordination draft.
- Rule proposals as data (`world-substrate-causal-model/v0`), the local compiler, the installer and the frozen mechanic profile.
- The approval gate.
- The Engine: one canonical world per run, atomic commit or refusal, declared write scopes enforced, read scopes recorded, causal events.
- The run loop that offers actions, takes one choice per actor per round and advances processes; the read-only projections and existing renderers; the World Builder pages and API; run log and budget ledger.
- Information items and their per-recipient delivery (`src/world_substrate/information.py`), applied by `Engine.observe` to every world.
- The describe-any-scenario pipeline spike (`spikes/any-scenario-2026-10/`, [Decision 007](../decisions/007-any-scenario-path.md)): offline scripts that reuse the World Builder generators, compiler and Engine. Most of it is offline, but since the people-world path (section 11) the live World Builder imports two of its modules, `compile_spec` and `spec_pipeline` (`scripts/people_world.py:76-77`). Its residents run on Concordia (`gdm-concordia==2.4.0`), which is outside.

**Outside** (hosted on commodity runtimes, or simply not ours):

- LLM providers, reached only through the shared `llm_client` (proposal and move selection only, never state).
- Any new engine, scheduler, renderer or resident-cognition capability: Decision 006 routes those to Concordia (LLM residents), Mesa (grids, sweeps) or a PDDL export (validation). Existing native pieces (integer-tick loop, Living Scene renderer, replay) are maintained, not extended.
- Hosting: Cloudflare serves the pages; the personal VPS runs the API.
- Donor systems (Cybernetic Influence, the `/waltzman/` donor surface) and consumers (agent_ecology3 pins this repo for its Living view).
- What any hosted world *means*: whether its rules are true of the real world (root `AGENTS.md`, causal claim boundary).

## 4. Entities and their state

Full field lists with sources are in the model file's `[[entities]]`. In plain words:

| Entity | What it is | State that matters |
| --- | --- | --- |
| Description | the words a person writes | text, world kind (task / ongoing / open, `scripts/world_builder_service.py:113`), about people or things (`scripts/people_world.py:81`) |
| AuthoringBundle | what exists: world, components, entities, action signatures, presentation | represented structure only, no law |
| CausalModel | proposed law: one mechanic per action kind, up to 6 processes, optional finish line | checks, effects, selectors, terminal |
| CausalReview | what the compiler says that law may touch | derived reads, writes, limits, tests |
| MechanicProfile | the installed, validated set of rules for one run | packages, findings, frozen id |
| Approval | a person's yes | a boolean in page state and in the request; not stored as a record |
| World | the one canonical world during a run | identity, tick, revision, entities, commands, events |
| Entity | a thing or actor inside a World | typed components, location, last cause event |
| Snapshot | a copy of a World's material state | no commands, no events |
| Run | one execution: the contested-run trace | profile id, summary, per-round transcript, final snapshot |
| LiveProjection | initial snapshot + canonical events for one branch | replay-checked final state and hash |
| SceneProfile / LivingSceneFrame | presentation declaration and the frames computed from it | zones, anchors, event visuals; per-boundary views |
| Comparison | a native-coordination what-if | baseline, one changed parameter, comparison run |
| Draft | native-coordination one-shot draft and its review | bounded intent review |
| RunLogEntry | one line per logged request | who, what, result summary, cost, errors |
| BudgetLedger | spent and reserved LLM dollars today | fails closed when unreadable |
| Job | an in-memory background request | lost on restart |
| InformationItem | a represented piece of information (`information` component) | content, source, channel, visibility, active |
| Delivery | one item's delivery to one recipient (`delivery` component) | info id, recipient, status, delivered tick |
| OddModel | the pipeline's conceptual model of a scenario (ODD) | entities with quantitative state, per-tick processes, decisions, sensing, stocks, assumptions |
| ScenarioModel | `model.json`: what the modeling step decided | scenario text, ODD, stock map, repairs, final check counts, not-modeled list, trace ids |
| SensingMap | `sensing.json`: per actor, the fields it can observe | enforced by the run script, not the Engine |
| StockFlows | `flows.json`: every numeric field with the rules that raise, lower or set it | derived, no LLM |
| CheckReport | `checks.json`: layer-1 checks by simulation | findings (blocking / advisory) per check |
| RuleChange | 1-3 rule changes an LLM proposes, compiled before use | repair rounds (kept or reverted), mid-run rules or rulings |
| Resident | one Concordia LLM agent per actor | last 6 observations, scenario briefing; in memory only |
| Attempt | one resident decision (`attempts.jsonl` row) | belief, cited observations, decision, expected and observed effect, what was performed |
| ScenarioRun | one pipeline run folder | events, attempts, ticks, final view, summary, after-run rules |

`CausalModel` processes may also name **linked participants** (`DeclaredProcess.participants`, `src/world_substrate/action_authoring.py:264`, PR #136): extra entities resolved from the matching entity `it` by a link (`owner_of_it`, `owned_by_it`, `co_located`, or `ref:<component>.<field>`; `PROCESS_LINKS`, `:669`), so one process event can change `it` and the linked entities together (a driver moving with the vehicle). Each combination of linked entities is one binding (`_link_bindings`, `:733`); if any link resolves to nothing, the process does not apply to that `it`. Link reads are derived like any other read (`_link_reads`, `:696`).

### 4.1 Kinds of things a world can represent, and which path can produce each

The any-scenario column below describes the older ODD-outline path. For the later scenario-spec path and the live people-world path, use sections 10 and 11: they add profiles, information items and scheduled moments. Do not read this earlier comparison as a capability inventory of all current authoring routes.

The machine-readable twin is `[[world_kinds]]` in the model file (the test checks every row gives every path). "Fixed template" means the path only fills a fixed shape.

| Kind | World Builder generators | Native-coordination draft | Any-scenario pipeline | Hand-authored reference worlds |
| --- | --- | --- | --- | --- |
| Entity with typed components | yes (bundle `components`, `scripts/scaffold_world.py:56`) | fixed template | yes (same bundle generator) | yes (`register_component`, e.g. `reference_worlds/waltzman/components.py:58`) |
| Action (checks + effects) | yes | fixed template (`examples/native_coordination/coordination-causal-v0.json`, 4 mechanics) | yes | yes (Python mechanics) |
| Process (the world changes by itself) | yes | no (the fixed causal model has 0 processes) | yes | yes (Python processes, e.g. `reference_worlds/workshop/probe.py:39`) |
| Process with linked participants | yes (offered in the process schema, `scripts/generate_causal_model.py:266`) | no | yes (evidence `evidence/linked/`) | no (Python mechanics write what they like; the declared form is not used) |
| Relationship, as an `entity_ref` field or `owner_ref` | yes (`scripts/generate_world_bundle.py:53`, `:56`) | fixed template | yes | yes |
| Information item + per-recipient delivery | no | fixed template (`scripts/native_coordination_authoring.py:91`, `:519`) | no | yes (Waltzman, `reference_worlds/waltzman/mechanics.py:198`) |
| Per-actor sensing map (field-level observation filter) | no | no | yes (`sensing.json`, applied in `run_scenario.py`) | no |
| Person with a behavioral profile | no | no | no | no |
| Scheduled moment | no | no | no | no |

So a world the any-scenario pipeline generates contains **only entities with components, plus actions and processes** (and a terminal): its actors are entities with the `actor` category and world-local components (for example Waltzman's `governance_participant`), and its residents are briefed with the scenario text alone. There is **no person-with-profile kind and no information-item kind** in it: neither generator mentions information items, and no pipeline file uses `information.py`. `information.py` provides information items to worlds that are written by hand (Waltzman) or filled from the fixed native-coordination template. Whatever path built a world, `Engine.observe` shows an actor only entities at its own location (or itself), and among those hides an `information` entity until it is delivered to that actor or public, and a `delivery` entity from everyone but its recipient and the item's source (`engine.py:235-262`, `information.py:57-102`).

### 4.2 Comparison with donor schemas

Cybernetic Influence v3's world schema, `GeneralSimulationProposalV1` (`cybernetic_influence_v3/src/cybernetic_influence/general_simulation/authoring_models.py:284`, read at `16b1791`), against what World Substrate holds:

| Donor kind | Donor field | World Substrate | Where |
| --- | --- | --- | --- |
| People with behavioral profiles (values, goals, beliefs, decision tendencies, social perceptions, current state, capabilities, limitations; plus position, disposition, memories) | `people: GeneralPersonDraft` (`:38`, profile `:25`) | **Lacks.** An actor is an entity with the `actor` category and components; pipeline residents get the scenario text as their only briefing (`run_scenario.py:119-129`); Waltzman's `ResidentState` is role + organization (`reference_worlds/waltzman/components.py:11`). | — |
| World records with public and hidden state and an actor visibility list | `world_records` (`:52`) | **Partly.** Entities with components are the records, but there is no per-field hidden state and no visibility list. Visibility is co-location (`Engine.observe`), information delivery, and in the pipeline a per-actor field list enforced by the run script. | `engine.py:235`, `information.py:95`, `run_scenario.py:210-211` |
| Information representations with recipients and hidden provenance | `information_extension.representations` (`:113`) | **Has, for hand-authored and template worlds; no hidden provenance.** `InformationState` (content, source, channel, visibility, topic, `derived_from_info_id`, active) plus one `DeliveryState` per recipient. Not produced by the World Builder generators or the pipeline. | `information.py:21`, `:34` |
| Sensing rules (an observer reveals hidden keys of a subject into an output record for recipients) | `sensing_rules` (`:156`) | **Partly.** No sensing rule or hidden keys. The pipeline's `sensing.json` is a static per-actor list of observable fields, mapped by an LLM from the ODD and applied by `run_scenario.py`, not by the Engine. | `model_scenario.py:110`, `run_scenario.py:210` |
| Scheduled moments (minute, injects, active components) | `schedule` (`:147`) | **Lacks.** Time is an integer tick; processes apply every tick their checks hold; the generic future-event scheduler is not integrated (root `AGENTS.md`). | — |
| Relationships (two or more participants with a description) | `relationship_extension` (`:136`) | **Partly.** No relationship kind. `entity_ref` fields and `owner_ref` link entities, and linked process participants follow those links (`owner_of_it`, `owned_by_it`, `co_located`, `ref:`). | `action_authoring.py:669-741` |
| Coverage report (per requested behavior: exact / coarse / descriptive / unsupported, with compiler evidence) | `ExecutionCoverageReportV1` (`:477`) | **Partly.** No per-request coverage classification. The nearest are the compiler-derived `CausalReview` (reads, writes, limits), the bundle generator's `not_modeled` list, the pipeline's `CheckReport` (including ODD outflow coverage), and Waltzman's hand-built causal adequacy report. | `action_authoring.py:402`, `scripts/generate_world_bundle.py:62`, `checks.py:335`, `reference_worlds/waltzman/adequacy.py` |

Process-level linked participants reuse Petri-net transition semantics: one firing consumes and produces across several places, atomically, through the same selector, derived-path and effect machinery as action participants and the unchanged write-scope enforcement. Mesa or NetLogo `ask` (Python-level mutation with no declared write scope) and the Concordia game master (prose resolution with no typed rule or commit primitive) were bounded exceptions, because neither keeps the Engine's authority (Decision 006). Folded on 2026-11-09 from the retired plan `docs/plans/linked_process_participants.md` (last commit `43e1dca`).

## 5. Processes and scheduling

There is no global clock in the service: everything is request-driven. Inside a run, time is an integer tick and a round is the unit of scheduling.

| Process | Trigger | Changes | Writes |
| --- | --- | --- | --- |
| describe | POST `/clarify`, `/surprise` | Description | nothing durable except the run-log line |
| generate_world | POST `/generate-world` (job) | Bundle, CausalModel, Review | dry-run summary inside the response |
| generate_draft | POST `/generate-draft` | Draft, Bundle | draft, draft review, proposal |
| generate_mechanics | POST `/generate-mechanics` | CausalModel, Review | response only (run log keeps key names, G4) |
| compile | inside every generate, run and compare | CausalReview | causal-model, action-mechanic, process-mechanic declarations |
| approve | a click in the page | Approval | the request flag only (G6) |
| install_freeze | start of every run | MechanicProfile | frozen id into the trace |
| run | POST `/run` | World, Entity, Run, Snapshot | contested-run trace; run rows `no_action`, `nothing_left` |
| act | each submitted attempt | World, Entity | one event (`accepted` or a refusal status) + one command |
| advance | once per round after all actors | World, Entity | one `advance` command; one `accepted` event per due each_round process, plus its knock-on reactions (8.20); `reaction_limit` or `law_breach` when a round is undone |
| project | native runs, reference builds | LiveProjection | live-projection bundle |
| render | after each run; offline | SceneProfile, Frames | HTML only |
| compare | POST `/compare-native-coordination` | Comparison | comparison-change record |
| observe | every logged request; GET `/health`, `/runs`, `/jobs/*` | RunLogEntry, BudgetLedger, Job | run-log line, ledger |
| deliver_information | a `communicate` attempt (Waltzman, native coordination) | InformationItem, Delivery | one engine event |
| model_scenario | by hand: `model_scenario.py --name --text` | OddModel, Bundle, CausalModel, ScenarioModel, SensingMap, StockFlows | `model.json`, `bundle.json`, `causal.json`, `flows.json`, `sensing.json`, `checks.json` |
| check_scenario | each repair round; mid-run; `checks.py` CLI | CheckReport | `checks.json`, `checks.r<N>.json` |
| repair_rules | inside model_scenario, up to 8 rounds | CausalModel, Bundle, RuleChange | `causal.r<N>.json`, `checks.r<N>.json` |
| run_scenario | by hand: `run_scenario.py --model-dir` | World, Entity, Resident, Attempt, ScenarioRun | `events.jsonl`, `attempts.jsonl`, `ticks.json`, `final_world.json`, `summary.json` |
| midrun_rule | each unlisted attempt in a run | RuleChange, CausalModel, Bundle, World | `causal_after_run.json`, `bundle_after_run.json`; an `unsupported_action` event for a ruling |
| render_scenario | by hand: `render_run.py <run dir>` | SceneProfile | `trace.json`, `frames.html` |
| extreme_probe | by hand: `c2_extreme.py` | CheckReport | `c2-<stamp>.json` |

**Tick order inside `run_scenario`** (`spikes/any-scenario-2026-10/run_scenario.py:148-290`): each actor in bundle order is offered `Engine.discover` actions; its observation is cut to the fields in `sensing.json`; it is woken only if a categorical field or its offered kinds changed, or an earlier attempt awaits its observed effect. A woken resident returns an Attempt: an offered action goes through `Engine.submit`; `unlisted` goes to the game master; `continue` does nothing. Then `Engine.advance(1)` (with the clock process registered). The run ends at the terminal, after `quiet_ticks` (default 25) ticks with no material change, at `max_ticks` (200) or past the run budget.

**Round order inside `run`** (`scripts/run_authored_world.py:216-402`): each actor in a rotating order (`:324-325`) is shown its offered actions (`Engine.discover`), minus any allowed move that would change nothing (each is previewed on a scratch copy, `:144-162`), the policy picks one (scripted: the first offered, `:165-169`; LLM: chosen by the model, in parallel), then the picks are submitted in order. A pick that lost to an earlier actor (`stale_revision`) is re-decided once against the new state (`:345-368`). After all actors, `Engine.advance(1)` runs due processes (`:387`). The run stops at the turn limit or when the finish line holds.

## 6. Design concepts

- **Proposal versus authority.** The LLM proposes structure and law as data; the compiler derives what each rule may read and write; the Engine enforces writes. Model-written source never executes.
- **Approval before execution.** Nothing runs until a person approves; every run recompiles first.
- **Atomic commit or refusal** (RULE-ATOMIC-COMMIT-OR-REFUSAL). Each attempt is applied to a detached copy; it commits as one transition or leaves the world untouched with a recorded reason.
- **Observation versus truth.** Actors see bounded observations and offered actions; views and analyses are read-only projections. Presentation coordinates are never world state.
- **Stochasticity.** Scripted runs are deterministic (first offered action, rotating order). LLM proposals and LLM moves are not; their traces live in `llm_client`.
- **Emergence the system watches for:** a world that lets nobody act (dry run, `world_builder_service.py:785-834`), a world that runs down (`active_at_end`, `run_authored_world.py:427-432`), actors who never act (`idle_actors`, `:433-439`).
- **Fail closed.** Budget ledger unreadable -> refuse spend; a defective process write -> the tick raises and the world is restored (`engine.py:801`).

## 7. Inputs

- Plain-English descriptions and dialogue answers from a visitor or the owner.
- Edited bundles and guidance text (`build`), imported JSON bundles.
- The approval flag and run settings (policy, turns, `continue_from`, recent moves).
- LLM responses via `llm_client` (proposals, moves, dialogue), billed against the ledger.
- Reference inputs kept in git: `examples/`, `reference_worlds/`, `tests/fixtures/`, `reference_worlds/scene-asset-catalog-v0.json`.
- Environment: owner password, run-log directory, build commit.

## 8. Submodels: the exact rules

Each rule below is enforced by the cited code.

**8.1 Envelope validation** (`src/world_substrate/engine.py:409-433`). An attempt must be an object with string keys, nonempty `actor`, `kind`, `controller`, and an integer `base_revision`; otherwise one `invalid_action` event and command are written with the claimed actor (`:464-503`). An unknown kind becomes `unsupported_action` (`:577`); a payload the rule cannot parse is `invalid_action`.

**8.2 Transition** (`engine.py:582-747`), in order:

1. revision check: `base_revision` must equal the world's revision (`:566`); false -> `stale_revision` (`:613`);
2. rule checks run on a detached candidate; if checks mutated it -> `scope_violation` (`:595`; checks only read, RULE-CHECKS-ARE-READ-ONLY); any failed check -> `precondition_failed` (`:617`);
3. the rule applies to the candidate; a write to engine-owned state -> `scope_violation` (`:647`);
4. revision += 1 (`:667`); the diff must fall inside the rule's declared `write_paths` for the entities named by the attempt (`:669-674`) -> else `scope_violation` (`:678`; RULE-WRITE-SCOPE);
5. commit: the candidate replaces the world (`:722`), one `accepted` event (`:695`) and one `action` command (`:716`);
6. knock-on effects settle (8.20); if they would pass the reaction limit, the world is put back and the attempt is recorded as `reaction_limit` (`:802`) instead; a step that breaks a declared law is refused as `law_breach` (8.21).

**8.3 Process tick** (`engine.py:786-902`). `advance(n)` writes one `advance` command per tick (`:797`), increments the tick, and applies each due process in declared order on a candidate; each commit writes an `accepted` event (`:885`). An out-of-scope process write raises `ScopeViolation`; `advance` restores the pre-tick world (`:825`) and re-raises, so **no event records the defective process**: the failure surfaces as a request error instead.

**8.4 Event record** (`engine.py:529-580`). Fields: `event_id, causal_bearer, semantic_binding, observation, tick, world_revision, rule_id, rule_version, cause, status, checks, declared_read_paths, declared_write_paths, changes, hash_before, hash_after`, plus `causal_parent_event_ids` when a rule declares hard ancestry and `information_context` when the observation carried information.

**8.5 Compiler** (`src/world_substrate/action_authoring.py:367-400`). `schema_version` must be `world-substrate-causal-model/v0`; mechanics nonempty, unique action kinds equal to the bundle's action kinds; at most 28 processes (`MAX_PROCESSES`, `:29`); process and mechanic ids unique; every path, selector, operator and value is type-checked against the bundle (`:599-900`). Reads and writes are derived, never declared by the proposer (RULE-DERIVED-AUTHORITY).

**8.6 Installer and freeze** (`scripts/run_authored_world.py:49-68`, `src/world_substrate/profile.py:110-279`). Each mechanic and process package is validated; any `reject` finding aborts the run. `freeze()` hashes packages + findings (sha256, first 16 hex) and forbids further installs into that original profile (RULE-FROZEN-PROFILE). Since J3, checked ruling-origin rules are separately sealed run state, installed under the world’s configured approval mode. Each continuation constructs the effective rule set before freezing its invocation profile; the original bundle remains the approval identity (see `scripts/rulings.py` and the AI judge specification).

**8.7 Approval gate** (`scripts/world_builder_service.py:2473-2475`, `:2480-2482`). `approved` must be the boolean `true` (else HTTP 409; RULE-APPROVAL-BEFORE-RUN); the bundle is validated and the causal model compiled before any policy or model call. Native-coordination runs and comparisons additionally require the causal model to equal the reviewed shared coordination mechanics, and comparisons change only `gate.required_approvals`.

**8.8 Continuation** (`scripts/run_authored_world.py:545-552`). `continue_from` must be a `world-substrate-snapshot/v1` whose `world_id`, `content_id`, `rule_versions` and `engine_id` equal a freshly built engine's; entity state is taken from the snapshot as given (see G11).

**8.9 Run rows** (`scripts/run_authored_world.py:328-390`). Each actor gets one row per round: `wanted`, `did`, `status` (an engine status, or `no_action` when nothing was chosen, or `nothing_left` when a lost race left nothing), `retried`, `said`, `refused_because` (labels of failed checks, excluding the revision check), `lost_what_it_wanted`, `changed` (an accepted move that changed state other than engine bookkeeping, `:381`), `blocked_by_rules` (withheld offers, one per distinct action kind and reason, `:261-281`). Allowed moves that would change nothing are removed from the offer before the policy sees them (`_without_no_ops`, `:144-162`; since #117); they are recorded neither as offered nor as blocked.

**8.10 Run summary** (`scripts/run_authored_world.py:413-442`). `accepted_actions` counts accepted rows; `world_changes` counts process events; `active_at_end` is true when some actor move `changed` the world in the last third of rounds (process changes and no-op moves do not count); `idle_actors` lists actors with no move that changed anything.

**8.11 Dry run scoring** (`scripts/world_builder_service.py:813-879`). Up to two mechanic attempts; each is run scripted for a fixed number of rounds. Task worlds score 2 if the finish line is reached, else 1; ongoing worlds score 3 (alive, everyone acted), 2 (alive), 1; a run error scores 0. Ties prefer fewer idle actors. The best attempt is returned.

**8.12 Budget** (`scripts/world_builder_service.py:137-220`). Cap $3.00/day for visitors (`DAILY_LLM_BUDGET`, `:51`), $5.00 for the owner (`OWNER_DAILY_BUDGET`, `:59`, its own ledger file). Each LLM request reserves up to its own cap (world $0.20, mechanics $0.12, run $0.12) from what remains, then settles to the recorded trace cost; an unreadable cost charges the whole reservation; an unreadable ledger refuses spend (RULE-BUDGET-FAILS-CLOSED). These request-admission checks do not yet establish a hard aggregate cap across all downstream calls; see the verification limit in trace.yaml.

**8.13 Run log** (`scripts/world_builder_service.py:290-402`; with 8.8 continuation, RULE-DURABLE-RUN-RECORD). One JSON line per response to a logged path, except a `202 Accepted` job start (the job's final response is logged instead). Full artifacts are kept for `/generate-world` (bundle, causal model, dry run) and `/run` (summary, transcript, final snapshot; and the request's bundle and causal model when not continued); `/clarify` and `/surprise` keep their text; other logged paths keep only response key names (G4). A failed write only prints to stdout (`:401-402`).

**8.14 Live projection** (`src/world_substrate/projection.py:44-77`). Every event must carry a unique nonempty `event_id`; the projection replays all `changes` onto the initial snapshot and stores the result and the last `hash_after` (RULE-PROJECTION-FROM-CANONICAL-ONLY).

**8.15 Living-scene frames** (`src/world_substrate/living_scene.py:38-49`, `:380-405`, `:532`). Feedback accepts every engine status (plus three legacy names) and exposes check labels and verdicts only, never operands; a frame shows effects only for events whose rule has a declared visual. Renderer placement: an actor's latest `actor.move_to` sets its point; actors with the same target share one point (`scripts/render_living_scene.py:129`, `scripts/render_composed_living_scene.py:106`; issue #106, G9).

**8.16 Information visibility** (`src/world_substrate/information.py:57-102`, used by `Engine.observe`, `engine.py:235`). An information item is visible to its source always; to others only when `active` and either `public` or delivered (`delivered`/`observed`) to them; a visibility other than `direct`/`public` hides it from everyone. A delivery row is visible to its recipient once delivered and to the item's source. An event whose observation held active information carries it as `information_context` (cognition context, not causal ancestry; `engine.py:577`; RULE-INFORMATION-IS-NOT-CAUSE).

**8.17 Linked process participants** (`action_authoring.py:672-741`). Names other than `it`/`actor`; each `{link, selector}`; link one of `PROCESS_LINKS` or `ref:<component>.<field>` naming an `entity_ref` field. Bindings are the product of each link's candidates; an empty link drops the binding. Effects may target any participant by name. Not shown by the pipeline alone: with the generator's repair ordering, a death outflow named only in a structure finding can go unrepaired within the repair budget (check L5 of the retired linked-participants plan: 4 attempts, stopped at the spend cap).

**8.18 Pipeline modeling** (`spikes/any-scenario-2026-10/model_scenario.py`). The ODD is condensed by `odd_brief` and appended to the scenario text, cut so the whole stays under the bundle generator's 2,000-character limit (`:434`); the brief is not saved. Mechanics use `ATTEMPT_GUIDANCE` (checks say only whether an actor may begin; processes play out feasibility) and the stronger rule model. `build_engine` compiles and installs; a reject stops the step. Repairs: keep a candidate when its count of stable blocking findings (all except `extreme_conditions` and `behavior_anomaly`, which are LLM-judged) falls, or when it fixes the targeted finding with at most two new ones; return the best model seen (`:329-392`). Sensing and stock mappings are LLM outputs validated client-side against the bundle's fields (`:137`, `:174-176`).

**8.19 Mid-run rules** (`spikes/any-scenario-2026-10/midrun.py:59-110`). A proposed rule passes when the whole model's blocking findings do not exceed the run's starting count and no blocking finding names the new rule or is a conservation finding. A pass installs new actions and processes into the running Engine's registry and submits the attempt; a fail submits a `gm-ruling` action that the Engine records as `unsupported_action`. Either way the record goes to `summary.json` `rules_written_mid_run`. No person approves before or after (G14).

**8.20 Knock-on effects** (`engine.py:964` `_settle`, `_refuse_round`; `action_authoring.py:271` `DeclaredProcess.timing`; plan `docs/plans/open_attempt.md` piece 2, slice S2). A process declares `timing`: `each_round` (default, run by `advance`) or `immediately` (`PROCESS_TIMINGS`). After an accepted attempt or a round process event commits, the engine runs waves: each immediate process names its due bindings on the state the last wave left (`due_bindings`), then those apply in registry order to exactly those entities `it` (`apply_to`), each as its own event carrying `reaction_wave` and `causal_parent_event_ids` (the event of this moment that last changed an entity in its binding, else the trigger). Each (process, `it`) pair fires at most once per moment, and the loop stops when nothing new is due. New runs have no reaction limit (amended 2026-11-10 by the ai-judge plan's J0, [Decision 009](../decisions/009-same-moment-knock-on-effects.md)): the once-per-pair rule alone bounds a moment, so 50 chains of 100 links finish in one moment. An engine built with `reaction_limit=N` refuses a moment past N reactions: an attempt is put back and recorded as `reaction_limit` with the failed check "Knock-on effects settle within N reactions"; a round is undone and its `advance` command and one event carry `reaction_limit`. Each run record carries `reaction_limit` (null: none); a record without it ran under the old cap of 32 (`LEGACY_REACTION_LIMIT`, `recorded_reaction_limit`), and `Engine.replay_commands` replays under 32 unless told otherwise, so a refusal saved before J0 replays as saved. Each reaction event lists `reaction_steps`, one per entity it ran on with the event that led to it; after a moment settles, a knock-on step it set off that a failed check stopped (`CompiledProcessMechanic.near_misses`) is returned as `blocked_reactions` with its failed checks and the step that led to it; nothing commits for it. The rules writer is told to use `immediately` for consequences that follow at once (fall, break, spill, sound) and `each_round` for what takes time (`scripts/generate_causal_model.py`). The run transcript lists each round's reactions under `reactions` (`event_id, rule_id, wave, caused_by, caused_by_rule, steps, changes`), each moment's summary under `knock_on` (`trigger, trigger_rule, steps, with_cause, blocked`, and `refused` when refused), and stopped steps under `blocked_reactions` (`rule_id, it, after, after_rule, failed`; `world_changes` keeps only each_round process events), and the round replay shows them in the "By itself" strip after the rule that set them off. Tests: `tests/test_open_attempt.py` `KnockOnEffectTests` (glass chain, a reaction that stays due fires once, a chain past a recorded limit of 32 refused, round undone, views) and `tests/test_knock_on_unbounded.py` (50 chains of 100 links, a loop, a blocked step, a record under the old limit).

**8.21 Declared world laws** (`scripts/scaffold_world.py:45` `_validate_laws`; contract `scripts/generate_world_bundle.py:114`; plan `docs/plans/declared_laws.md`, slice S1). The world designer may add `resources` and `laws` to the bundle, in the world's own terms. People worlds (`scripts/people_world.py`) are built from a compiled template rather than a designed bundle, so their laws come from a separate call after compiling (`declare_people_laws`, `people_world.py:298`), given the world's numeric fields and which compiled rules write each; `keep_compiled_laws` (`:270`) drops any pairing law on a compiled move and any total law that does not list every compiled rule changing its fields, and a reply that fails validation declares no laws (each drop is a build note). A resource names every integer or number field it is kept in (`kept_in`, so one resource can sit under different component names on different entities). A total law names the moves, and the processes as `process:<process_id>`, that may change the resource's world total; a pairing law names one move and says it hands `gives` one way and `pays` the other, with `from`/`to` each `actor` or one of that move's `entity_ref` fields, and whoever gives is whoever is paid. The validator refuses an unknown resource, field, move or party, a non-numeric field, a duplicate id, or a pairing whose two legs do not mirror; a bundle without these keys validates exactly as before. The rules writer gets both lists in its context with an authority rule to keep them (`scripts/generate_causal_model.py` `_context`). The build shows them as a progress note and on the home page under "Laws this world keeps"; the build record carries the law ids and the full bundle. The engine keeps them (slice S2, `src/world_substrate/laws.py:36` `law_breaches`, given to the registry by `scripts/run_authored_world.py` `build_engine`): after the write-scope check of every move, round process and knock-on effect, a step that changes a resource's world total through a step its total law does not list, or a pairing move that does not hand over and pay as its law says, is refused whole with status `law_breach` and a failed check "Keeps the law: <its sentence>" (`actual` what was found, `required` the law id). A move is recorded refused (`engine.py:753`); a knock-on breach refuses the whole moment under the move's rule id, its check naming the process (`:796`); a round process or its knock-on breach undoes the round, recorded under the round process (`_refuse_round`, `:906`), and the advance stops there, as `reaction_limit` does. A write-scope breach by a process still raises `ScopeViolation`. A run summary lists each (rule, law) breach under `law_breaches`; the build lowers that test run's score and tells the rules writer and, on a redesign, the world designer which law broke and that the law may be what is incomplete (`scripts/world_builder_service.py` `_law_breach_guidance`; #281). A world without laws runs exactly as before. Tests: `tests/test_declared_laws.py`, `tests/test_laws.py`.

**8.22 Independent rules review (RULE-ACTOR-INPUT-REVIEW)** (`scripts/review_rules.py`, prompt `prompts/rules_reviewer.yaml`; plan `docs/plans/declared_laws.md`, slice S3). When a rules try passes its test run well enough to be kept, or is its structure's last try, the build sends one typed `llm_client` call to a model of another family than the rules writer (`REVIEW_MODEL`, chosen in `evidence/declared-laws/s3-review-choice/README.md`), holding the description, the world's starting state, resources/laws and compiled mechanics/processes. Declared worlds additionally include the exact initial actor contexts, executable report-operator semantics and the adopted public-hold procedure, and require source-grounded authorization of the public summary and every actor. It returns findings `{rule_id, description_words, problem}` (rule id an installed rule or `missing`), never a pass mark; findings naming an unknown rule are dropped. The build record's try row carries `review_findings` (or, for historical unrestricted worlds, `review_error` and the build may go on). A missing, malformed, rejected or unavailable actor-input privacy review prevents delivery of a declared candidate; it is not a nonblocking mechanical finding. Successful rows record `actor_inputs_reviewed`; the selected declared candidate is reviewed before response even if an earlier scoring path skipped it; findings go first in the next try's guidance and in a redesign's feedback, a try with findings does not end the tries early, and among tries of equal score and breaches the one with fewer findings is kept (`scripts/world_builder_service.py` `_review_findings_first`, `_attempt_rank`). Findings have no authority over state. Tests: `tests/test_rules_review.py`, `tests/test_world_builder_service.py`.

**8.23 Consequence report** (`scripts/consequence_report.py`; plan `docs/plans/ai_judge.md`, slice J1; spec `openspec/specs/ai-judge/spec.md`). For an attempt no installed rule covers, the run records pass 1 on the attempt's round row (`consequence.pass_one`, `scripts/run_authored_world.py` submit loop): `Engine.discover` for the person acting and for each person the attempt names (every available and blocked move with each check, its value and what it requires), and the current values of the person acting and of everyone and everything named. The names come from the interpreter's reading (`names`, prompt `prompts/attempt_interpreter.yaml` 1.3; `world_substrate.attempt.read_interpretation` keeps those in the world, the speaker left out, the person asked first). Pass 2 (`pass_two`) adds a proposed rule to copies of the bundle and rules, puts them through the same rules check a build uses (`build_engine`: validation, the causal compiler, the installer), and test-runs the attempt as the rule's typed move on a deep copy of the world as it is (its rule versions set to the trial registry's), reporting net changes, blockers, chain length and stopping point (settled, blocked after step N with the failed check, or refused), with the full chain kept; `summary` drops the chain for the judge. A rule the check rejects is reported with its error and not run. Nothing is installed and no model is called (the judge is J2). Tests: `tests/test_consequence_report.py`; saved run `evidence/ai-judge/j1/port/`.

## 9. Issue #106 and this model

Issue #106 (actors that move to the same place stack on one point) **does show up as a coverage gap**: G9 in [VIEW_COVERAGE.md](VIEW_COVERAGE.md). The frame data holds every actor; the renderers draw several of them on one pixel, so a view hides an element the model says is present. It was reproduced in both renderers with a copy of the neutral render fixture. Fixed 2026-10-06 under #106 (see G9).

## 10. The any-scenario pipeline and this model

**The Waltzman scenario text** the pipeline is run on, from the paper's opening as summarized in `cybernetic_influence_v3/docs/WALTZMAN_OUTREACH_DRAFT.md` (the `docs/research/001-from-minds-to-coordination.md` the plan also cited does not exist in this repository):

> A partnership of four countries and a regional health network must decide by a deadline whether to activate a cross-border bio-surveillance early-warning system. Technical, legal, logistics and community groups each raise small, true but local concerns through their own channels to different members. Members meet regularly; the concerns slow meetings, reopen settled issues and make support conditional, which can delay or block deployment.

Folded on 2026-11-09 from the retired plan `docs/plans/waltzman_scenario_run.md` (last commit `cb24858`).

**Default world definition since plan `scenario-spec-adoption` (2026-10-08).** `model_scenario.py --world-def spec`, the default, defines a world as a `ScenarioSpec` (`scenario_spec.json`). That is `ScenarioSpecV1`, ported from Cybernetic Influence v3's `ScenarioSpecV2` at `1c1c207`, and it adds an information item's holder and channel. `compile_spec.py` turns it into World Substrate state:

- people become `member` actors, each with a profile brief shown only to its own agent;
- information items become one `information` entity and one `delivery` per recipient, pending by default and delivered by the reviewed `communicate` rule; explicit `initially_delivered` items begin exposed with source separate from holder;
- scheduled moments become `moment` countdowns;
- each behavior gets a row in a `CoverageReport` (`coverage.json`).

On this path, generated worlds therefore have the kinds that section 4.2 marks lacking or unused: people with profiles, information items with recipients, and scheduled moments. The older outline path is still available as `--world-def odd`. That path's known defect: `odd_brief` cuts the ODD summary to 1,500 characters (`model_scenario.py:88`), and the `task` world kind allows 2-10 entities, so the first Waltzman run (outline path, 2026-10-08, `evidence/waltzman/`) lost its four groups; none of the four mechanisms appeared, members approved in round 1 and the system was activated in round 2.

The retired scenario-spec adoption plan's checks, which `tests/test_scenario_spec.py` cites: S1 parses the recorded Cybernetic Influence pencil draft; S2 is the compiler plus Engine delivery test; S3 the drift test; S4 the pipeline run; S5 the agent run (`run-20261008T184545`, 12 ticks, 105 events); S6 the assessment. All four mechanisms appeared; conditional support and meeting slowing were only roughly represented (conditional support is a count with no link to a concern). `pin_named_slots` fixed a deadline-named slot that accepted any moment.

The pipeline's file records (`[[pipeline_records]]`), the `Attempt` fields, its evidence folders (`truck`, `hospital`, `linked`, `scenario-spec`, `waltzman`, `waltzman-spec` under `spikes/any-scenario-2026-10/evidence/`), the substrate component kinds (`information`, `delivery`) and the process link kinds are checked against the code by `tests/test_system_model.py`. Its two views (`scenario_replay`, `scenario_state_panel`) and gaps G12-G16 are in [VIEW_COVERAGE.md](VIEW_COVERAGE.md). The pipeline is a spike, and the live people-world path imports it (`scripts/people_world.py:26,76-77`); when it changes a record, the drift test fails until this model is updated. The plans that extended it, `docs/plans/scenario_actors_kept.md` (last commit `49da160`) and `docs/plans/system_model_pipeline.md` (`8232c22`), were retired on 2026-11-09; [arc42 section 8](../architecture/arc42.md#provenance-of-retired-material) lists them.

## 11. People worlds on the live path (added 2026-10-24, at `6a8e37e`)

Since the goals `best-of-all-worlds`, `waltzman-belief-and-traces` and `waltzman-tasks-slice2`, the World Builder builds
a world about people, not only a world about things. This section is what that path stores, changes and records.
Which ideas are fixed substrate code and which are written per world by an AI is drawn in the domain model,
[modeling-choices.md](modeling-choices.md) (historical generated `DOMAIN.md` retired at `fc4d883`). The kinds of things any world's rules relate (entity, component, place, move kind, check, effect,
process, affordance, attempt, observation) and how each maps onto the shared hypergraph kernel are in the metamodel,
[METAMODEL.md](METAMODEL.md), built by `scripts/build_metamodel.py`.

### 11.1 Two kinds of rules in one people world

- **Fixed rules every people world gets** (`spikes/any-scenario-2026-10/compile_spec.py`, imported by
  `scripts/people_world.py:76`): the reviewed `communicate` rule; moment processes; a work cycle (`work` record, each
  action at most once per person per cycle of at least 3 rounds, `compile_spec.py:517-617`); and, when the description
  explicitly uses the historical `decision` field, the **legacy group-decision family**: `support`, `concern` and `group_decision` records
  (`:66-101`), moves (give / make conditional / restore support, resolve a concern or one's own, object to a remedy,
  raise a new concern, reopen a concern, put a matter on the agenda, settle an agenda matter, call or bring back the
  decision) and processes (a remedy takes 2 rounds, `:123`, `:332-342`; an open delivered concern makes its decider's
  support conditional, `:316-331`; deadline authorization, postponement, rejection; deployment over 6 rounds,
  `:399-441`; an operating review every 6 rounds that may reopen each resolved concern once, `:442-470`).
- **Independent validation/assent procedure** (`independent_decision`, I1, PR #379): a separate compiled family owns actual condition, validation/hold, actor-owned stance/assent and activation checks; `send-report` records actor-authored direct exposure without forcing a response. The schema rejects using this and legacy `decision` together. See 11.6.
- **Rules written per world by an AI** (`PEOPLE_MODEL`, `gpt-6-luna` unless `WORLD_BUILDER_STRONG_MODEL` names
  another, `scripts/people_world.py:35`, writes the spec, `:225`, and the rules, `:265`; the actions use
  `DEFAULT_MODEL`, `:241`, also `gpt-6-luna`, `scripts/generate_causal_model.py:28`): the people, their goals, beliefs and briefs, information items, scheduled moments, the
  actions the fixed rules do not cover, and their rules and processes, including any process that stops a remedy.
- **What generated rules may write** (`spec_pipeline.py:132-193`): never the fixed records (information, delivery,
  moment, support, concern, group decision), with two exceptions: a move may add or subtract `agenda_items`, and a
  process may stop a remedy (status back to `open`). `group_decision.agenda_items` is a bare count: an agenda item has
  no content (`scripts/people_world.py:279`).

### 11.2 Build (`/generate-world`, people path, `scripts/world_builder_service.py:1569-1742`)

Spec (one call) -> compile the fixed rules -> actions (one call) -> rules for uncovered actions (one call) -> assembly
(`people_world.assemble_people_world`, `:325-361`: drop impossible checks, limit to the work cycle, merge, drop a
decision-gated move's copies of the decision's status (E4, `spec_pipeline.py:199-233`), pin slots) -> scripted test run
-> score. Each long call is sent twice and the first good answer is kept (`people_world.py:190-212`).

- **Rules retry:** at most 2 attempts (`:1560`), skipped when the score is 4 or more, the budget left is under $0.15,
  or more than `PEOPLE_REWRITE_BY_S` = 80 s have passed (`:263`, `:1665-1669`; the time check is `:1667`). In the canonical Waltzman build the test
  run starts at 85-111 s, so the retry never runs there (open question Q1).
- **Test-run record** (`:1623-1657`): circling, stalled actors, `long_tasks` (each task kind, who starts it, and
  `can_fail_part_way`), `part_way_findings` (a task that can fail part-way but never did in the test run, `scripts/attempts.py:131-146`) and `attempt_findings`; each lowers the
  score by 1.
- **Places and ways** (since Q23, 2026-10-25): when a description names separate places, the bundle contract asks the
  world-writing AI for place entities, every other entity's starting `location`, a move action with `to` and `way`
  fields, and ways (a door, a brick wall) with a `passable` flag (`scripts/generate_world_bundle.py:94-100`); the
  bundle validator refuses an unknown place (`scripts/scaffold_world.py:101-104`), and the rules writer must give the move rule
  checks that the actor is at the way and the way is passable (`scripts/generate_causal_model.py:424-432`). Places and
  ways are written per world; the substrate has no place type of its own. A way works from its first place to its
  second only (Q25).
- The build streams up to 40 progress steps through `/jobs/<id>` (`:342-343`, `:722-736`).

### 11.3 Run with live residents (`/run`, policy `resident`, `scripts/run_authored_world.py`)

The unrestricted summary, recent-move and diagnostic behavior below is retained for historical `legacy-unrestricted` worlds. Declared actor-information worlds instead use the complete authorized-input assembly in 11.6 on both menu and open-attempt policies.

- **Resident:** one Concordia agent per person (`scripts/concordia_residents.py`), memory of up to 12 notes,
  round-tripped through the page. On the live path (open attempts, below) it answers `belief, attempt, expected_effect,
  work, reasoning` (`OPEN_SCHEMA`, `:44-52`); the older menu reply has `action_id` in place of `attempt` (`:29-40`). It is
  shown the world summary, its brief, its memory, its own state, what it can see, up to 6 recent moves, and the offered
  moves plus `wait`. Other people's `work` records are hidden (`run_authored_world.py:132-142`).
- **Round order:** everyone decides first (in parallel), the picks are submitted in a rotating order, then
  `advance(1)` runs due processes, then tasks are started and ended from the round's events (`:460-646`).
- **A lost race:** when an earlier pick changed the state (`stale_revision`, `:563`), an open attempt is resubmitted
  as the same attempt at the new revision and only its rule's checks decide it; nobody is asked again (`:571-573`).
  On the older menu paths (scripted, `llm`, menu residents) the same move is resubmitted if still offered, otherwise the
  person chooses once more from the new offer (`:574-605`; the resident is told "choose again", `:581`), and an empty
  choice reads `nothing_left` (`:606-608`). The Analyst transcript row lists the failed check labels
  (`refused_because`, `:622-627`) but not the event that changed the state before it (open question Q2, resolved by
  argument; the fix is listed in `docs/plans/open_attempt.md`).
- **Each row** records `event_id` (`r<round>-e<n>`), `changes`, `said` (the words behind the first choice, `:621`),
  `said_on_retry` (a menu retry's words, `:637-638`; never written on the open-attempt path, where nobody is asked
  again), `started_task`, `belief`, `expects`; each round records `world_events` and `underway`. The readout quotes
  `said` only (`scripts/run_readout.py:93`; open question Q10, resolved: it matters only on the menu paths).
- **Open attempts (live default since S1 of `docs/plans/open_attempt.md`, `run_world(open_attempts=True)`):** the
  resident answers `attempt` (its own words) in place of `action_id`, from
  `prompts/concordia_resident_open_attempt.yaml`, which shows the offered moves as "things you know you can do here".
  One typed light-model call (`src/world_substrate/attempt.py`, task `world-builder-attempt-interpreter`) reads the
  words against the installed rules' kinds and fields; its schema has no success or outcome field. A reading that
  names an unknown entity, quotes words not in the attempt, or misses a field is unmatched. A matched move is submitted
  as is and only its rule's checks can refuse it; an unmatched one is submitted as kind `unmatched-attempt`, which the
  Engine records as `unsupported_action` (nothing changes, no revision bump), the resident is told "nothing came of
  it", and the run lists it in `summary.unmatched_attempts`. A lost race resubmits the same move at the new revision;
  nobody is asked again. Each row keeps `attempt {text, reading}`; the envelope is the recorded command, so replay
  calls no model. Letting an AI game master give unmatched attempts an effect is decision D2: not yet (Brian, 2026-10-26).
  In historical unrestricted worlds, an unmatched attempt that asks another person in the run to act also carries `asks` (the one asked, read by the
  interpreter, prompt 1.2): it still changes nothing, the asker is told their words reach that person, and the person
  asked hears the words, quoted, as the next round's first note after their own (`run_authored_world.py`, "Requests
  reach the one asked"); the run lists it with `asks` in `summary.unmatched_attempts`.
- **Member flags:** every person's `member` record carries `authorized` and `approved`, both False and never written
  by any rule (`spikes/any-scenario-2026-10/compile_spec.py:33-34`, `:626`); residents see them, and in c1r24 one read
  its own `authorized False` as the decision not being authorized (#231). Declared people-world contexts expose `member.role`, not these unused flags.

### 11.4 Tasks (`scripts/attempts.py`)

A **task** is a watched field value that takes several rounds: started by a person's move or by a world process (the
rollout), ended by a process event. It records who started it, when, what they expected (`task_words`: the expected
change plus the person's own words about the work, at most 600 characters), and how it ended: finished, or failed
part-way (the ending event put the field back), with the ending event id and who ended it (`:17`, `:157-187`). Open
tasks travel with the page between rounds (`carried`, at most 24, `:190-210`). A task's starter sees a memory line
about it; the other people a finished task names see a notice with its words (`:226-255`). A finished remedy records whether it answered the concern and who did it; a task a world process starts, such as the rollout, is followed to its ending event; and the build removes a record that reads "activated" while the decision is not deployed (checks E1-E5 of the retired tasks-slice2 goal, which `tests/test_tasks_slice2.py` cites).

### 11.5 Records the service now keeps

- **Approval record** (`approval_id, approved_at, approved_by, mechanic_profile_id, world_fingerprint`,
  `world_builder_service.py:418-427`); every round names it (`:1992-1993`). A continued round must bring back a state
  sealed by this server (HMAC, `:404-415`, `:1908-1914`).
- **World fingerprint:** the first 16 hex of sha256 over the bundle and causal model, with whole floats as integers
  (`:381-401`, fixed in #228).
- **Run log lines** add `trace_ids`, `allowance`, `job_id`, `world_fingerprint`; a `/run` line keeps resident memory,
  approval, final snapshot and engine events (`:478-546`).
- **Readout** (`/readout`, `scripts/run_readout.py`): one AI call with lens `coordination` (people world) or `flow`
  (things world); every event id it cites is checked against the run (`:125-157`).
- **Share** (`/share`, `shares.sqlite`): rebuilt only from logged successful `/run` rows on one fingerprint, from round
  1, unbroken (`:598-656`); the page replays it with no AI calls.
- **Budget:** visitor $3.00/day, owner $5.00/day on its own ledger (`:51`, `:59`, `:71-74`).

### 11.6 Declared actor information and independent concern (I0/I1, PR #379)

Source: Brian's approved I0/I1 goal, 2026-11-12; implementation merged at `f4b7afab183691df0e364a624a275876bcddb9ba`. The [owning plan](../plans/open_attempt.md#information-boundary-and-concern-follow-up-selected-design-implementation-merged) (historical acceptance JSON at `fc4d883:docs/planning/open-attempt/acceptance-criteria.json`) distinguishes implemented checks from complete inspected production evidence. This is not scientific validation of the people model.

- **Input declaration (RULE-DECLARED-ACTOR-INPUTS):** fresh generated bundles carry `actor_information` version 1: public summary, actor-scoped identity/field grants, individual brief/initial knowledge and static known action forms. `scripts/actor_information.py` projects those grants without privileged discovery or presentation rereads. Private entity existence is scoped as well as values. Hidden executability remains unknown to the actor until the submitted attempt is checked. The privileged interpreter can bind installed action kinds without supplying hidden singleton/derived arguments.
- **Policy and history:** both menu and resident paths receive declared context; global recent events, omniscient summaries and other actors' histories do not become actor memory. Declared refusals report a generic interface result, while Analyst evidence retains canonical blockers. Restored memory, briefs, recent history, underway tasks and next-round identity are bound into sealed actor state; unsealed or conflicting restoration is rejected. This does not enforce arbitrary Engine read scopes.
- **Inspectable inputs:** each ordinary and failed policy call retains exact messages, schema, context, memory, output/error and provenance in `actor_inputs`, alongside shared native model traces. The product's Actor view shows the chosen person's actual retained policy inputs/outputs; Analyst view retains whole-world events and diagnostic provenance. Missing legacy recordings are labeled unavailable, not synthesized.
- **Reports:** `initially_delivered=true` records explicit starting exposure; an unknown actual sender is represented as unspecified rather than inferred from the current holder. `send-report` uses the action-only `append_report` effect to append one immutable JSON record into the recipient's existing `report_log.entries`. It records actual actor, recipient, text, event, pre-commit revision and direct delivered channel. New actor-authored entries explicitly record `source_lineage=null` and `lineage_status=not_declared`; free text is not automatically linked to a prior claim. Initialized information items retain their authored common lineage for analysts; `lineage_visible_to_actor_ids` explicitly grants that identity to particular actors when they see the item. Receipt alone exposes no canonical lineage identifier. A fresh entry does not claim independent corroboration. Only the recipient receives its log. In independent worlds, a proposed action that only toggles its isolated, unobserved private work flag (and pure resets of that flag) is omitted; any other rule reader, exposed field or terminal check preserves it. A private done flag is not delivered communication or actor cognition. An unmatched request relayed in this procedure commits through that same installed rule and carries a delivery event, rather than a memory-only channel.
- **Independent choices and technical consequences (RULE-INDEPENDENT-CONCERN-PROCEDURE):** each actor alone records their own stance and assent. Only required actors contribute to the activation assent count; a technical validator may express concern or assent without acquiring a vote or veto. Reports cannot change technical condition or supply assent. Authorized repair changes condition; completed validation reads condition and can confirm failure. Passing authorized validation clears the technical hold alone. Activation still checks the required actors' recorded assents. Compiled protected writers cannot be replaced by generated rules or restored rulings. The binary repair is an explicit bounded intervention, not a physics solver.
- **Compatibility and evidence:** saved worlds retain `legacy-unrestricted` inputs and scripted decision semantics. The offline recorded-authoring adapter does not weaken fresh generation. Integration-2 (`evidence/i0-i1/local-integration-2/TRACE_READ.md`, in git `c625220`) records real defects and is not a clean acceptance run; repair verification (`evidence/i0-i1/repair-verification.txt`, in git `c625220`) records focused checks, replay and scoped review. Production generated/resident trace inspection and a working demonstration retain their own status; no particular social ending is required.

I0/I1 delivery evidence (2026-11-13): production5 (`evidence/i0-i1/deployed-integration-5/TRACE_READ.md`, in git `c625220`) retains actual generation, six resident decisions and sealed continuation at `9a8cf47`; the existing Actor/Analyst controls are live at [the recording](https://brianmills.dev/world-builder/?run=q88DLJnu6w-l). Display correction `a174063` applies recorded immediate reaction deltas to both current-state projections. The resulting procedure is validation passed, hold false, review idle, assents 0, activation false. All recorded stances remain unexpressed: compound dissent did not become a stance commit. This is scoped technical evidence, not calibrated persuasion or a universal interpretation guarantee.

### 11.7 Scene viewer: room map, layout and whole-system graph (2026-11-14 to 2026-11-15)

Source: Brian, 2026-11-14, "yes remove the new renderer rule", "i approve c then b then a", "build the public one", "i approve your recommendation" ([roadmap Viewer path](../../roadmap/README.md#viewer-path-smallville-style-scene-2026-11-14)); required behavior is the [scene-viewer spec](../../openspec/specs/scene-viewer/spec.md). The viewer is presentation only: it reads recorded rounds and never changes the world. The composed scene (11.5) stays every world's scene; the room map is a second scene for worlds that declare a layout.

- **Layout declaration (`WorldLayout`, `scripts/scene_layout.py:32`):** an optional `layout` in the authoring bundle names a prepared map, a map slot per place, the two places each door joins and the entity halves that open together, and each person's start place and optional sprite. `validate_layout` refuses a layout that cannot be drawn and names why. Prepared maps live in `viewer/maps/maps.json`: two Smallville maps (owner-only, art never committed) and two generated public maps (`scripts/generated_map.py:20`: a hub with up to four rooms, two-tile door gaps, CC0 Kenney tiles in `viewer/smallville/assets-cc0/`).
- **Who writes the layout:** a hand author (the pump facility), or the Builder (`layout_proposal`): after the build, one optional call (`scripts/layout_proposal.py:61`, task `world-substrate-layout`, `gpt-6-luna`, $0.03 allowance on top of the build's spend, measured $0.0002 a call) proposes one; `scripts/world_builder_service.py:644` keeps it only when it validates, never fails the build and never replaces an existing layout.
- **Replay file (`RoomMapReplay`, `scripts/export_smallville_replay.py:232`):** made on request from recorded rounds, never stored or hand-edited. Fields: `steps` (per step, per person: tile `movement`, emoji, description, `chat`, and `rule` {kind, ok, why, door} when the world's rules are present), `meta`, `doors` and `door_changes`, `rounds` (round-to-step index), `view`, `sprites`, `map`, `title`, `rules`, `rooms` (name and floor rectangle), `objects` (things standing in a room, as a named generic prop), `graph` and `graph_actors` (when a causal model is present), and `grid` on generated maps. Walks are breadth-first over walkable tiles, one tile a step; paths are never in the rules.
- **Graph payload (`WorldGraphPayload`, `scripts/world_graph.py:122`):** `title`, `graph` {nodes, edges} (who acts, moves the rules allow, things and places, by-itself changes) and `rounds` (each try: actor, status, reasons, move, things used and changed; processes fired; world changes). No message words.
- **Share routes (`scripts/world_builder_service.py:1672`, `:1682`; both under the declared `GET /share/*` prefix):** `GET /share/<id>/replay` exports the shared run on a generated map (`_public_replay`, `:685`: a private map is swapped for the generated one with the same room count and private sprites dropped), withholds report words unless the owner password is given, and answers 404 when the world declares no layout. `GET /share/<id>/graph` returns the graph payload for any shared run.
- **Pages:** `/world-builder/room-map/?share=<id>` (room map with Show rules, Show graph, zoom and pan; `viewer/smallville/viewer.js`) (the old `graph.html?share=<id>` link redirects there with the graph beside the map; a world with no places is drawn as an office per actor round a meeting room, labelled illustrative); `?replay=public` and `?replay=resident` are committed demos built by `scripts/build_public_demos.py`. The owner run viewer (`scripts/open_scene_viewer.py`) serves the Smallville-art variant on localhost only.
- **Open:** viewer difficulties 2, 4, 5 and 8 remain partly open (questions Q98, Q100, Q101, Q104, archived at `fc4d883:docs/planning/open-questions.json`).
