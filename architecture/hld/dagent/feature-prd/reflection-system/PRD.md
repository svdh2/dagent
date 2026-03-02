# Reflection System (Continuous Improvement) - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable agents to learn from past runs by analyzing traces and producing three kinds of improvements -- prompt suggestions (user-approved), graph/structural suggestions (user-approved), and automatic context enrichment (opt-in, no per-injection approval).

**Problem**: When an agent run fails or produces weak results, that experience is lost. The same mistakes recur because there is no mechanism for agents to learn from past runs. Prompt wording that consistently produces poor results is never improved. Structural patterns that always fail are never flagged.

**Solution**: Deliver a reflection system that analyzes post-run traces and produces three output channels: prompt improvement suggestions requiring user approval, agent graph improvement suggestions requiring user approval, and opt-in automatic context enrichment that injects relevant past learnings into future prompts.

**Success Metric**: After a failed research run, the reflection system identifies the weak prompt and suggests a specific improvement. After approval, the next run produces better results. With auto-enrichment enabled, a support bot's diagnosis prompt automatically receives relevant learnings from past runs.

## Context & Motivation

### Background
HLD pain point #5 identifies "no memory model for learning" as a fundamental problem with current agent frameworks. Phases 1-6 build a capable, testable runtime. Phase 7 adds the ability for agents to improve over time. The reflection system operates on traces (already collected since Phase 2) and uses the knowledge base (Phase 7) for storing reflections with embeddings.

### User Needs
- Agent authors want prompts that improve based on observed weaknesses
- Agent authors want to be alerted to structural problems (loops that always hit max, states that always fail)
- Agents need to benefit from past experience without manual prompt tuning
- Users want control over what changes are applied (approval workflow for code changes)

### Business Goals
- Differentiate Dagent as a framework where agents get better over time
- Reduce the manual effort of prompt engineering and agent tuning
- Provide a data-driven improvement loop: run -> analyze -> suggest -> approve -> improve
- Maintain determinism by making auto-enrichment opt-in with clear trade-offs

### Parent HLD Context
This feature implements Feature 23 of the [Dagent](../../HLD.md) architecture (Phase 7):
- **HLD Sections**: Memory and Learning Model (Reflection System)
- **Architecture Components**: Reflection System, Trace/Observability, Knowledge Base
- **Technical Constraints**: Three output channels with different approval requirements; auto-enrichment opt-in (`context_injection = false` by default); relevance evaluation via vector similarity + lightweight LLM scoring; determinism trade-off is explicit

## Objectives & Success Criteria

### Primary Objectives
1. Post-run reflection analyzes traces and identifies weak prompts and structural issues
2. Prompt improvement suggestions are presented to the user with before/after diffs
3. Graph improvement suggestions identify structural problems with supporting evidence
4. Auto context enrichment (opt-in) injects relevant past learnings into future prompts
5. Users maintain full control over code changes via approval workflow

### Success Metrics
- Reflection identifies at least one actionable suggestion for runs with known quality issues
- Approved prompt changes are written back to the `.dg` file correctly
- Auto-enrichment injects relevant learnings (validated by reduced error rates on repeated similar inputs)
- `dagent reflect` CLI provides full management: list, apply, prune
- Determinism: control flow remains identical regardless of reflection enrichment (only prompt content changes)

### Out of Scope
- Automated agent rewriting without user approval
- Reflection across different agent types (reflections are per-agent-type)
- Fine-tuning LLM models based on reflections
- Detailed scoring algorithm (deferred to feature design per HLD)

## Target Users

### Primary Users
- **Agent Author**: Reviews and approves prompt/graph suggestions. Enables/disables auto-enrichment. Manages reflections via CLI.
- **Operator**: Monitors reflection output for systemic issues. Prunes stale reflections.

### User Scale
Per-agent-type reflection storage. Bounded by configurable limits (max_reflections_per_agent).

## User Stories & Use Cases

### User Story 1: Improve a Weak Prompt
**As an** agent author
**I want to** receive suggestions for improving prompts that consistently produce weak results
**So that** I can improve agent quality based on data, not guesswork

**Acceptance Criteria**:
- [ ] After a run with weak results, reflection identifies the problematic prompt
- [ ] Suggestion shows: original prompt text, suggested improvement, and reasoning
- [ ] `dagent reflect apply` presents suggestions interactively: apply, skip, or edit
- [ ] Approved changes are written back to the `.dg` file

### User Story 2: Identify Structural Problems
**As an** agent author
**I want to** be alerted when my agent has structural problems (loops that always hit max, states that always fail)
**So that** I can fix fundamental design issues

**Acceptance Criteria**:
- [ ] Reflection analyzes patterns across recent runs (not just the current run)
- [ ] Graph suggestions include: the problem, evidence (which runs, how often), and a suggested fix
- [ ] `dagent reflect apply` presents graph suggestions separately from prompt suggestions

### User Story 3: Benefit from Past Experience Automatically
**As an** agent author
**I want to** opt into automatic context enrichment
**So that** my agent's prompts receive relevant learnings from past runs without manual intervention

**Acceptance Criteria**:
- [ ] `context_injection = true` in `dagent.toml` enables auto-enrichment
- [ ] Before each prompt, relevant reflections are selected by vector similarity
- [ ] A lightweight LLM call scores top-K candidates for relevance
- [ ] Relevant learnings are appended to the prompt as additional context
- [ ] Injected content is visible in the trace and prompt inspector
- [ ] `context_injection_max_tokens` limits the injected content size

### User Story 4: Configure When Reflection Runs
**As an** agent author
**I want to** configure when reflection runs: always, on failure, on low confidence, or never
**So that** I can balance reflection cost with value

**Acceptance Criteria**:
- [ ] `reflect: when:` in agent definition controls when reflection triggers
- [ ] Options: `always`, `on_failure`, `on_low_confidence`, `never`
- [ ] `confidence_threshold` configures what counts as "low confidence"
- [ ] Default behavior configurable in `dagent.toml` (`default_when`)

### User Story 5: Manage Reflections via CLI
**As an** operator
**I want to** list, apply, and prune reflections from the command line
**So that** I can manage the reflection store without Studio

**Acceptance Criteria**:
- [ ] `dagent reflect list --agent <name>` shows pending and applied reflections
- [ ] `dagent reflect apply` presents suggestions interactively
- [ ] `dagent reflect prune --older-than 60d` removes stale reflections

### Use Case 1: Research Team Prompt Improvement
**Primary Actor**: Agent author
**Preconditions**: Research team agent has run 5 times with consistently weak statistical subtopics
**Main Flow**:
1. Reflection system analyzes traces from recent runs
2. Identifies that the planning prompt never generates statistical subtopics
3. Generates suggestion: add "Include at least one statistical subtopic for quantitative claims" to the planning prompt
4. Author runs `dagent reflect apply`
5. Sees the suggestion with before/after diff
6. Approves the change
7. `.dg` file is updated with the improved prompt
8. Next run produces statistical subtopics

**Postconditions**: Planning prompt improved; future runs benefit from the change

## Functional Requirements

### Must Have (P0)
- FR1: **Post-Run Reflection Trigger** -- After run completion or failure, runtime invokes a reflection prompt on the trace. Configurable via `reflect: when:` in agent definition.
- FR2: **Run Trace Analysis** -- Reflection prompt receives the full run trace (state transitions, prompt I/O, errors, sub-agent results) and produces structured analysis.
- FR3: **Prompt Improvement Suggestions** -- Identifies prompts that produced weak results. Generates before/after text with reasoning. Stored in reflection DB.
- FR4: **Graph Improvement Suggestions** -- Identifies structural problems across recent runs. Generates problem description, evidence, and suggested fix. Stored in reflection DB.
- FR5: **dagent reflect CLI** -- `list`, `apply`, `prune` commands. `apply` presents suggestions interactively (y/n/edit). Approved prompt changes written to `.dg` file.
- FR6: **Reflection Storage** -- SQLite-based storage with embedding vectors. Per-agent-type. Configurable max entries (`max_reflections_per_agent`).
- FR7: **Reflection Configuration** -- `[reflection]` section in `dagent.toml`: `enabled`, `default_when`, `storage_path`, `max_reflections_per_agent`, `context_injection`, `context_injection_max_tokens`.

### Should Have (P1)
- FR8: **Auto Context Enrichment** -- Opt-in (`context_injection = true`). Before each prompt: select candidates by vector similarity, score with lightweight LLM, append relevant learnings. Configurable token budget. Staleness via TTL and usage counters.
- FR9: **Reflection Model Selection** -- Reflection prompts use the same model mechanism as agent prompts. Configurable per-reflection or using a project-wide default.
- FR10: **Trace Cost Attribution** -- All reflection LLM costs (analysis, injection evaluation) recorded in trace with per-prompt breakdowns.
- FR11: **Studio Integration** -- Review pending suggestions in Studio's Data Store Browser. Approve/reject from the UI.

### Nice to Have (P2)
- FR12: **Contradiction Detection** -- Detect when new reflections contradict existing ones.
- FR13: **Reflection Quality Metrics** -- Track how often approved suggestions actually improve subsequent runs.

## Non-Functional Requirements

### Performance
- Post-run reflection analysis completes within 30 seconds for a typical run trace
- Auto-enrichment candidate selection (vector similarity) completes in < 100ms
- Lightweight LLM scoring for relevance adds < 5 seconds per prompt

### Security & Privacy
- Reflection data is stored locally
- Auto-enrichment does not leak data between users (user scope isolation)

### Usability
- Suggestions are presented with clear before/after diffs
- Approval workflow is interactive and skippable
- Auto-enrichment is invisible to the agent author (unless they inspect the trace)

### Determinism
- Control flow is fully deterministic regardless of reflections
- Reflections affect only prompt content (LLM input), not code paths
- Auto-enrichment is opt-in (`context_injection = false` by default)
- Users consciously trade reproducibility for learning when enabling enrichment

## User Interface & Experience

### Key Screens/Views
1. **CLI**: `dagent reflect apply` interactive approval workflow
2. **CLI**: `dagent reflect list` showing pending suggestions
3. **Studio Data Store Browser**: Reflection store with approve/reject buttons
4. **Prompt Inspector**: Shows injected reflection content in a separate section

### User Flows
1. **Prompt improvement**: Run agent -> Reflection runs -> `dagent reflect apply` -> Approve -> Improved `.dg` file
2. **Auto-enrichment**: Enable in config -> Run agent -> Prompts automatically enriched -> Inspect in trace
3. **Manage**: `dagent reflect list` -> Review -> `dagent reflect prune --older-than 60d`

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Stateful Agents](../stateful-agents/PRD.md) (tracing v1 for trace data), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (operational memory for storage patterns), [Knowledge Base](../knowledge-base/PRD.md) (embedding vectors for similarity search)
- **Enables**: [Studio Maturity](../studio-maturity/PRD.md) (Agent Designer v2 integrates with reflection suggestions)
- **Integrations**: LLM (for reflection analysis and relevance scoring), LanceDB (for embedding storage)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, agent authors
- **Data**: Run traces (accumulated from prior runs)
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Post-run reflection produces at least one suggestion for a run with known quality issues
- [ ] `dagent reflect apply` correctly writes approved changes to the `.dg` file
- [ ] Graph suggestions correctly identify a loop that hits max iterations on 4/5 recent runs
- [ ] Auto-enrichment injects relevant learnings into prompts (visible in trace)
- [ ] Auto-enrichment respects token budget (`context_injection_max_tokens`)
- [ ] `context_injection = false` by default -- no enrichment unless opted in
- [ ] Reflection costs appear in trace with per-prompt breakdowns

### Test Scenarios
1. Run an agent with a known weak prompt, verify reflection identifies it
2. Approve a prompt change, verify `.dg` file is updated correctly
3. Run 5 times with a loop that always hits max, verify graph suggestion
4. Enable auto-enrichment, run agent, verify injected content in prompt inspector
5. Set `context_injection_max_tokens = 100`, verify injection stays under budget
6. Verify reflection LLM costs appear in trace

### Launch Criteria
- Prompt suggestions are actionable and accurate for common patterns
- Approval workflow works reliably
- Auto-enrichment produces relevant injections without excessive cost

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: Post-run analysis, prompt suggestions, graph suggestions, CLI management, auto-enrichment (opt-in)
- **Phase 2 (Agent Designer v2)**: Integration with Designer for suggesting modifications

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Agent authors who want data-driven improvement

### Launch Blockers
- Reflection prompts must produce structured, actionable suggestions
- File modification (writing approved changes to `.dg`) must be safe and correct
- Auto-enrichment relevance scoring must be better than random

## Open Questions

- [ ] Detailed algorithm for relevance scoring (thresholds, token budgets, staleness heuristics) -- HLD defers to feature design
- [ ] How to handle contradicting reflections from different runs
- [ ] Whether reflections should be shared across users or strictly per-user
- [ ] Exact format of the reflection prompt (what trace data to include, how to structure the analysis request)

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Reflection suggestions are low-quality or obvious | Medium | Medium | Iterate on reflection prompt engineering; include diverse trace data |
| Auto-enrichment injects irrelevant content, degrading prompt quality | High | Medium | Relevance scoring with LLM; conservative defaults; easy disable |
| Writing changes to `.dg` files introduces syntax errors | High | Low | Parse the modified file after writing; revert on parse failure |
| Reflection cost is too high relative to value | Medium | Medium | Use cheapest model for reflection; configurable trigger conditions |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Knowledge Base](../knowledge-base/PRD.md) (embedding storage), [Stateful Agents](../stateful-agents/PRD.md) (traces), [Studio Maturity](../studio-maturity/PRD.md) (Designer v2 integration)
- **HLD Sections**: Memory and Learning Model (Reflection System)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/reflection-system/PRD.md`
3. Place the design at: `architecture/in_development/dagent/reflection-system/DESIGN.md`
4. The design will detail the reflection prompt structure, relevance scoring algorithm, file modification safety, and auto-enrichment pipeline
