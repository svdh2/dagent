# Dagent Studio & Agent Designer — High-Level Design

> This document covers the visual development environment (Studio) and the AI-powered Agent Designer. It is a companion to the [Dagent HLD](./HLD.md), which defines the language, runtime, and core platform. All concepts referenced here (channels, `transition{}` blocks, IR nodes, traces, records, etc.) are defined in the Dagent HLD.

## Overview

Dagent Studio is the browser-based development environment for Dagent agents. The Agent Designer is an AI-powered dagent that helps domain experts design agents conversationally. Together they deliver the promise that the DSL's structural readability was designed to enable: agents that can be visually inspected, debugged, and (via the Designer) created without writing code.

**Technology stack**: Python backend (FastAPI) serving a TypeScript/React frontend. The backend exposes a REST API for trace retrieval and agent management; later tiers add WebSocket connections for live state updates. The frontend uses a graph visualization library (e.g., React Flow) for the agent graph, and a code editor component (e.g., CodeMirror) for `.dg` file editing in later tiers. The frontend is bundled with the Python package — `dagent studio` starts the backend and opens the browser, no separate npm install required.

```bash
dagent studio                   # open Studio
dagent studio research_team.dg  # open Studio with an agent loaded
```

## Studio Tiers

Studio is delivered incrementally across three tiers to manage complexity.

### Studio v0 (Phase 5 — Minimal Viable Studio)

The minimum useful Studio: a **trace viewer** and a **static agent graph**. No live updates, no editing. The goal is to give developers and domain experts a visual way to understand what an agent did after it ran.

- **Static Agent Graph**: Rendered from a completed trace (or `.dg` source). States as nodes, transitions as edges, sub-agents as child graphs. No animation, no live updates — a static diagram of the agent's structure. Click a node to see its details in the trace.
- **Trace Viewer**: Browse past runs. For each run: state transitions, prompt I/O (full text sent, raw response, parsed record, token counts, cost), channel events, errors. Filterable by agent, state, event type. Source location links back to `.dg` lines.
- **Project Navigator**: File tree of `.dg` files. Click to view source (read-only).

This is sufficient for the Agent Designer CLI workflow (Phase 5): the Designer generates `.dg` files via CLI conversation, the user runs them, then opens Studio to inspect the trace and understand what happened.

### Studio v1 (Phase 6 — Run Mode)

Adds **live observation** of running agents and **prompt inspection**. Still no editing.

- **Agent Graph (live)**: The static graph, now animated during execution. Active state highlighted, completed states grayed. Sub-agents appear when spawned. Channel connections shown as edges with event counts and buffer fill indicators.
- **Prompt Inspector**: Click any prompt call to see full text sent to the LLM (after interpolation, record schema injection, compaction), raw LLM response and how it was parsed, token counts (input, thinking, output), latency, cost, and diff view (before vs. after compaction).
- **Timeline**: Horizontal timeline with state transitions, prompt calls (duration bars), sub-agent swim lanes, channel events, KB store markers. Scrub back and forth; click any element to inspect it.
- **Trace Replay**: Load past runs and replay them as if live. Trace comparison: two traces side by side, differences highlighted.
- **Testing Panel**: Visual test results — which test cases passed, which prompts produced unexpected output, coverage of states and transitions.

```bash
dagent run --studio agent.dg    # run agent with Studio attached
```

### Studio v2 (Phase 8 — Full IDE)

The full IDE vision. Adds **editing** and **interactive debugging**.

- **Code Editor**: `.dg` file editing with syntax highlighting, inline parse errors, autocomplete for record fields/enum values/memory paths/agent names, go-to-definition, inline documentation, side-by-side view (code left, graph right).
- **Visual State Machine Editor**: Drag-and-drop graph editor. Create states as nodes, draw transitions, configure `transition{}` blocks visually. Bidirectional sync with `.dg` text — editing the graph updates the file and vice versa.
- **Record Editor**: Form-based record editing. Add/remove/reorder fields, set types and defaults from dropdowns, edit field comments (which serve as LLM output instructions), preview how the record appears to the LLM.
- **Breakpoints**: Set breakpoints on state transitions, prompt calls, spawns, channel events, or KB store operations. At a breakpoint: inspect context, store, KB stores, prompt_context history; modify values, inject events, step/continue/abort. Hot-addable during execution.
- **Data Store Browser**: Unified viewer for agent stores (field tree), named KB stores (collections, semantic search, chunk inspection, semantic schema display), and trace analytics dashboard (detected patterns, linked to states and prompts).
- **Agent Designer Integration**: The Agent Designer conversation panel embedded in Studio with real-time graph rendering of proposed state machines. Full visual feedback loop for domain experts.

## Agent Designer

### Problem

Domain experts need to build agent workflows but don't write code. The current workflow assumes someone -- a developer or an external coding agent -- produces the `.dg` files, but this creates a gap: external coding agents have no `.dg` training data, and developers may not be available. There is no path from "I want an agent that handles customer support with escalation" to a working `.dg` file that stays entirely within Studio.

### Solution

The Agent Designer is an AI-powered agent design system. It is itself a dagent — a multi-agent program running on the Dagent runtime (hand-written by developers for v1, then iteratively improved through its own interface). The domain expert describes what they want in natural language, the Agent Designer elicits requirements, proposes state machines, generates `.dg` files and records, and produces tests. The Designer is **CLI-first** (`dagent design`) — its core value (conversational agent creation) works without a browser. Studio integration (visual graph rendering of proposals, embedded conversation panel) comes in Studio v2.

### User Workflow

1. **Initiate**: Domain expert runs `dagent design` (or `dagent design --from requirements.md`) and describes the desired behavior in natural language.

2. **Requirements Elicitation**: The Agent Designer asks clarifying questions through a conversational interface. The domain expert answers in natural language. The Designer synthesizes answers into a structured requirements summary displayed alongside the conversation.

3. **Architecture Proposal**: The Designer proposes a state machine and describes it textually (in CLI) or renders it visually (in Studio v2): states listed with their purpose, transitions between states with triggering conditions, rationale for each state and the overall flow.

4. **Record Generation**: The Designer generates records with semantic comments: data structures for inputs, outputs, and intermediate data, enum definitions for constrained fields.

5. **Prompt Crafting**: The Designer writes `system:`/`user:` blocks for each prompt, wiring in the correct record references, context variables, and optional `tools:` declarations.

6. **Iterative Refinement**: The domain expert reviews the visual graph and generated code, and requests changes in natural language. The Designer modifies the `.dg` files and shows changes as diffs. In Studio v2, the visual graph updates in real-time alongside the code diff.

7. **Test Generation**: The Designer generates Level 1 (deterministic) and Level 2 (prompt unit) tests: test cases for the happy path and key edge cases, mock definitions for external dependencies.

8. **Run and Debug**: The domain expert runs the agent (`dagent run`) and inspects the trace in Studio v0 (or CLI output). If behavior is wrong, they return to the Designer conversation to iterate.

### Sub-Agent Architecture

The Agent Designer is itself a multi-agent dagent program, exercising the same orchestration patterns it helps users build:

| Sub-Agent | Role | Output |
|-----------|------|--------|
| **Requirements Elicitor** | Conversational agent that asks clarifying questions, identifies ambiguities, and synthesizes structured requirements | `RequirementsSpec` record |
| **Architect** | Proposes state machines, orchestration patterns, and channel topology based on requirements | State machine graph + orchestration plan |
| **Record Designer** | Defines data structures with semantic comments, choosing appropriate types, enums, and field descriptions | `.dg` record and enum definitions |
| **Prompt Crafter** | Writes `system:`/`user:` blocks for each prompt, selecting the right context variables, output records, and optional `tools:` declarations | Prompt blocks within agent definitions |
| **Test Generator** | Produces Level 1 and Level 2 tests covering happy paths, edge cases, and state machine transitions | `.test.dg` files |
| **Reviewer** | Reviews the generated agent for common anti-patterns: unbounded loops, missing error handling, overly broad prompts, missing state transitions | Review feedback or approval |

The orchestrator coordinates these sub-agents in a pipeline with iterative refinement loops: requirements → architecture → records → prompts → tests → review → (iterate if review finds issues).

### Bootstrapping

The Agent Designer is a dagent, but it cannot build itself. The initial version (v1) will be **hand-written by developers** — designed and implemented directly in `.dg` files using the same runtime it helps others use. Once the Designer v1 exists and works, subsequent iterations on the Designer itself go through the Designer. A developer describes a desired change to the Designer's behavior conversationally, the Designer proposes modifications to its own `.dg` files, the developer reviews and approves.

This makes the Designer the **first non-trivial user of Dagent**. Building v1 by hand exercises multi-agent orchestration, state machines, channels, named KB stores, prompt blocks with structured output, and the testing framework.

The Designer also addresses the **training data gap**. External coding agents have no `.dg` training data. The Agent Designer sidesteps this via the IR-first approach (ADR-002): the Designer can generate Python IR instantiation code — constructor calls with named arguments — which is a pattern well-represented in LLM training data.

**Dual output targets**: The Designer can produce either:
1. **Python IR code** (preferred for generation reliability): constructor calls with named arguments, validated by IR node constructors at instantiation.
2. **`.dg` code** (preferred for human review): the DSL syntax, validated by the parser. Better for domain experts reviewing generated agents in Studio.

Both produce identical IR and are executed by the same runtime.

**DSL grammar as context**: When generating `.dg` code, the core DSL syntax is included directly in the Designer's prompt. For extended constructs and edge cases, the Designer receives a KB store containing the full grammar reference. The exact partitioning between in-prompt core and KB-stored reference will require experimentation.

**`@python def` generation**: The Designer generates complete `@python def` blocks for small inline functions and `@python:` import blocks for existing Python libraries. No signature-only mode.

### CLI-First, Studio Later

The Agent Designer is CLI-first. The conversational interface carries the full design workflow — Studio adds visual feedback but isn't required. This derisks the Studio dependency: the Designer's core value works from day one without a browser. Studio v0 provides post-run inspection; Studio v2 adds the embedded conversation panel with live graph rendering.

### File Persistence

The `.dg` file is the source of truth, not the Designer's session history. The Designer writes out `.dg` files at save points: when the user triggers a run, when the user explicitly saves, and after a configurable delay since the last modification (auto-save). This means the Designer works equally well on files created manually, by external coding agents, or by a previous Designer session.

### Modifying Existing Agents

The Agent Designer supports both creating new agents and modifying existing ones. When modifying: the Designer loads the existing `.dg` file, the domain expert describes the desired change in natural language, the Designer analyzes the current structure, proposes modifications, and shows diffs, and existing tests are updated or new tests are added to cover the changed behavior.

### Process Isolation

When Studio is present, the Agent Designer runs as a **separate process**. Studio monitors the Designer process and communicates via RPC (e.g., JSON-RPC over a local socket). This ensures that bugs in the Designer dagent or its dependencies cannot crash Studio. This separation also applies to any dagent run observed by Studio — the agent runs in its own process, Studio connects to it for live state updates.

### CLI Access

```bash
dagent design                         # interactive conversational design
dagent design --from requirements.md  # seed from a requirements document
```

## Configuration

```toml
# dagent.toml
[studio]
port = 4200
auto_open_browser = true
```

## Roadmap References

Studio and Agent Designer delivery is mapped to the Dagent HLD roadmap phases:

| Phase | Deliverable |
|-------|------------|
| Phase 5 | Studio v0 (static graph + trace viewer) |
| Phase 6 | Studio v1 (live graph + prompt inspector + timeline + testing panel) |
| Follow-up | Agent Designer v1 (CLI-first, `dagent design`) |
| Follow-up | Agent Designer v2 (modify existing agents, Studio v2 integration) |
| Follow-up | Studio v2 (full IDE with code editor, graph editor, breakpoints, Agent Designer panel) |
