# Agent Designer v1 (Conversational Agent Creation) - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable domain experts to create working agent programs through natural language conversation, where the Agent Designer elicits requirements, proposes state machines, generates `.dg` files and records, and produces tests -- closing the loop from "I want an agent that does X" to a running agent program.

**Problem**: Domain experts -- the primary audience for Dagent -- cannot write `.dg` files manually. External coding agents (Claude Code, Cursor) have no `.dg` training data because the language is new. There is no path from a domain expert's idea to a working agent that stays within the Dagent ecosystem.

**Solution**: Build an AI-powered Agent Designer that is itself a multi-agent dagent program running on the Dagent runtime. It converses with the domain expert, proposes architectures visually in Studio, generates complete `.dg` files, and validates them against the compiler. It dogfoods the framework, proving that Dagent can build its most important feature.

**Success Metric**: A domain expert opens Studio, describes a support bot in natural language, the Agent Designer generates a working `.dg` file with records and state machine, and the domain expert runs it and observes execution visually -- all without writing code.

## Context & Motivation

### Background
Dagent is designed for domain experts who understand workflows but do not write code. However, without the Agent Designer, these users cannot create agents. The Agent Designer bridges this gap by providing a conversational interface that translates natural language requirements into working `.dg` files. It is the "killer feature" that makes Dagent accessible to its target audience.

The Agent Designer is also the first non-trivial user of Dagent itself. Building it exercises multi-agent orchestration, state machines, channels, shared memory, prompt blocks with structured output, and the testing framework. If the Designer cannot be built effectively in Dagent, it signals a problem with the framework.

### User Needs
- Domain experts need to describe desired agent behavior in natural language and get a working agent
- Domain experts need to see the proposed state machine as a visual graph while discussing it
- Domain experts need to review generated records in a readable format (not raw code)
- Domain experts need to run the generated agent immediately and iterate based on observed behavior
- Domain experts need to modify existing agents conversationally, not by editing code

### Business Goals
- Unlock the primary target audience (non-developers) for Dagent adoption
- Solve the bootstrapping problem: no `.dg` training data exists, so the Designer provides the authoring capability
- Demonstrate Dagent's value proposition by dogfooding the framework
- Reduce the minimum viable Studio to: conversation panel + read-only graph + run mode

### Parent HLD Context
This feature implements Feature 19 of the [Dagent](../../HLD.md) architecture (Phase 5):
- **HLD Sections**: Agent Designer (full section under Observability, Debugging, and Development Environment)
- **Architecture Components**: Agent Designer (Requirements Elicitor, Architect, Record Designer, Prompt Crafter, Test Generator, Reviewer sub-agents)
- **Technical Constraints**: Itself a dagent running on the runtime; separate process from Studio communicating via RPC; CLI-first development approach (`dagent design`); DSL grammar as prompt context; compiler as validation backend

## Objectives & Success Criteria

### Primary Objectives
1. Domain experts can describe desired agent behavior in natural language and receive a working `.dg` file
2. The Designer proposes state machines rendered visually in Studio in real-time
3. The Designer generates records with semantic comments, prompt blocks, and `@python def` blocks
4. The Designer validates generated code against the compiler and iterates on errors automatically
5. Domain experts can modify existing agents conversationally

### Success Metrics
- From description to running agent in under 30 minutes for a support bot-complexity workflow
- Generated `.dg` files compile without errors on first or second attempt (compiler validation loop)
- Domain expert can understand the generated state machine by looking at the Studio graph
- Generated records have meaningful semantic comments usable as LLM output instructions
- Modifying an existing agent preserves its working behavior while adding the requested change

### Out of Scope
- Test generation beyond basic Level 1 and Level 2 tests (full Testing Framework PRD covers this)
- Agent Designer v2 features: diff view for proposed changes, reflection system integration, visual editing integration (Phase 8)
- Manual code editing in Studio (Studio v2/v3)

## Target Users

### Primary Users
- **Domain Expert (Agent Creator)**: Operations staff, analysts, researchers, business specialists who know what agent they want but cannot write code. They describe requirements conversationally and review visual output.
- **Domain Expert (Agent Modifier)**: Same profile, but working with an existing agent. They describe desired changes and review diffs.

### User Scale
Single-user, local interaction. One Designer session at a time.

## User Stories & Use Cases

### User Story 1: Create a New Agent from Scratch
**As a** domain expert
**I want to** describe what my agent should do in natural language
**So that** I get a working `.dg` file without writing code

**Acceptance Criteria**:
- [ ] I can open Studio and select "New Agent" to start a conversation
- [ ] The Designer asks clarifying questions about triggers, failure conditions, data structures
- [ ] The Designer proposes a state machine rendered on the Studio canvas
- [ ] The Designer generates a complete `.dg` file with records, enums, agents, and prompts
- [ ] The generated file compiles successfully (Designer validates with compiler)
- [ ] I can run the agent immediately from Studio

### User Story 2: Review and Refine a Proposed Design
**As a** domain expert
**I want to** see the proposed state machine as a visual graph and request changes in natural language
**So that** I can iterate on the design until it matches my requirements

**Acceptance Criteria**:
- [ ] State machine appears on the Studio canvas as the Designer proposes it
- [ ] I can say "add a priority interrupt" and the Designer modifies the graph and code
- [ ] I can say "move the KB lookup before the diagnosis prompt" and the Designer restructures
- [ ] I can say "add a loop limit of 5" and the Designer adds the constraint
- [ ] Changes are shown in context (which states/transitions were affected)

### User Story 3: Understand the Generated Records
**As a** domain expert
**I want to** review data structures in plain language
**So that** I can verify the agent will work with the right data

**Acceptance Criteria**:
- [ ] Records are presented with field names, types, and descriptions in readable format
- [ ] Enum values are listed with their descriptions (from semantic comments)
- [ ] I can request changes like "add an 'urgency' field to the Ticket record"
- [ ] The Designer regenerates the record and updates all references

### User Story 4: Modify an Existing Agent
**As a** domain expert
**I want to** describe changes to an existing agent in natural language
**So that** I can evolve agents as business rules change

**Acceptance Criteria**:
- [ ] The Designer loads the existing `.dg` file and renders it visually
- [ ] I can describe desired changes in natural language
- [ ] The Designer proposes modifications and explains what changed
- [ ] Existing behavior is preserved unless I specifically request changes
- [ ] Tests are updated or added for the changed behavior

### User Story 5: Use the Designer from CLI
**As a** developer or domain expert without a browser
**I want to** create agents via CLI conversation
**So that** I can bootstrap projects without Studio

**Acceptance Criteria**:
- [ ] `dagent design` starts an interactive conversational design session in the terminal
- [ ] `dagent design --from requirements.md` seeds the conversation from a document
- [ ] Generated `.dg` files are written to disk
- [ ] Compiler validation happens automatically

### Use Case 1: Create a Support Bot
**Primary Actor**: Domain expert (operations manager)
**Preconditions**: None
**Main Flow**:
1. Expert opens Studio, selects "New Agent"
2. Types: "I want a support bot that triages tickets, tries to diagnose the issue, and escalates to a human after 3 failed attempts"
3. Designer asks: "What triggers a failure? Customer dissatisfaction or inability to find a KB match?"
4. Expert answers: "When the bot can't find a matching solution in the knowledge base"
5. Designer asks: "Should the bot handle priority changes mid-conversation?"
6. Expert answers: "Yes, critical tickets should be escalated immediately"
7. Designer proposes state machine: greeting -> diagnosing -> solving/escalating -> done, with priority interrupt
8. Graph appears on Studio canvas with states and transitions
9. Expert reviews and says: "Add a confirmation step before closing"
10. Designer adds `confirming` state between `solving` and `done`
11. Designer generates records (Ticket, AgentResponse, EscalationRequest), prompts, and `@python def` stubs
12. Expert reviews records in readable format
13. Designer validates with compiler, fixes any issues
14. Expert clicks "Run" and observes the bot in action

**Postconditions**: Working `support_bot.dg` file with records, state machine, prompts, and `@python def` stubs

## Functional Requirements

### Must Have (P0)
- FR1: **Conversational Interface** -- Chat panel in Studio where the domain expert types natural language and the Designer responds. Supports multi-turn conversation with clarifying questions.
- FR2: **Requirements Elicitation** -- Designer asks structured clarifying questions: triggers, failure conditions, data structures, edge cases, integration points. Synthesizes answers into a requirements summary displayed alongside the conversation.
- FR3: **State Machine Proposal** -- Designer proposes state machines rendered on the Studio canvas in real-time. States as nodes, transitions as edges. Rationale explained for each design choice.
- FR4: **Record Generation** -- Designer generates record and enum definitions with semantic comments. Presented in a readable format (field names, types, descriptions) not raw code.
- FR5: **Prompt Crafting** -- Designer writes `instructions:` blocks for each prompt, wiring in correct record references and context variables.
- FR6: **`@python def` Generation** -- Designer generates complete `@python def` blocks for small inline functions and `@python:` import blocks for existing libraries.
- FR7: **Compiler Validation Loop** -- After generating `.dg` code, Designer invokes the compiler to validate. On parse errors, Designer automatically iterates to fix issues.
- FR8: **Iterative Refinement** -- Domain expert requests changes in natural language. Designer modifies code and updates the visual graph.
- FR9: **File Persistence** -- `.dg` file is written at checkpoint moments: when user triggers a run, explicitly saves, or after auto-save delay. The `.dg` file is the source of truth.
- FR10: **Modify Existing Agents** -- Designer loads existing `.dg` files, renders them, and accepts change requests. Preserves existing behavior unless changes are requested.
- FR11: **CLI Access** -- `dagent design` for interactive CLI conversation. `dagent design --from requirements.md` for seeding from a document.
- FR12: **Process Isolation** -- Designer runs as a separate process from Studio, communicating via RPC (JSON-RPC over local socket). Designer crashes do not affect Studio.
- FR13: **DSL Grammar as Context** -- Core DSL syntax included in Designer's prompts. Extended constructs in KB-indexed reference.

### Should Have (P1)
- FR14: **Basic Test Generation** -- Designer generates Level 1 (deterministic) tests for happy path and key edge cases. Mock definitions for `@python def` stubs.
- FR15: **Requirements Summary** -- Structured requirements document displayed alongside the conversation, updated as new information is gathered.
- FR16: **Multi-File Project Generation** -- For complex agents, Designer generates orchestrator + sub-agent files with correct imports.

### Nice to Have (P2)
- FR17: **Level 2 Test Generation** -- Designer generates prompt unit tests with `capture_prompt` assertions.
- FR18: **Template Library** -- Pre-built agent templates (support bot, research team, pipeline) that the Designer can customize.

## Non-Functional Requirements

### Performance
- Designer response time: < 30 seconds for a design proposal, < 10 seconds for a clarifying question
- Compiler validation: < 5 seconds per iteration
- Graph rendering update: < 1 second after Designer proposes a change

### Security & Privacy
- Designer conversations are stored locally only
- Generated `.dg` files are local files

### Usability
- No programming knowledge required to use the Designer
- Visual graph makes agent structure comprehensible without reading code
- Records are presented in a form-like view, not as raw source code
- Clarifying questions are specific and actionable, not open-ended

### Reliability
- Process isolation ensures Studio remains stable even if the Designer crashes
- Compiler validation catches syntax errors before the user runs the agent
- Auto-save prevents loss of generated work

## User Interface & Experience

### Key Screens/Views
1. **Conversation Panel**: Chat interface for natural language interaction with the Designer
2. **Requirements Summary**: Structured summary of gathered requirements, updated live
3. **Agent Graph**: Read-only visual state machine rendered on the Studio canvas
4. **Record View**: Readable presentation of generated records with fields, types, and descriptions
5. **Code Preview**: Generated `.dg` code (read-only) for users who want to see the source

### User Flows
1. **Create new agent**: New Agent -> Describe -> Answer questions -> Review graph -> Refine -> Review records -> Run
2. **Modify existing agent**: Open Agent -> Describe change -> Review proposed modification -> Approve -> Run
3. **CLI creation**: `dagent design` -> Describe -> Answer questions -> Generated files written to disk -> `dagent run`

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (Designer is itself a multi-agent dagent), [Studio v1](../studio-v1/PRD.md) (needs graph rendering, RPC protocol)
- **Enables**: [Testing Framework](../testing-framework/PRD.md) (Designer generates tests), [Studio Maturity](../studio-maturity/PRD.md) (Agent Designer v2)
- **Integrations**: Dagent runtime (Designer runs as a dagent), Dagent compiler (validation loop), Studio (visual rendering)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, domain expert users
- **Data**: DSL grammar specification for prompt context
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Domain expert can describe a support bot and get a working `.dg` file
- [ ] Generated `.dg` file compiles without errors
- [ ] State machine is rendered on Studio canvas during conversation
- [ ] Records are presented in a readable, non-code format
- [ ] Iterative refinement changes the code and updates the graph
- [ ] Modifying an existing agent preserves unchanged behavior
- [ ] CLI mode (`dagent design`) produces the same quality output
- [ ] Designer process crash does not affect Studio
- [ ] Compiler validation loop automatically fixes at least common syntax issues

### Test Scenarios
1. Create a 3-state support bot from natural language description
2. Request addition of a priority interrupt to an existing bot
3. Generate records with semantic comments and verify they compile
4. Trigger a compiler error in generated code and verify Designer self-corrects
5. Kill the Designer process and verify Studio remains operational
6. Use CLI mode to create an agent without Studio
7. Load an existing `.dg` file and request a modification

### Launch Criteria
- Support bot creation workflow works end-to-end (description to running agent)
- Compiler validation loop successfully handles common generation errors
- CLI mode is functional for users without browsers

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: Conversational creation, state machine proposal, record generation, prompt crafting, compiler validation, CLI mode
- **Phase 2 (Agent Designer v2)**: Diff view for modifications, reflection system integration, visual editing integration

### Target Audience
- **Alpha**: Framework creator/team (dogfooding)
- **Beta**: Domain experts in pilot organizations

### Launch Blockers
- Multi-agent orchestration must be working (Designer is itself a multi-agent dagent)
- Studio v1 must be working (graph rendering, RPC)
- DSL grammar must be stable enough for the Designer's prompt context

## Open Questions

- [ ] Exact partitioning between in-prompt core DSL syntax and KB-indexed reference
- [ ] How much of the DSL grammar specification to include vs. rely on examples
- [ ] Whether the Designer should explain its design decisions or just propose them
- [ ] Conversation persistence: should Designer sessions be resumable across Studio restarts?

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| LLM generates syntactically invalid `.dg` code frequently | High | Medium | Compiler validation loop; constrain generation with examples; iterate on prompt engineering |
| Domain expert requirements are too vague for the Designer to act on | Medium | Medium | Structured clarifying questions; requirement templates; example-based elicitation |
| Designer's multi-agent architecture is too complex for the current runtime | High | Low | CLI-first approach validates runtime capabilities before Studio integration |
| DSL grammar changes break the Designer's prompt context | Medium | Medium | Version-lock the grammar context; update when DSL changes |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (prerequisite), [Studio v1](../studio-v1/PRD.md) (prerequisite), [Testing Framework](../testing-framework/PRD.md) (Designer generates tests), [Studio Maturity](../studio-maturity/PRD.md) (Designer v2)
- **HLD Sections**: Agent Designer (full section), Target Audience & Positioning

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/agent-designer-v1/PRD.md`
3. Place the design at: `architecture/in_development/dagent/agent-designer-v1/DESIGN.md`
4. The design will detail the Designer's sub-agent architecture, prompt engineering strategy, compiler integration, Studio RPC protocol, and CLI mode implementation
