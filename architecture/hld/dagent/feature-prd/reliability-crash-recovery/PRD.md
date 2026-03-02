# Reliability & Crash Recovery - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Make Dagent agents resilient to LLM API outages, process crashes, and security risks by delivering centralized LLM call management, checkpoint-based crash recovery, and configurable tool access restrictions.

**Problem**: Multi-hour agent runs are fragile. An LLM API outage at hour 3 of a 4-hour run loses all progress. Rate-limit errors cause unnecessary failures. Agents with broad tool access (shell, HTTP, file I/O) pose security risks when deployed beyond local development.

**Solution**: Deliver the LLM Gateway (centralized throttling and transparent retry), Checkpoint & Resume (COW snapshots at instruction boundaries with `dagent resume`), and Security v1 (tool allow/deny lists in `dagent.toml`).

**Success Metric**: A multi-hour agent run survives a 5-minute LLM API outage (via checkpoint-and-suspend) and can be resumed from the last checkpoint. Operators can restrict tool access via configuration.

## Context & Motivation

### Background
Phases 1-3 deliver a fully functional multi-agent runtime. But real-world usage exposes three reliability gaps: (1) LLM APIs experience rate limits and outages, causing agents to fail unnecessarily; (2) process crashes or machine restarts lose all in-flight work; (3) agents with `@python def` blocks can access any file, URL, or shell command without restriction. Addressing these gaps makes Dagent viable for production workloads.

### User Needs
- Operators need agents that survive transient LLM failures without manual intervention
- Operators need to resume long-running agents after crashes or outages
- Operators need to restrict which files, URLs, and shell commands agents can access
- Agent authors should never see rate-limit errors -- the runtime should handle them transparently

### Business Goals
- Make Dagent viable for production, long-running workloads
- Reduce operational burden: agents recover automatically from transient failures
- Enable safe deployment by constraining agent capabilities via configuration
- Build the checkpoint infrastructure needed for Studio debugging controls (Phase 5)

### Parent HLD Context
This feature implements Phase 4 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Quality Attributes (Reliability, Security, Data Integrity), System Architecture (LLM Gateway, Checkpoint Engine)
- **Architecture Components**: LLM Gateway, Checkpoint Engine, Security (tool restrictions)
- **Technical Constraints**: Checkpoints at instruction boundaries (not mid-instruction); COW using SQLite WAL mode and LanceDB versioning; asyncio-cooperative; idempotency is the agent author's responsibility

## Objectives & Success Criteria

### Primary Objectives
1. All LLM calls flow through a centralized gateway with throttling and transparent retry
2. Agent state is checkpointed at instruction boundaries with COW efficiency
3. Crashed or suspended agents can be resumed from the last checkpoint via `dagent resume`
4. Operators can configure allow/deny lists for file, shell, HTTP, and web search tools

### Success Metrics
- Transient LLM errors (429, 5xx) are retried transparently -- agent code never sees rate-limit errors
- Persistent LLM unavailability (beyond configurable timeout) triggers checkpoint-and-suspend
- `dagent resume <run-id>` restores agent to the last checkpoint and continues execution
- At most one instruction's worth of work is lost on crash (the smallest unit of meaningful progress)
- Tool deny list violations produce clear runtime errors (catchable via `try/recover`)

### Out of Scope
- MicroVM isolation for `@python def` (Phase 9 -- MicroVM Isolation PRD)
- Distributed execution across machines (not in HLD scope)
- Automatic idempotency enforcement (agent author's responsibility per HLD)
- Runtime cost budgets (HLD defers this; costs are tracked in traces)

## Target Users

### Primary Users
- **Operator**: Deploys and monitors agents in production. Needs reliability guarantees, resume capabilities, and security controls without modifying agent code.
- **Agent Author**: Writes agents that may run for hours. Needs confidence that transient failures are handled transparently and that their agent can be resumed after crashes.

### User Scale
Production deployments with long-running agents. Single-machine, single-process.

## User Stories & Use Cases

### User Story 1: Survive LLM API Outages
**As an** operator
**I want to** have agents automatically retry transient LLM errors and suspend on persistent outages
**So that** long-running agents do not fail unnecessarily

**Acceptance Criteria**:
- [ ] Rate-limit (429) and server error (5xx) responses are retried with exponential backoff
- [ ] Transparent retries are invisible to agent code (do not count toward `try/recover` budget)
- [ ] If the LLM remains unavailable beyond `llm_unavailable_timeout`, all agents checkpoint and suspend
- [ ] Suspended agents can be resumed via `dagent resume <run-id>`

### User Story 2: Resume After a Crash
**As an** operator
**I want to** resume an agent from its last checkpoint after a process crash
**So that** hours of completed work are not lost

**Acceptance Criteria**:
- [ ] `dagent resume <run-id>` restores agent state and continues execution
- [ ] `dagent runs --resumable` lists runs that can be resumed
- [ ] At most one instruction's worth of work is lost
- [ ] Resumed agent continues from the correct state with correct context and memory

### User Story 3: Restrict Tool Access
**As an** operator
**I want to** configure which files, shell commands, and URLs agents can access
**So that** agents cannot accidentally or maliciously access sensitive resources

**Acceptance Criteria**:
- [ ] `[security.tools]` in `dagent.toml` supports allow/deny lists for file_read, file_write, shell, http, web_search
- [ ] Allow/deny lists use glob patterns
- [ ] Denied operations raise a runtime error (catchable via `try/recover`)
- [ ] `file_write` denies `**/*.dg` by default (prevent self-modification)

### User Story 4: Understand Resume Safety
**As an** agent author
**I want to** declare my agent's idempotency posture via comments
**So that** operators know whether it is safe to resume

**Acceptance Criteria**:
- [ ] `# resume: safe`, `# resume: manual`, `# resume: unsafe` comments are documented as convention
- [ ] The convention is visible in `dagent runs --resumable` output
- [ ] Studio (when available) displays warnings for `manual` and `unsafe` agents

### Use Case 1: Multi-Hour Research Run Survives Outage
**Primary Actor**: Operator
**Preconditions**: Research team agent running for 2+ hours, LLM API goes down
**Main Flow**:
1. Agent is in `researching` state, 3 sub-agents active
2. LLM API returns 503 for all requests
3. LLM Gateway retries with exponential backoff for `llm_unavailable_timeout` seconds
4. API remains down -- runtime checkpoints all agents (orchestrator + sub-agents)
5. Runtime prints "LLM unavailable. Checkpointed at run-id X. Resume with: dagent resume X"
6. Minutes later, operator runs `dagent resume X`
7. Agents resume from checkpointed state and continue

**Postconditions**: Agent completes successfully; total work lost is at most one instruction per agent

## Functional Requirements

### Must Have (P0)
- FR1: **LLM Gateway** -- All LLM calls from all agents routed through a single gateway. Per-provider request throttling configurable in `dagent.toml` (`max_concurrent_requests`).
- FR2: **Transparent Retry** -- 429 and 5xx responses retried automatically with exponential backoff. Retries are invisible to agent code. Network timeouts also retried.
- FR3: **Checkpoint-on-Unavailability** -- When LLM remains unavailable beyond `llm_unavailable_timeout`, runtime checkpoints all agents and suspends execution.
- FR4: **Checkpoint Engine** -- Snapshots agent state at instruction boundaries. Captures: state machine position, context dictionary, prompt_context history, channel buffers, memory writes, data store snapshot.
- FR5: **COW Snapshots** -- Copy-on-write where storage supports it (SQLite WAL mode, LanceDB versioning). Only changed pages are copied.
- FR6: **dagent resume** -- `dagent resume <run-id>` restores agents from checkpoint and continues execution. `dagent runs --resumable` lists resumable runs.
- FR7: **Security v1: Tool Allow/Deny** -- `[security.tools]` in `dagent.toml` with glob-based allow/deny for file_read, file_write, shell, http, web_search. Denied operations raise catchable runtime errors.
- FR8: **Default Deny for .dg Files** -- `file_write` deny list includes `**/*.dg` by default.
- FR9: **State Transition Checkpoints** -- State transitions are checkpoint boundaries by default (`checkpoint_on_state_transition = true`).

### Should Have (P1)
- FR10: **Idempotency Documentation** -- `# resume: safe|manual|unsafe` comment convention. Displayed in `dagent runs --resumable` and Studio.
- FR11: **Per-Agent Timeout Override** -- `spawn_and_wait(agent(...), timeout=N)` overrides `default_agent_timeout`.
- FR12: **Checkpoint Configuration** -- `[runtime]` section in `dagent.toml` for `default_agent_timeout`, `shutdown_grace_period`.

### Nice to Have (P2)
- FR13: **Checkpoint Pruning** -- Automatic cleanup of old checkpoint data based on retention policy.

## Non-Functional Requirements

### Performance
- COW checkpoints add minimal overhead: only changed pages are copied
- Transparent retry backoff starts at 1 second, doubles to a maximum of 60 seconds
- Checkpoint storage uses local disk (SQLite); no network overhead

### Security & Privacy
- Checkpoint data is stored locally -- it contains agent state including prompt content
- Tool restrictions are enforced at the runtime level before `@python def` execution
- Allow/deny lists use glob patterns for flexibility

### Usability
- Operators never need to modify agent code to add reliability or security
- `dagent resume` is a single command with clear output
- Tool restriction violations produce clear error messages indicating which rule was matched

### Data Integrity
- Checkpoints are taken at instruction boundaries -- always in a clean, consistent state
- On recovery, data store is restored to the last checkpoint snapshot -- no partial state
- At most one instruction's worth of work is lost (acceptable: smallest unit of meaningful progress)

## User Interface & Experience

### Key Screens/Views
1. **CLI**: `dagent resume <run-id>` output showing restored state and continuation
2. **CLI**: `dagent runs --resumable` listing runs with their checkpoint state and resume safety posture
3. **Error Output**: Tool restriction violation with the rule that matched

### User Flows
1. Configure `dagent.toml` with LLM settings, timeouts, and tool restrictions
2. Run agent normally -- transparent retry and checkpoints happen automatically
3. If agent is suspended (LLM outage) or crashes, run `dagent resume <run-id>`
4. Agent continues from last checkpoint

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Stateful Agents](../stateful-agents/PRD.md) (state machines for checkpoints), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (channels and memory for checkpoint capture), [Core Language](../core-language-single-agent/PRD.md) (Python interop for tool restrictions)
- **Enables**: [Studio v1](../studio-v1/PRD.md) (checkpoint controls in Run mode), [Testing Framework](../testing-framework/PRD.md) (checkpoint infrastructure)
- **Integrations**: SQLite (WAL mode for COW), Claude Agent SDK (for LLM call routing)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, operators
- **Data**: None required
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Transparent retry handles 429 and 5xx without agent awareness
- [ ] Persistent unavailability triggers checkpoint-and-suspend after configured timeout
- [ ] `dagent resume` restores a suspended agent and continues successfully
- [ ] `dagent resume` restores an agent after simulated process crash
- [ ] Tool allow/deny lists correctly block restricted operations
- [ ] Denied tool operations produce clear error messages
- [ ] COW checkpoints are efficient (measured by checkpoint overhead relative to instruction time)
- [ ] Resumed agent has correct state machine position, context, memory, and channel state

### Test Scenarios
1. Simulate LLM 429 response -- verify transparent retry with backoff
2. Simulate sustained LLM outage -- verify checkpoint-and-suspend
3. Resume from checkpoint -- verify state continuity
4. Simulate process crash mid-run -- verify resume from last checkpoint
5. Configure file_write deny list -- verify denied operation raises error
6. Configure shell allow list -- verify only allowed commands execute
7. Write to a `.dg` file -- verify default deny blocks it

### Launch Criteria
- Resume works reliably for single-agent and multi-agent runs
- Transparent retry handles all documented transient error codes
- Tool restrictions block denied operations without affecting allowed ones

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: LLM Gateway, checkpoint/resume, security v1
- **Phase 2 (Later)**: MicroVM isolation (Phase 9 PRD)

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Early adopters running production workloads

### Launch Blockers
- Checkpoint/resume must work correctly for multi-agent runs with channels and shared memory
- Transparent retry must not cause agent-visible side effects
- Tool restrictions must not break legitimate agent operations

## Open Questions

- [ ] Checkpoint storage format and location (alongside trace files or separate?)
- [ ] Whether checkpoint data should be encrypted at rest
- [ ] Exact backoff parameters for transparent retry (initial delay, max delay, jitter)

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Checkpoint state is too large for complex multi-agent runs | Medium | Medium | COW minimizes size; monitor and optimize |
| Resume from checkpoint produces different results due to non-deterministic Python functions | High | Medium | Document as agent author responsibility; idempotency advisor skill |
| Tool restrictions are too coarse (glob patterns) for complex policies | Medium | Low | Glob patterns cover most cases; microVM isolation in Phase 9 for advanced needs |
| LLM provider changes error codes, bypassing transparent retry | Low | Low | Monitor and update error code handling |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (prerequisite), [MicroVM Isolation](../microvm-isolation/PRD.md) (advanced security)
- **HLD Sections**: Quality Attributes (Reliability, Security, Data Integrity)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/reliability-crash-recovery/PRD.md`
3. Place the design at: `architecture/in_development/dagent/reliability-crash-recovery/DESIGN.md`
4. The design will detail LLM Gateway architecture, checkpoint format and storage, COW implementation, resume protocol, and tool restriction enforcement
