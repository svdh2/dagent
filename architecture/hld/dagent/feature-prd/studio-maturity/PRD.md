# Studio Maturity (Full IDE) - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Evolve Dagent Studio from a read-only observation tool into a full browser-based IDE with code editing, visual state machine editing, checkpoint debugging controls, a record editor, and conversational agent modification via Agent Designer v2.

**Problem**: Studio v1 provides observation and debugging but no editing capabilities. Power users must switch between Studio and an external text editor. Domain experts rely entirely on the Agent Designer for changes. There are no interactive debugging controls (breakpoints, stepping, state modification). The Agent Designer cannot show diffs for proposed changes or integrate with the reflection system.

**Solution**: Deliver Studio v2 (code editor with syntax highlighting, inline errors, autocomplete), Studio v3 (visual state machine editor with bidirectional graph-text sync, checkpoint controls, record editor), and Agent Designer v2 (modify existing agents with diff view, integrate reflection suggestions).

**Success Metric**: A power user can write, edit, run, and debug agents entirely within Studio. A domain expert can modify existing agents conversationally with visual diffs of proposed changes. Checkpoint controls allow stepping through agent execution instruction by instruction.

## Context & Motivation

### Background
Studio v1 (Phase 5) provides read-only observation. The Agent Designer v1 compensates for the lack of manual editing by enabling conversational creation. But as agents mature, users need more control: power users want to edit code directly; domain experts want to see exactly what the Designer changes; debuggers want to pause, inspect, and modify agent state. Studio maturity delivers these capabilities across three incremental releases.

### User Needs
- Power users need a code editor with syntax highlighting, inline errors, and autocomplete
- Power users need a visual state machine editor for drag-and-drop graph creation
- Debuggers need checkpoint controls: breakpoints, stepping, state inspection and modification
- Domain experts need to see diffs when the Agent Designer proposes changes
- Agent authors need a form-based record editor for creating and modifying data structures
- Teams need integration between the reflection system and the Agent Designer

### Business Goals
- Complete the development environment vision: build, edit, run, debug all in one place
- Serve both power users (code/visual editing) and domain experts (Designer with diffs)
- Enable advanced debugging workflows that reduce time-to-fix
- Create the mature, polished IDE experience that justifies Dagent adoption

### Parent HLD Context
This feature implements Phase 8 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Observability, Debugging, and Development Environment (Studio Edit Mode, Agent Designer modifications)
- **Architecture Components**: Studio v2 (CodeMirror), Studio v3 (React Flow), Agent Designer v2
- **Technical Constraints**: CodeMirror for code editing; React Flow for graph editor; bidirectional sync between graph and `.dg` text; `.dg` file remains source of truth

## Objectives & Success Criteria

### Primary Objectives
1. Power users can edit `.dg` files directly in Studio with syntax highlighting and inline errors
2. Power users can create and edit state machines visually with drag-and-drop
3. Debuggers can set breakpoints, step through execution, inspect and modify state
4. Domain experts can see diffs when the Agent Designer proposes changes to existing agents
5. The Agent Designer can integrate reflection system suggestions into proposed modifications

### Success Metrics
- Code editor has feature parity with a basic code editor: syntax highlighting, inline errors, autocomplete, go-to-definition
- Visual graph editor bidirectional sync: editing the graph updates the `.dg` file; editing the file updates the graph
- Checkpoint controls: set breakpoints on any instruction type, step one instruction, inspect/modify context and memory
- Agent Designer v2 shows before/after diffs for code and graph when modifying existing agents
- Reflection suggestions appear in the Designer's modification proposals when relevant

### Out of Scope
- Language Server Protocol (LSP) for external editor integration (future consideration)
- Collaborative editing (multiple users editing the same file)
- Git integration within Studio

## Target Users

### Primary Users
- **Power User (Developer)**: Uses code editor and visual graph editor interchangeably. Sets breakpoints and steps through execution.
- **Domain Expert (Modifier)**: Uses Agent Designer v2 to modify existing agents. Reviews diffs before approving changes.
- **Debugger**: Uses checkpoint controls for advanced debugging of complex agent behavior.

### User Scale
Single-user, local browser. Studio serves on localhost.

## User Stories & Use Cases

### User Story 1: Edit Code in Studio
**As a** power user
**I want to** edit `.dg` files directly in Studio with syntax highlighting and inline errors
**So that** I do not need to switch between Studio and an external editor

**Acceptance Criteria**:
- [ ] CodeMirror-based editor with Dagent DSL syntax highlighting
- [ ] Inline errors from the parser shown as underlines with messages
- [ ] Autocomplete for record fields, enum values, memory paths, agent names
- [ ] Go-to-definition for agents, records, enums, defs (including across imported files)
- [ ] Inline documentation: hover for record comments, memory scope descriptions
- [ ] Side-by-side view: code on the left, visual state machine on the right

### User Story 2: Edit State Machines Visually
**As a** power user
**I want to** create and edit state machines by dragging nodes and drawing connections
**So that** I can design agent structure visually without writing code

**Acceptance Criteria**:
- [ ] Create states as nodes on a canvas
- [ ] Draw transitions by connecting nodes
- [ ] Click a state node to edit its body in the code editor
- [ ] Add/remove interrupt handlers as special nodes
- [ ] See which sub-agents this agent spawns and how they connect via channels
- [ ] Visual editor and `.dg` text are always in sync (bidirectional)
- [ ] `.dg` file remains the source of truth

### User Story 3: Debug with Checkpoint Controls
**As a** debugger
**I want to** set breakpoints, step through execution, and modify agent state
**So that** I can diagnose complex bugs interactively

**Acceptance Criteria**:
- [ ] Set breakpoints on: state transitions, prompt calls, sub-agent spawns, channel events, memory operations
- [ ] At a breakpoint: inspect context dictionary, memory scopes, KB contents, prompt_context history
- [ ] Modify context values, inject memory entries, force channel events
- [ ] Step one instruction at a time, continue to next breakpoint, force a transition, or abort
- [ ] Breakpoints can be set before the run or hot-added during execution

### User Story 4: Edit Records with a Form Editor
**As a** power user or domain expert
**I want to** create and edit records using a form-based interface
**So that** I can define data structures without writing syntax

**Acceptance Criteria**:
- [ ] Add/remove/reorder fields via form controls
- [ ] Set types, defaults, and enum values from dropdowns
- [ ] Edit field comments (LLM output instructions) in a dedicated column
- [ ] Preview how the record will appear to the LLM in a `prompt:` output clause
- [ ] Form updates the `.dg` file; file updates the form

### User Story 5: Modify Agents with Diffs
**As a** domain expert using Agent Designer v2
**I want to** see before/after diffs when the Designer proposes changes
**So that** I can understand exactly what will change before approving

**Acceptance Criteria**:
- [ ] Designer shows code diffs (before/after) for proposed changes
- [ ] Designer shows graph diffs (before/after state machine) for proposed changes
- [ ] Domain expert can approve, reject, or request modifications
- [ ] Existing tests are updated or new tests added for changed behavior

### User Story 6: Leverage Reflection Suggestions in Designer
**As a** domain expert using Agent Designer v2
**I want to** the Designer to incorporate reflection system suggestions when proposing changes
**So that** data-driven improvements are surfaced during agent modification

**Acceptance Criteria**:
- [ ] When modifying an agent with pending reflection suggestions, Designer proposes incorporating them
- [ ] Reflection suggestions are shown in context with the modification
- [ ] Domain expert can accept or reject each suggestion independently

### Use Case 1: Visual Agent Design Session
**Primary Actor**: Power user
**Preconditions**: Empty agent project
**Main Flow**:
1. Open Studio, create new `.dg` file
2. Switch to visual editor, create 4 state nodes (init, process, review, done)
3. Draw transitions between states
4. Click each state to write its body in the code editor
5. Define records using the form editor
6. Side-by-side view shows code and graph in sync
7. Run the agent, set a breakpoint on the `review` state
8. At breakpoint: inspect context, modify a value, continue
9. Agent completes successfully

**Postconditions**: Working `.dg` file created entirely within Studio

## Functional Requirements

### Must Have (P0)
- FR1: **Code Editor (Studio v2)** -- CodeMirror-based editor for `.dg` files. Syntax highlighting, inline parse errors, autocomplete, go-to-definition, hover documentation. Live editing updates the visual graph.
- FR2: **Visual State Machine Editor (Studio v3)** -- React Flow-based drag-and-drop graph editor. Create states as nodes, draw transitions as edges, click nodes to edit body. Bidirectional sync with `.dg` text.
- FR3: **Checkpoint Controls (Studio v3)** -- Set breakpoints on any instruction type. At breakpoints: inspect context, memory, KB, prompt_context. Modify values, inject events, force transitions, step, continue, abort. Hot-add breakpoints during execution.
- FR4: **Record Editor (Studio v3)** -- Form-based view for editing records. Add/remove/reorder fields. Type/default/enum dropdowns. Comment editing column. LLM preview.
- FR5: **Bidirectional Sync** -- Visual graph and `.dg` text always in sync. Edit one, the other updates. `.dg` file is the source of truth.
- FR6: **Agent Designer v2: Diff View** -- Before/after diffs for code and graph when modifying existing agents.
- FR7: **Agent Designer v2: Reflection Integration** -- Incorporate pending reflection suggestions into modification proposals.

### Should Have (P1)
- FR8: **Project Navigator (enhanced)** -- File tree with import dependency visualization, quick file switching.
- FR9: **Side-by-Side View** -- Code editor on the left, visual graph on the right, synchronized.
- FR10: **Test Updates on Modification** -- Agent Designer v2 updates existing tests and adds new tests for changed behavior.

### Nice to Have (P2)
- FR11: **Keyboard Shortcuts** -- Standard editor shortcuts (Ctrl+S, Ctrl+F, etc.) for code editor.
- FR12: **Undo/Redo for Visual Editor** -- Track graph editing history.
- FR13: **Template Gallery** -- Browse and apply agent templates from within Studio.

## Non-Functional Requirements

### Performance
- Bidirectional sync: graph updates within 200ms of code edit (and vice versa)
- Code editor handles `.dg` files up to 2000 lines without noticeable lag
- Checkpoint controls respond within 100ms (excluding agent execution time)

### Security & Privacy
- All editing is local; no remote transmission of code
- Modified files are saved locally

### Usability
- Power users and domain experts can work in their preferred mode (code, graph, or Designer conversation)
- Switching between modes is seamless and instantaneous
- Checkpoint controls are accessible from both the graph view and timeline

### Reliability
- Bidirectional sync never produces a malformed `.dg` file
- Checkpoint modification validates types before applying changes
- Auto-save prevents loss of editing work

## User Interface & Experience

### Key Screens/Views
1. **Code Editor Panel**: Full-featured `.dg` editor with syntax highlighting
2. **Visual Graph Editor**: Drag-and-drop state machine canvas
3. **Side-by-Side View**: Code + Graph synchronized
4. **Record Editor Panel**: Form-based record editing
5. **Checkpoint Inspector**: Context/memory/KB viewer at a breakpoint
6. **Agent Designer v2 Conversation**: Chat with diff panels
7. **Diff View**: Before/after code and graph for Designer modifications

### User Flows
1. **Code editing**: Open Studio -> Edit `.dg` file -> See graph update -> Run -> Debug
2. **Visual editing**: Open Studio -> Drag states on canvas -> Edit bodies -> Run
3. **Interactive debugging**: Set breakpoints -> Run -> Inspect at breakpoint -> Modify -> Continue
4. **Designer modification**: Describe change -> Review diffs -> Approve -> Test

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Studio v1](../studio-v1/PRD.md) (base Studio architecture), [Agent Designer v1](../agent-designer-v1/PRD.md) (Designer foundation), [Reflection System](../reflection-system/PRD.md) (for Designer v2 integration)
- **Enables**: Full development lifecycle within Studio
- **Integrations**: CodeMirror (code editor), React Flow (graph editor), existing Studio backend/WebSocket infrastructure

### Business Dependencies
- **Stakeholders**: Framework creator/architect, power users, domain experts
- **Data**: None required
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Code editor has syntax highlighting, inline errors, autocomplete for Dagent DSL
- [ ] Visual graph editor creates valid `.dg` code via bidirectional sync
- [ ] Editing a state in the graph updates the `.dg` file; editing the file updates the graph
- [ ] Checkpoint controls allow inspecting and modifying context at a breakpoint
- [ ] Stepping through execution works instruction by instruction
- [ ] Record editor form produces valid record definitions
- [ ] Agent Designer v2 shows code and graph diffs for modifications
- [ ] Designer v2 incorporates reflection suggestions when available

### Test Scenarios
1. Create a 3-state agent entirely in the visual editor -- verify valid `.dg` output
2. Edit a state body in the code editor -- verify graph updates
3. Set a breakpoint on a prompt call, run agent, verify execution pauses
4. At breakpoint, modify a context value, continue, verify agent uses modified value
5. Use record editor to add a field -- verify `.dg` file updated correctly
6. Use Designer v2 to add a state to existing agent -- verify diff shows correct changes
7. Designer v2 with pending reflections -- verify suggestions appear in proposal

### Launch Criteria
- Bidirectional sync works reliably without data loss
- Checkpoint controls do not crash the agent process
- Code editor performance is acceptable for typical `.dg` files

## Rollout Plan

### Phasing
- **Studio v2**: Code editor with syntax highlighting, inline errors, autocomplete, go-to-definition
- **Studio v3**: Visual state machine editor, checkpoint controls, record editor, bidirectional sync
- **Agent Designer v2**: Diff view, reflection integration, test updates for modifications

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Power users and domain experts in pilot organizations

### Launch Blockers
- Bidirectional sync must not corrupt `.dg` files
- Code editor must handle the full Dagent DSL syntax
- Checkpoint controls must work with process isolation

## Open Questions

- [ ] Whether to support multiple editor tabs (files) simultaneously
- [ ] How to handle bidirectional sync conflicts when both views are edited rapidly
- [ ] Whether checkpoint state modification should support complex types (records, lists)
- [ ] CodeMirror language definition complexity for the Dagent DSL

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Bidirectional sync is fragile for complex `.dg` files | High | Medium | Extensive testing; `.dg` file is source of truth; graph regenerated on parse failure |
| CodeMirror language definition is complex to maintain | Medium | Medium | Generate from grammar; keep syntax stable |
| Checkpoint controls introduce race conditions with agent process | High | Medium | Process isolation via RPC; validate state before modification |
| Designer v2 diff view is confusing for large changes | Medium | Medium | Highlight key changes; allow chunk-by-chunk approval |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Studio v1](../studio-v1/PRD.md) (foundation), [Agent Designer v1](../agent-designer-v1/PRD.md) (Designer foundation), [Reflection System](../reflection-system/PRD.md) (integration)
- **HLD Sections**: Studio Edit Mode, Agent Designer Modify Workflow

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature designs for Studio v2, Studio v3, and Agent Designer v2 using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/studio-maturity/PRD.md`
3. Place designs at: `architecture/in_development/dagent/studio-v2/DESIGN.md`, `studio-v3/DESIGN.md`, `agent-designer-v2/DESIGN.md`
4. The designs will detail the CodeMirror language definition, React Flow integration, bidirectional sync algorithm, checkpoint control protocol, and diff view implementation
