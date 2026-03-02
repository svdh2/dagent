# Dagent Studio v1 (Visual Debugging & Observation) - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Deliver a browser-based development environment where users can visually observe running agents, inspect LLM prompts and responses, browse traces and memory, and understand agent behavior through an animated state machine graph.

**Problem**: CLI output provides only high-level progress information. When an agent misbehaves, developers and domain experts have no visual tools to understand what happened -- which state the agent was in, what the LLM was asked, what it returned, and why a particular branch was taken. Trace files (JSON Lines) are not human-friendly for exploration.

**Solution**: Deliver Studio v1 -- a FastAPI backend + React frontend served locally by `dagent studio`. Provides read-only agent graph visualization, prompt inspector, trace viewer, timeline, data store browser, and live run mode with WebSocket updates. No editing capabilities in v1 (Agent Designer compensates).

**Success Metric**: A domain expert can open Studio, run an agent, and visually follow its execution through animated state transitions, inspect any prompt call's full context and LLM response, and browse the trace timeline -- all without touching the command line after initial launch.

## Context & Motivation

### Background
Phases 1-4 build a capable runtime, but all interaction happens via CLI and text files. The HLD positions domain experts as the primary audience -- people who understand the domain but not programming. A visual environment is essential for this audience. Studio v1 is the first user-facing milestone: it puts the runtime in the hands of domain experts by making agent behavior visible, inspectable, and comprehensible.

### User Needs
- Domain experts need to see agent behavior as an animated flowchart, not as text logs
- Developers need to inspect full prompt context (after interpolation, schema injection, compaction, reflection enrichment) alongside the LLM response
- Teams need to browse past runs, compare traces, and understand failure patterns
- All users need to browse memory and KB contents without writing queries

### Business Goals
- First user-facing milestone that demonstrates Dagent's value to domain experts
- Provides the visual foundation that Agent Designer (same phase) will use for rendering
- Reduces the barrier to understanding agent behavior from "read JSON Lines" to "look at a graph"
- Establishes the Studio architecture that will evolve through v2 and v3

### Parent HLD Context
This feature implements Feature 18 of the [Dagent](../../HLD.md) architecture (Phase 5):
- **HLD Sections**: Observability, Debugging, and Development Environment (Studio), System Architecture (Studio component)
- **Architecture Components**: Studio (FastAPI backend + React frontend), Trace/Observability
- **Technical Constraints**: FastAPI backend + TypeScript/React frontend; WebSocket for live updates; REST API for trace retrieval; frontend bundled with Python package; runs as local HTTP server; agent processes communicate via RPC (JSON-RPC over local socket)

## Objectives & Success Criteria

### Primary Objectives
1. Users can visually observe a running agent's state progression in real-time
2. Users can inspect any prompt call's full context and LLM response
3. Users can browse past traces with timeline, swim lanes, and event detail
4. Users can browse operational memory and KB contents
5. Users can compare two traces side by side with differences highlighted

### Success Metrics
- Agent graph updates in real-time (< 500ms latency from state transition to visual update)
- Prompt inspector shows full interpolated text, raw LLM response, parsed record, token counts, cost, and latency
- Timeline shows state transitions, prompt calls (with duration bars), sub-agent swim lanes, and channel events
- Data store browser supports all memory scopes and KB collections
- Domain expert can follow a Support Bot run visually without reading any code

### Out of Scope
- Code editing (Studio v2 -- Phase 8)
- Visual state machine editor / drag-and-drop graph editing (Studio v3 -- Phase 8)
- Record editor (Studio v3 -- Phase 8)
- Checkpoint controls (set breakpoints, step, modify state) in v1 -- deferred to Studio v3
- Agent Designer integration is covered in a separate PRD

## Target Users

### Primary Users
- **Domain Expert**: Needs to visually understand agent behavior. Sees the animated state graph as a flowchart. Inspects prompts to understand what the LLM was asked.
- **Developer**: Uses prompt inspector, trace viewer, and timeline for debugging. Needs detailed token counts, costs, and compaction diffs.
- **Operator**: Browses past traces to understand failure patterns. Uses data store browser to inspect memory and KB.

### User Scale
Single-user, local browser. Studio serves on localhost.

## User Stories & Use Cases

### User Story 1: Watch an Agent Run in Real-Time
**As a** domain expert
**I want to** see my agent's states light up as it progresses through its workflow
**So that** I can understand what the agent is doing right now

**Acceptance Criteria**:
- [ ] Active state is highlighted on the graph; completed states are grayed
- [ ] Sub-agents appear as child graphs when spawned
- [ ] Channel connections between agents are shown as edges with event counts
- [ ] Failed agents are marked red; agent completion is visually indicated
- [ ] Updates arrive within 500ms of the actual event

### User Story 2: Inspect a Prompt Call
**As a** developer
**I want to** see exactly what was sent to the LLM and what it returned
**So that** I can debug prompt quality issues

**Acceptance Criteria**:
- [ ] Click any prompt call in the graph or timeline to open the prompt inspector
- [ ] Inspector shows: full instructions text (after interpolation and schema injection), output schema, raw LLM response, parsed record
- [ ] Token counts, latency, and cost are displayed
- [ ] If compaction occurred, a diff view shows before vs. after
- [ ] If reflection enrichment was injected, the injected content is shown separately

### User Story 3: Browse Past Runs
**As an** operator
**I want to** load a past trace and explore it as if it were a live run
**So that** I can understand what happened in a failed or unexpected run

**Acceptance Criteria**:
- [ ] Trace replay renders the agent graph, timeline, and all panels
- [ ] Scrubbing the timeline shows the agent state at any point in time
- [ ] All prompt calls, channel events, and memory operations are inspectable

### User Story 4: Compare Two Runs
**As a** developer
**I want to** compare two traces side by side with differences highlighted
**So that** I can understand why runs diverged

**Acceptance Criteria**:
- [ ] Load two traces in a comparison view
- [ ] Divergent states, transitions, and prompt outputs are highlighted
- [ ] Timeline shows both runs aligned by event type

### User Story 5: Browse Data Stores
**As a** developer
**I want to** browse operational memory paths and KB collections
**So that** I can verify what data agents stored and retrieved

**Acceptance Criteria**:
- [ ] Operational memory: browsable path tree, filterable by scope (agent_run, run, agent, user)
- [ ] Knowledge base: browse collections, run semantic searches, inspect chunks
- [ ] Reflection store: review pending suggestions (if reflection system is active)

### Use Case 1: Debug a Misbehaving Support Bot
**Primary Actor**: Developer
**Preconditions**: Support bot run completed with unexpected escalation
**Main Flow**:
1. Developer opens Studio, loads the trace for the problematic run
2. Timeline shows the state progression: greeting -> diagnosing -> diagnosing -> escalating -> done
3. Developer clicks the second `diagnosing` prompt call
4. Prompt inspector reveals the LLM was given incorrect KB results (empty)
5. Developer checks memory browser -- KB lookup returned no matches
6. Developer identifies the root cause: KB was not indexed for this issue type

**Postconditions**: Developer understands the failure and can fix the KB indexing

## Functional Requirements

### Must Have (P0)
- FR1: **Studio Server** -- `dagent studio` starts a FastAPI backend on a configurable port (default 4200), opens the browser automatically. Frontend is bundled with the Python package (no separate npm install).
- FR2: **Agent Graph (Read-Only)** -- Visual state machine rendering using a graph visualization library. Active state highlighted, completed states grayed. Sub-agents as child graphs. Channel edges with event counts.
- FR3: **Live Run Mode** -- `dagent run --studio agent.dg` or `dagent studio agent.dg` connects Studio to a running agent process via RPC (JSON-RPC over local socket). WebSocket pushes live state updates to the frontend.
- FR4: **Prompt Inspector** -- Click any prompt call to see: full interpolated instructions, output schema, raw LLM response, parsed record, token counts, latency, cost. Compaction diff if applicable. Reflection injections if applicable.
- FR5: **Timeline** -- Horizontal timeline with state transitions, prompt calls (duration bars), sub-agent swim lanes, channel events, memory/KB markers. Click any element to inspect detail.
- FR6: **Trace Viewer** -- Load past traces (from `.dagent/traces/`). Replay as if live. Scrub timeline to inspect state at any point.
- FR7: **Data Store Browser** -- Operational memory: path tree, scope filter. Knowledge base: collection browser, semantic search. Reflection store: pending suggestions list.
- FR8: **Trace Comparison** -- Two traces side by side. Divergent states, transitions, and prompt outputs highlighted.
- FR9: **Process Isolation** -- Agent runs in its own process; Studio connects via RPC. Studio remains stable even if the agent crashes.

### Should Have (P1)
- FR10: **Run Management** -- List past runs, filter by status (completed, failed, suspended), launch new runs from Studio.
- FR11: **Project Navigator** -- File tree showing `.dg` files (read-only in v1), organized by agents and records. Shows import dependencies.
- FR12: **Studio Configuration** -- `[studio]` section in `dagent.toml` for port, auto-open browser.

### Nice to Have (P2)
- FR13: **Dark/Light Theme** -- Theme toggle for the Studio UI.
- FR14: **Export** -- Export trace data, screenshots of agent graph.

## Non-Functional Requirements

### Performance
- Live state updates arrive at the frontend within 500ms of the runtime event
- Trace loading for a 1000-event trace completes in under 2 seconds
- Graph rendering handles agents with up to 20 states and 10 sub-agents smoothly

### Security & Privacy
- Studio runs on localhost only (no remote access by default)
- Prompt payloads in traces may contain sensitive data -- trace inclusion is configurable

### Usability
- Domain experts can use Studio without reading documentation -- the graph is the primary interface
- All detailed information is accessible via click-to-inspect (progressive disclosure)
- No CLI interaction needed after initial `dagent studio` launch

### Reliability
- Studio remains operational even if the observed agent crashes (process isolation)
- Trace files are always loadable even if the run did not complete

## User Interface & Experience

### Key Screens/Views
1. **Dashboard**: List of recent runs with status indicators, quick launch
2. **Agent Graph Panel**: Animated state machine with sub-agent nesting
3. **Prompt Inspector Panel**: Detailed view of a single prompt call
4. **Timeline Panel**: Horizontal event timeline with swim lanes
5. **Data Store Panel**: Memory/KB browser with search
6. **Trace Comparison View**: Side-by-side traces with diff highlighting

### User Flows
1. **Live observation**: `dagent studio agent.dg` -> Watch agent graph animate -> Click interesting events -> Inspect details
2. **Post-mortem debugging**: Open Studio -> Select past trace -> Scrub timeline -> Click failed prompt -> Inspect context and response
3. **Trace comparison**: Select two runs -> Open comparison view -> Identify divergence point

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Stateful Agents](../stateful-agents/PRD.md) (tracing v1 for trace data)
- **Enables**: [Agent Designer v1](../agent-designer-v1/PRD.md) (needs Studio for visual rendering of proposed state machines)
- **Integrations**: FastAPI (backend), React + TypeScript (frontend), React Flow or similar (graph visualization), WebSocket (live updates), JSON-RPC (process communication)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, domain expert users
- **Data**: Trace files from prior runs
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] `dagent studio` starts server, opens browser, shows dashboard
- [ ] Running an agent with Studio attached shows live state transitions on the graph
- [ ] Clicking a prompt call opens the inspector with full context, response, and cost
- [ ] Loading a past trace renders the complete timeline and graph
- [ ] Scrubbing the timeline updates the graph to show state at that point
- [ ] Trace comparison highlights differences between two runs
- [ ] Data store browser shows memory paths and KB collections
- [ ] Agent crash does not crash Studio (process isolation)

### Test Scenarios
1. Run a 5-state agent with Studio -- verify all state transitions appear on graph
2. Run a multi-agent orchestration -- verify sub-agents appear as child graphs
3. Load a trace with 500+ events -- verify timeline renders in < 2 seconds
4. Compare two traces of the same agent with different inputs -- verify divergence highlighted
5. Kill the agent process mid-run -- verify Studio remains operational
6. Browse memory after a run with 10+ memory writes -- verify all entries visible

### Launch Criteria
- Studio starts reliably on Linux and macOS
- Live mode updates are perceptibly real-time (< 500ms)
- Domain expert can follow a Support Bot run without assistance

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: Read-only graph, prompt inspector, trace viewer, timeline, data store browser
- **Phase 2 (Studio v2)**: Code editor with syntax highlighting and inline errors
- **Phase 3 (Studio v3)**: Visual state machine editor, checkpoint controls, record editor

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Domain experts and developers using Dagent

### Launch Blockers
- Frontend must be bundled with the Python package (no separate npm install)
- Process isolation must work (agent crash does not crash Studio)
- Live mode must show real-time updates

## Open Questions

- [ ] Exact graph layout algorithm for state machines with many sub-agents
- [ ] Whether trace comparison should support more than 2 traces
- [ ] Graph visualization library choice (React Flow vs. alternatives)
- [ ] RPC protocol details (JSON-RPC message format for live updates)

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| React frontend bundling with Python package is complex | High | Medium | Use well-established patterns (e.g., webpack build into package data) |
| Graph visualization becomes cluttered for large agent hierarchies | Medium | Medium | Collapsible sub-graphs; focus mode on single agent |
| WebSocket latency exceeds 500ms target | Low | Low | Use efficient event serialization; batch small events |
| Frontend technology choices delay development | Medium | Medium | Start with minimal viable UI; iterate |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Stateful Agents](../stateful-agents/PRD.md) (provides traces), [Agent Designer v1](../agent-designer-v1/PRD.md) (uses Studio for rendering), [Studio Maturity](../studio-maturity/PRD.md) (future evolution)
- **HLD Sections**: Observability, Debugging, and Development Environment (Studio)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/studio-v1/PRD.md`
3. Place the design at: `architecture/in_development/dagent/studio-v1/DESIGN.md`
4. The design will detail the FastAPI backend architecture, WebSocket protocol, React frontend component structure, RPC protocol for process communication, and frontend bundling strategy
