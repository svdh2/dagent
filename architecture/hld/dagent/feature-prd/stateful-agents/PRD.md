# Stateful Agents & Multi-Turn Conversations - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable users to build agents that progress through named states with a context dictionary, maintain conversational memory across multiple LLM interactions, and organize multi-file projects with an import system.

**Problem**: Simple run-to-completion agents cannot handle complex, multi-step workflows like customer support conversations, diagnostic flows, or content pipelines that require tracking progress, maintaining context, and reacting differently based on accumulated information.

**Solution**: Add state machines (named states with transitions and a shared context dictionary), prompt context (persistent multi-turn LLM memory with overflow compaction), a cross-file import system, and structured tracing -- enabling complex single-agent workflows that maintain conversation context across states.

**Success Metric**: A user can write the Support Bot example (HLD Example 3, minus channels/interrupts) -- a stateful agent that greets a customer, diagnoses issues across multiple conversational turns, and resolves or escalates based on accumulated context.

## Context & Motivation

### Background
Phase 1 delivers single-agent, run-to-completion programs. But many real-world agent workflows require multi-step progression: a support bot moves through greeting, diagnosis, resolution, and escalation. Each step depends on what happened before. The agent needs to remember what the customer said, what was tried, and what failed. Without state machines and persistent prompt context, these workflows are impossible to express clearly.

### User Needs
- Agent authors need named states to make multi-step behavior explicit and inspectable
- Domain experts need to see which state an agent is in and understand the flow as a flowchart
- Agents need multi-turn LLM memory so the model remembers prior conversation turns
- Agent projects need to be organized across multiple files with clear dependencies
- Developers need post-mortem debugging via structured trace files

### Business Goals
- Enable the support bot use case -- the most common and compelling agent pattern
- Demonstrate that Dagent can express complex agent behavior readably
- Provide tracing infrastructure that will power Studio, testing, and reflection in later phases
- Support multi-file projects for real-world agent development

### Parent HLD Context
This feature implements Phase 2 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Functional Requirements (Intra-Agent Control Flow -- state machines), DSL Examples (Example 3 minus channels/interrupts), Memory and Learning Model (Context Overflow and Compaction)
- **Architecture Components**: Runtime Engine (state machine execution), Compiler (import resolution), Trace/Observability
- **Technical Constraints**: State transitions are checkpoint boundaries; prompt context persists across states but is ephemeral (not stored in memory); context dictionary accessible to all states

## Objectives & Success Criteria

### Primary Objectives
1. Users can define state machines with named states, transitions, and a shared context dictionary
2. Users can maintain multi-turn LLM conversations via named `prompt_context` that persists across states
3. Users can organize agent projects across multiple `.dg` files with explicit imports
4. Users can review structured trace files for post-mortem debugging

### Success Metrics
- Support Bot example (Example 3 minus channels/interrupts) runs end-to-end with correct state progression
- Prompt context maintains conversation history across multiple `prompt()` calls within the same agent instance
- Context overflow triggers compaction (custom or default) without data loss for current turn
- Import system catches missing imports and circular dependencies at parse time
- Trace files contain all state transitions, prompt I/O, and costs in structured JSON Lines format

### Out of Scope
- Channels, `emit`, `await` (Phase 3 -- Multi-Agent Orchestration PRD)
- Interrupts and lifecycle management (Phase 3)
- Agent spawning (`spawn_and_wait`, `spawn_concurrent`) (Phase 3)
- Operational memory (Phase 3)
- Knowledge base (Phase 7)
- Studio visualization of traces (Phase 5)

## Target Users

### Primary Users
- **Agent Author**: Writes multi-step agent workflows with state machines and conversational LLM interactions
- **Domain Expert (Reviewer)**: Reads state machine definitions as flowcharts -- `state greeting:` -> `transition diagnosing` is immediately comprehensible
- **Debugging Developer**: Reviews trace files to understand what happened during a run

### User Scale
Early adopters building more complex single-agent workflows. Single-user, single-machine.

## User Stories & Use Cases

### User Story 1: Build a Multi-Step Agent
**As an** agent author
**I want to** define named states with transitions and a shared context dictionary
**So that** my agent can progress through a multi-step workflow with explicit, inspectable behavior

**Acceptance Criteria**:
- [ ] I can define `state name:` blocks within an agent
- [ ] I can use `transition state_name` to move between states
- [ ] I can define a `context:` dictionary shared across all states
- [ ] I can read and write context values via `ctx.field` syntax
- [ ] Terminal states (with `return`) end the agent

### User Story 2: Maintain Conversation Context
**As an** agent author
**I want to** create a named prompt context that persists across multiple LLM calls
**So that** the LLM remembers what was said earlier in the conversation

**Acceptance Criteria**:
- [ ] I can define `prompt_context` with system instructions
- [ ] I can call `prompt(context_name):` to use the named context
- [ ] The prompt context accumulates message pairs (sent + received) across calls
- [ ] Prompt context persists across state transitions within the same agent instance
- [ ] Prompt context is discarded when the agent completes

### User Story 3: Handle Context Overflow
**As an** agent author
**I want to** define custom compaction rules or rely on default compaction
**So that** long conversations do not exceed the LLM's token budget

**Acceptance Criteria**:
- [ ] When total context exceeds the token budget, compaction runs automatically
- [ ] Custom `compact:` sub-prompts allow author-defined summarization
- [ ] Default compaction keeps recent messages and summarizes older ones
- [ ] Current turn interpolated data is never compacted
- [ ] Compaction is transparent to the agent logic

### User Story 4: Organize a Multi-File Project
**As an** agent author
**I want to** split records, enums, and agent definitions across multiple `.dg` files
**So that** my project is organized and dependencies are explicit

**Acceptance Criteria**:
- [ ] I can use `import name from ./path.dg` to import records, enums, and agents
- [ ] Records defined in the same file are automatically available without import
- [ ] Missing imports produce clear compile errors with suggestions
- [ ] Circular import dependencies are detected at parse time

### User Story 5: Debug a Failed Run
**As a** developer
**I want to** review a structured trace file after a run completes or fails
**So that** I can understand what happened at each step

**Acceptance Criteria**:
- [ ] Trace files are written in JSON Lines format with event types and payloads
- [ ] Every trace event includes timestamp, agent ID, and source location (file:line:column)
- [ ] State transitions, prompt requests/responses, and errors are all recorded
- [ ] Token counts, latency, and cost are recorded per prompt call
- [ ] Trace files are stored in `.dagent/traces/` by default

### Use Case 1: Customer Support Bot (Simplified)
**Primary Actor**: Agent author
**Preconditions**: Customer ticket data available
**Main Flow**:
1. Agent starts in `greeting` state, calls LLM with prompt context to greet customer
2. Transitions to `diagnosing` state
3. In `diagnosing`, receives simulated customer input (via function call, not channels), calls LLM with conversation context and KB results
4. Based on LLM diagnosis, transitions to `solving`, `escalating`, or loops back to `diagnosing`
5. In terminal state (`done`), returns resolution

**Postconditions**: Resolution string returned; trace file captures full state progression
**Alternative Flows**:
- Diagnosis fails 3 times: agent transitions to `escalating`
- LLM call fails: `try/recover` provides fallback response

## Functional Requirements

### Must Have (P0)
- FR1: **State Machine** -- `state name:` blocks within an agent. `transition state_name` to move between states. States execute their body then require a transition or return.
- FR2: **Context Dictionary** -- `context:` block at agent level defining initial values. Accessible via `ctx.field` in all states. Can contain any Dagent value type.
- FR3: **Prompt Context** -- `prompt_context` definition with system instructions and `{}` interpolation. `prompt(context_name):` syntax to use it. Accumulates message pairs. Persists across states. Discarded on agent completion.
- FR4: **Context Overflow & Compaction** -- Token budget detection. Custom `compact:` sub-prompts. Default compaction: keep recent N messages, summarize older ones. Current turn data is never compacted.
- FR5: **Import System** -- `import name1, name2 from ./path.dg` syntax. Imports agents, records, and enums. Same-file definitions auto-available. Parse-time resolution with clear errors on missing/circular imports.
- FR6: **Tracing v1** -- JSON Lines trace files with events: `state_transition`, `prompt_request`, `prompt_response`, `error`. Each event carries timestamp, agent ID, source location (file:line:column). Stored in configurable directory.
- FR7: **State Transition with Parameters** -- `transition state_name(param)` for passing data to the next state (as shown in Example 4 `publishing(review)`).

### Should Have (P1)
- FR8: **Trace CLI** -- `dagent trace list` and `dagent trace <run-id>` for browsing traces from the command line.
- FR9: **Compaction Configuration** -- `[compaction]` section in `dagent.toml` for default strategy, recent message count, summary max tokens.
- FR10: **Trace Cost Tracking** -- Per-prompt cost breakdown (model, tokens, cost) aggregated in the trace summary.

### Nice to Have (P2)
- FR11: **Trace filtering** -- CLI options to filter trace events by type, state, or time range.

## Non-Functional Requirements

### Performance
- State transitions add negligible overhead (context dictionary copy is lightweight)
- Prompt context history lookup is O(1) -- it is an ordered list in memory
- Trace writing is append-only and does not block agent execution

### Security & Privacy
- Trace files may contain prompt payloads (configurable: `include_prompt_payloads = true/false`)
- Trace files are stored locally; no remote transmission

### Usability
- State machines read as flowcharts: `state greeting:` -> `transition diagnosing` is comprehensible to domain experts
- Context dictionary fields are visible and inspectable at any point in a trace
- Import errors suggest the correct file or name when a typo is detected

### Reliability
- Trace files are flushed after each event to survive crashes
- Compaction never loses current turn data

## User Interface & Experience

### Key Screens/Views
1. **CLI Progress Output**: Now includes state transition events (e.g., `[support_bot] state: greeting`, `[support_bot] state: diagnosing`)
2. **Trace Files**: JSON Lines files browsable with `dagent trace` CLI or any JSON viewer

### User Flows
1. Write multi-file `.dg` project with imports, records, and a stateful agent
2. Run with `dagent run agent.dg --input '{...}'`
3. Observe state transitions in CLI output
4. On completion or failure, review trace file for detailed event-by-event analysis

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Core Language & Single-Agent Execution](../core-language-single-agent/PRD.md) (Phase 1)
- **Enables**: [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (needs state machines), [Studio v1](../studio-v1/PRD.md) (needs traces), [Reliability & Crash Recovery](../reliability-crash-recovery/PRD.md) (checkpoints at state transitions)
- **Integrations**: Claude Agent SDK for LLM calls (with token counting for compaction)

### Business Dependencies
- **Stakeholders**: Framework creator/architect
- **Data**: None required
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Support Bot example (Example 3 minus channels/interrupts) runs end-to-end with correct state progression
- [ ] Prompt context accumulates across 5+ turns and the LLM correctly references earlier messages
- [ ] Context overflow triggers compaction; post-compaction prompt fits within token budget
- [ ] Custom `compact:` sub-prompt produces a meaningful summary
- [ ] Import system resolves cross-file records and agents
- [ ] Circular imports produce a clear compile error
- [ ] Trace file contains all state transitions, prompt I/O, and costs
- [ ] Trace events have correct source locations pointing to `.dg` lines

### Test Scenarios
1. Run a 3-state agent and verify state transitions in trace
2. Run a 10-turn conversation and verify prompt context growth and compaction
3. Import a record from another file and verify parse-time resolution
4. Create a circular import and verify error message
5. Run with `compact:` and verify only old messages are summarized
6. Verify trace file structure matches the documented event schema

### Launch Criteria
- Support Bot (simplified) works end-to-end
- Trace files are reliably written and parseable
- Import system handles real project structures

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: State machines, prompt context, imports, tracing
- **Phase 2 (Next)**: Channels, interrupts, agent spawning (Multi-Agent Orchestration PRD)

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Early adopter agent authors building conversational agents

### Launch Blockers
- State machine execution must be correct (no skipped states, no lost context)
- Prompt context must correctly handle token budgets
- Trace format must be stable enough for Studio to consume later

## Open Questions

- [ ] Exact token counting strategy (tiktoken? Claude API token count response?)
- [ ] Whether `prompt_context` should support explicit clearing/resetting by the agent author
- [ ] Trace file naming convention and rotation policy

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Token counting inaccuracy causes premature or late compaction | Medium | Medium | Use conservative estimates; allow configurable safety margin |
| Compaction loses important context | High | Low | Current turn is sacred; custom `compact:` gives authors control |
| Trace files grow very large for long runs | Medium | Medium | Configurable retention, max size, and prompt payload inclusion |
| Import system complexity for large projects | Medium | Low | Keep imports simple and explicit; defer advanced module features |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Core Language](../core-language-single-agent/PRD.md) (prerequisite), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (next phase)
- **HLD Examples**: Example 3 (Support Bot) is the validation target (simplified version without channels/interrupts)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/stateful-agents/PRD.md`
3. Place the design at: `architecture/in_development/dagent/stateful-agents/DESIGN.md`
4. The design will detail state machine execution semantics, prompt context data structures, compaction algorithms, and trace format specification
