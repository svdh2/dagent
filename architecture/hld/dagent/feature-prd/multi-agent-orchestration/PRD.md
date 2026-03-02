# Multi-Agent Orchestration - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable users to coordinate multiple agents working together through typed channels, agent spawning, interrupt-driven reactivity, and shared operational memory.

**Problem**: Single-agent workflows cannot address problems that require collaboration: a research team needs specialist sub-agents; a support bot needs to react to priority changes mid-conversation; a content pipeline needs a drafter, reviewer, and monitor working in coordination. Without a concurrency model and shared memory, these patterns are impossible to express.

**Solution**: Deliver the channel system (typed inter-agent communication), agent spawning primitives (`spawn_and_wait`, `spawn_concurrent`, fire-and-forget `spawn`), interrupt handlers for reactive behavior, lifecycle management with cascade shutdown, and operational memory with four scopes for cross-agent knowledge sharing.

**Success Metric**: The Research Team (HLD Example 2) and full Support Bot (HLD Example 3 with channels and interrupts) run end-to-end with multiple agents coordinating through channels and shared memory.

## Context & Motivation

### Background
Phase 2 delivers stateful single-agent workflows. But the most compelling agent applications involve teams of specialized agents working together. A research team fans out to specialists and synthesizes results. A support bot reacts to external priority changes via interrupts. A content pipeline stages work through drafting, review, and monitoring. These patterns require channels for communication, spawning for lifecycle management, interrupts for reactivity, and shared memory for knowledge exchange.

### User Needs
- Agent authors need to express fan-out/fan-in, pipeline, and handoff orchestration patterns
- Agents need typed communication channels to exchange structured data
- Long-lived agents need to react to events via interrupt handlers
- Sub-agents need shared memory to exchange findings without passing everything through parameters
- Parent agents need lifecycle control over their children (shutdown, timeout)

### Business Goals
- Deliver the orchestration patterns that differentiate Dagent from single-agent frameworks
- Enable the "team of agents" paradigm that is Dagent's primary use case
- Validate the channel-based concurrency model (ADR-001) with real multi-agent programs
- Build the infrastructure that the Agent Designer itself will run on (it is a multi-agent dagent)

### Parent HLD Context
This feature implements Phase 3 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Functional Requirements (Inter-Agent Orchestration Patterns, Concurrency Model), DSL Examples (Examples 2, 3, 4), Memory and Learning Model (Operational Memory)
- **Architecture Components**: Channel System, Agent Executor (spawning), Runtime Engine (interrupt dispatch), Memory Layer (Operational Memory / SQLite)
- **Technical Constraints**: Single-process asyncio; channels are buffered FIFO with backpressure; completion events are automatic; operational memory uses SQLite with transaction model
- **ADR-001**: Channel-based concurrency with declarative sugar

## Objectives & Success Criteria

### Primary Objectives
1. Users can spawn sub-agents and wait for their results (`spawn_and_wait`, `spawn_concurrent`, fire-and-forget `spawn`)
2. Users can define typed channels and use `emit`/`await` for inter-agent communication
3. Users can define `interrupt` handlers that react to channel events and preempt current state
4. Users can share operational memory between agents with four scopes and transaction safety
5. Long-lived agents (no return type) can run indefinitely, reacting to events

### Success Metrics
- Research Team (Example 2) runs with parallel researchers, group debate, and synthesis producing a FinalReport
- Support Bot (Example 3) runs with channels for customer input/output, interrupt-driven priority changes, and memory persistence
- Content Pipeline (Example 4) runs with sequential drafting/review, conditional loops, and fire-and-forget monitoring
- Cascade shutdown: parent termination triggers graceful shutdown of all sub-agents within grace period
- Concurrent memory writes from multiple sub-agents are serialized correctly via transactions

### Out of Scope
- LLM Gateway centralization and throttling (Phase 4 -- Reliability PRD)
- Checkpoint and resume (Phase 4 -- Reliability PRD)
- Security restrictions on tools (Phase 4 -- Reliability PRD)
- Knowledge base (Phase 7 -- Knowledge Base PRD)
- Reflection system (Phase 7 -- Reflection System PRD)
- Studio visualization (Phase 5 -- Studio v1 PRD)

## Target Users

### Primary Users
- **Agent Author (Orchestrator Designer)**: Designs multi-agent workflows with coordination patterns. Needs clear primitives for spawning, communication, and lifecycle management.
- **Domain Expert (Reviewer)**: Reads orchestration code and understands which agents work together, in what order, and how they communicate. `spawn_and_wait(researcher(subtopic))` is immediately comprehensible.

### User Scale
Early adopters building team-based agent workflows. Single-machine, single-process execution.

## User Stories & Use Cases

### User Story 1: Fan-Out to Specialist Agents
**As an** agent author
**I want to** spawn multiple sub-agents concurrently and collect their results
**So that** specialized work happens in parallel with results aggregated

**Acceptance Criteria**:
- [ ] `spawn_concurrent(agent(arg) for arg in list)` spawns agents in parallel
- [ ] All results are collected into a list when all agents complete
- [ ] If any sub-agent fails, the error is available to the parent
- [ ] Sub-agents can share memory via `shared=memory`

### User Story 2: Sequential Agent Pipeline
**As an** agent author
**I want to** chain agents sequentially, passing each result to the next
**So that** I can build multi-stage processing pipelines

**Acceptance Criteria**:
- [ ] `spawn_and_wait(agent(input))` spawns an agent and blocks until completion
- [ ] The result is returned as a typed value
- [ ] Multiple `spawn_and_wait` calls in sequence create a pipeline

### User Story 3: React to External Events
**As an** agent author
**I want to** define interrupt handlers that preempt the current state when events arrive
**So that** my agent can react to priority changes, timeouts, or external signals

**Acceptance Criteria**:
- [ ] `interrupt channel_name as var:` defines an event handler
- [ ] The handler can read `current_state` and force a `transition`
- [ ] The interrupt preempts whatever the agent is currently doing
- [ ] Multiple interrupts can be defined on different channels

### User Story 4: Share Knowledge Between Agents
**As an** agent author
**I want to** store and retrieve structured data in shared memory with appropriate scoping
**So that** sub-agents can share findings without passing everything through parameters

**Acceptance Criteria**:
- [ ] Four memory scopes work: `agent_run`, `run`, `agent`, `user`
- [ ] Access-path syntax: `memory.store_run.findings.subtopic["X"] = data`
- [ ] Sub-agents receive shared memory via `shared=memory` parameter
- [ ] `agent` and `user` scopes persist permanently across runs
- [ ] `agent_run` scope is discarded on agent completion
- [ ] `run` scope is discarded on top-level run completion

### User Story 5: Build a Long-Lived Agent
**As an** agent author
**I want to** create an agent that runs indefinitely, processing events as they arrive
**So that** I can build monitors, watchers, and event-driven agents

**Acceptance Criteria**:
- [ ] Agents without a return type (`agent name(params)`) run until explicitly stopped
- [ ] Long-lived agents can use `await` on channels to receive events
- [ ] Long-lived agents can transition to a terminal state to stop
- [ ] Long-lived agents handle shutdown events via `interrupt on lifecycle`

### User Story 6: Graceful Shutdown
**As an** agent author
**I want to** have sub-agents shut down gracefully when the parent terminates
**So that** cleanup logic runs and resources are released properly

**Acceptance Criteria**:
- [ ] When a parent agent terminates, all sub-agents receive a `shutdown` event on their `lifecycle` channel
- [ ] Sub-agents can handle this via `interrupt on lifecycle` to run cleanup
- [ ] Sub-agents that do not handle the event are terminated after a configurable grace period
- [ ] Per-agent timeouts can be configured

### Use Case 1: Research Team Orchestration
**Primary Actor**: Agent author
**Preconditions**: Research query with topic and depth
**Main Flow**:
1. Orchestrator plans research by calling LLM to generate subtopics with specialist types
2. Fans out to researcher sub-agents concurrently via `spawn_concurrent`
3. Researchers store findings in shared `run` memory
4. If any findings have low confidence, orchestrator generates follow-up subtopics and loops
5. Runs group debate via concurrent debaters who read shared memory
6. Synthesizer reads all findings and debate from shared memory, produces final report
7. Orchestrator stores learnings in `agent` and `user` memory scopes

**Postconditions**: FinalReport returned; `agent` memory records confidence and open questions for future runs
**Alternative Flows**:
- Max iterations reached: proceed with available findings
- Sub-agent fails: parent handles via `try/recover`

### Use Case 2: Support Bot with Interrupts
**Primary Actor**: Agent author
**Preconditions**: Customer ticket and communication channels
**Main Flow**:
1. Support bot starts in `greeting` state, emits greeting on `agent_output` channel
2. In `diagnosing` state, awaits messages on `customer_input` channel
3. Calls LLM with prompt context and KB results, emits response
4. If resolution found, transitions to `solving`; if too many failures, transitions to `escalating`
5. Priority interrupt: if `priority_updates` channel receives a critical update, immediately transitions to `escalating`
6. In `done` state, stores resolution in `run` memory and patterns in `agent` memory

**Postconditions**: Resolution returned; channels contain full conversation; memory records patterns

## Functional Requirements

### Must Have (P0)
- FR1: **Channel System** -- `channel name: Type` declarations. Typed, buffered (configurable, default 16), FIFO. Backpressure: sending to a full buffer suspends the sender. Closeable: send-to-closed is error; receive from closed drains then returns sentinel.
- FR2: **emit/await** -- `emit channel <- value` sends a typed event. `await channel` blocks until an event is received. Both are asyncio-cooperative.
- FR3: **Completion Events** -- Automatically emitted when a run-to-completion agent finishes, carrying its result.
- FR4: **spawn_and_wait** -- Spawns an agent and blocks until its Completion Event, returning the result.
- FR5: **spawn_concurrent** -- Spawns multiple agents concurrently and waits for all Completion Events. Returns a list of results.
- FR6: **spawn (fire-and-forget)** -- Spawns an agent without waiting. Used for long-lived agents or side-effect-only work.
- FR7: **Long-lived Agents** -- Agents defined without a return type (`agent name(params)`). Run until terminal state or shutdown.
- FR8: **Interrupt Handlers** -- `interrupt channel_name as var:` blocks. Can read `current_state`, force `transition`, and access context. Preempt the agent's current execution.
- FR9: **Lifecycle Channel** -- Built-in `lifecycle` channel on every agent. Receives `shutdown` event when parent terminates.
- FR10: **Cascade Shutdown** -- Parent termination sends `shutdown` to all sub-agents. Grace period before hard kill. Configurable `shutdown_grace_period` in `dagent.toml`.
- FR11: **Per-Agent Timeout** -- `spawn_and_wait(agent(...), timeout=N)` with configurable default in `dagent.toml`. Timeout triggers termination with error (catchable by parent).
- FR12: **Operational Memory** -- Four scopes: `agent_run`, `run`, `agent`, `user`. Access-path syntax for store/load. SQLite backend. `shared=memory` parameter for sub-agents.
- FR13: **Memory Transactions** -- `transaction memory.scope:` block for atomic read-compute-write. One transaction per store at a time. No channel ops or transitions inside transactions. Bare store/load is an implicit single-instruction transaction.
- FR14: **Memory Lifecycle** -- `agent_run` discarded on agent completion. `run` discarded on top-level run completion. `agent` and `user` persist permanently.

### Should Have (P1)
- FR15: **Deadlock Detection** -- Runtime detects when agents are mutually blocked on channels with no producer. Reports which agents are waiting on which channels with source locations.
- FR16: **Tracing v1 Extensions** -- Additional trace event types: `channel_emit`, `channel_receive`, `memory_write`, `memory_read`, `agent_spawn`, `agent_complete`. Parent span IDs for nesting sub-agents.
- FR17: **Memory CLI** -- `dagent memory list`, `dagent memory inspect`, `dagent memory prune` for managing persistent memory scopes.
- FR18: **Time Primitives** -- `wait(duration)` built-in for suspending an agent. `schedule(interval, channel)` plugin for periodic events.

### Nice to Have (P2)
- FR19: **External Event Listeners** -- Plugin architecture for bridging external systems (Slack, webhooks) into channels.
- FR20: **Memory TTL and Capacity Limits** -- Configurable TTL and max entries for persistent memory scopes.

## Non-Functional Requirements

### Performance
- Channel operations (emit/await) add microsecond-level overhead within the asyncio event loop
- `spawn_concurrent` launches agents concurrently within the single process (asyncio tasks)
- Memory reads/writes to SQLite are fast for typical access patterns (keyed lookups)

### Security & Privacy
- Memory data is stored locally in SQLite
- Channel data exists only in-process memory (not persisted unless checkpointed -- Phase 4)

### Usability
- `spawn_and_wait(agent(input))` reads as "run this agent and give me the result"
- `spawn_concurrent(worker(task) for task in tasks)` reads as "run all these in parallel"
- `interrupt priority_updates as update:` reads as "when a priority update arrives, do this"
- Memory access paths read as navigating nested data: `memory.store_run.findings.subtopic["X"]`
- Deadlock error messages show which agents are waiting on which channels with source locations

### Reliability
- Cascade shutdown ensures no orphaned sub-agents
- Transaction model prevents data corruption from concurrent writes
- Unhandled agent exceptions produce full trace snapshots (context, state, prompt history, memory, channels, stack trace)

## User Interface & Experience

### Key Screens/Views
1. **CLI Progress Output**: Shows sub-agent spawning and completion (e.g., `[research_team] state: researching (3 sub-agents)`)
2. **Deadlock Error**: Shows blocked agents, channels, and source locations

### User Flows
1. Write orchestrator `.dg` file that imports and spawns sub-agents
2. Write sub-agent `.dg` files with their own logic
3. Run orchestrator with `dagent run orchestrator.dg --input '{...}'`
4. Observe multi-agent progress in CLI
5. Review trace file showing full agent hierarchy and channel events

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Core Language](../core-language-single-agent/PRD.md) (Phase 1), [Stateful Agents](../stateful-agents/PRD.md) (Phase 2 -- state machines, imports)
- **Enables**: [Reliability & Crash Recovery](../reliability-crash-recovery/PRD.md) (needs channel state for checkpoints), [Agent Designer v1](../agent-designer-v1/PRD.md) (is itself a multi-agent dagent), [Testing Framework](../testing-framework/PRD.md) (needs channel/memory mocking)
- **Integrations**: asyncio for concurrency, SQLite for operational memory

### Business Dependencies
- **Stakeholders**: Framework creator/architect
- **Data**: None required
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Research Team (Example 2) runs with 3+ concurrent researchers, debate, and synthesis
- [ ] Support Bot (Example 3) runs with channel-based I/O and interrupt-driven priority escalation
- [ ] Content Pipeline (Example 4) runs with sequential stages, revision loops, and fire-and-forget monitor
- [ ] `spawn_concurrent` results match the order of input tasks
- [ ] Cascade shutdown terminates all sub-agents within grace period
- [ ] Memory transactions serialize concurrent writes correctly
- [ ] Deadlock detection reports meaningful error with agent names and channel identifiers
- [ ] Trace files include all channel, spawn, and memory events with parent span IDs

### Test Scenarios
1. Fan-out to 5 sub-agents and verify all results collected
2. Sequential pipeline of 3 agents with result passing
3. Interrupt handler preempts current state on channel event
4. Cascade shutdown: parent terminates, verify all children shut down
5. Concurrent memory writes: 3 agents write to same path, verify transaction correctness
6. Deadlock: 2 agents waiting on each other's channels, verify detection
7. Long-lived agent: runs, processes 3 events, transitions to terminal state
8. Timeout: sub-agent exceeds timeout, verify parent receives error

### Launch Criteria
- All three HLD examples (2, 3, 4) execute successfully
- Deadlock detection works for simple cases
- Memory persistence (agent/user scopes) survives across separate runs

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: Channels, spawning, interrupts, operational memory
- **Phase 2 (Next)**: LLM Gateway, checkpoint/resume, security (Reliability PRD)

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Early adopter agent authors building multi-agent workflows

### Launch Blockers
- Channel system must handle all patterns shown in HLD examples
- Cascade shutdown must be reliable
- Memory transactions must be correct

## Open Questions

- [ ] Exact channel buffer sizing guidance for different use cases
- [ ] Whether `spawn_concurrent` should support partial failure (collect available results even if some agents fail)
- [ ] Memory garbage collection strategy for `agent` and `user` scopes

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Deadlock detection has false negatives in complex topologies | Medium | Medium | Start with simple cycle detection; improve in later phases |
| Memory transactions add too much latency for high-contention workloads | Medium | Low | Transactions are rare in practice; most agents write to distinct paths |
| Cascade shutdown does not complete within grace period | Medium | Low | Hard kill after grace period; log warning |
| Channel backpressure causes unexpected agent suspension | Medium | Medium | Clear documentation; configurable buffer sizes; debug logging |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Stateful Agents](../stateful-agents/PRD.md) (prerequisite), [Reliability](../reliability-crash-recovery/PRD.md) (next phase), [Agent Designer v1](../agent-designer-v1/PRD.md) (depends on this)
- **HLD Examples**: Examples 2 (Research Team), 3 (Support Bot), 4 (Content Pipeline) are validation targets
- **ADR-001**: Channel-based concurrency with declarative sugar

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/multi-agent-orchestration/PRD.md`
3. Place the design at: `architecture/in_development/dagent/multi-agent-orchestration/DESIGN.md`
4. The design will detail channel implementation, asyncio task management, memory SQLite schema, transaction mechanics, and lifecycle management
