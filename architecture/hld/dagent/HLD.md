# Dagent High-Level Design

## Glossary

| Term | Definition |
|------|-----------|
| Dagent | A framework/language for making AI agent behavior more deterministic by separating control flow from LLM reasoning |
| Control Flow | The deterministic parts of agent execution: branching, looping, sequencing, error handling -- expressed in Dagent's language rather than in natural language prompts |
| LLM Call | A point in a Dagent program where the large language model is invoked for planning, generative output, or analysis of unstructured data |
| Agent Run | A single end-to-end execution of a Dagent program, from initial input to final output |
| Run Memory | Operational memory scoped to a single top-level run, shared between the writing agent and all sub-agents |
| Dagent DSL | The domain-specific language with `.dg` file extension that users write to define agent programs |
| Interpreter | The Python-based runtime that parses and executes Dagent DSL files |
| Prompt Block | A section within a Dagent program where natural language prompt text is embedded for LLM invocation, structured as `instructions:` (natural language) and `output:` (expected schema) |
| Operational Memory | Structured, scoped storage for agent data using record-access-path syntax. Four scopes: agent_run, run, agent, user |
| Knowledge Base (KB) | Vector database for semantic retrieval. Three initial scopes: run, agent, user (prompt_run and prompt deferred to Phase 7). Agents read and write to it. Supports incremental re-indexing |
| Reflection System | Post-run analysis that improves agents over time via prompt suggestions (user approval), graph suggestions (user approval), and automatic context enrichment (no approval) |
| Agent Designer | An AI-powered dagent built into Studio that helps domain experts design agents conversationally. It elicits requirements, proposes state machines, generates `.dg` files, and produces tests -- closing the loop between "I want an agent that does X" and a working agent program |
| Channel | The fundamental concurrency primitive in Dagent -- a typed conduit through which agents send and receive events. All inter-agent communication flows through channels |
| Completion Event | An event automatically emitted on a channel when an agent finishes execution, carrying the agent's result. This is the key primitive that enables sequential orchestration |
| Sub-Agent | An agent dynamically spawned by another agent at runtime. Sub-agents run to completion (emitting a Completion Event) but can also be long-lived if they continue listening on channels |
| State Machine | An intra-agent control flow construct where an agent transitions between named states with a context dictionary, enabling complex multi-step behaviors with clear state visibility |
| Context | A dictionary that accompanies a state machine, accessible to all states. The dictionary can contain any data the agent needs, including stacks if the developer chooses |
| def | Keyword for defining a reusable block of deterministic logic (analogous to Python's `def`). Independent of any state machine; callable from any state, other defs, or interrupt handlers |
| Interrupt | An event handler (declared with `interrupt`) that can pause the agent's current state and force a transition or action |
| Record | A data structure definition (replaces "schema") with fields and inline enum definitions. Inspired by JSON Schema but designed for readability |
| Prompt Context | Contextual information that persists across multiple prompt calls within an agent, allowing a sequence of LLM interactions to share conversational context without re-sending everything |
| Memory Scopes | For operational memory: `agent_run`, `run`, `agent`, `user`. For knowledge base: `run`, `agent`, `user` (initial); `prompt_run` and `prompt` deferred to Phase 7. Accessed via access-path syntax: `memory.store_<scope>.path = value` / `memory.load_<scope>.path` and `kb.store_<scope>` / `kb.search_<scope>` |

## Context

### Objective

Dagent is a framework/language that makes AI agent behavior more deterministic by expressing control flow, orchestration, and inter-agent communication in a deterministic programming language, while reserving LLM calls for tasks where they have maximum impact: creating plans, generating answers, and analyzing schema-less data.

### Background

Current approaches to building AI agents suffer from several fundamental problems:

1. **Inefficient plans, not loops**: Modern reasoning models rarely get stuck in infinite loops, but they produce grossly inefficient plans -- bumbling through straightforward tasks that a deterministic program could execute directly. The LLM is asked to "figure out" control flow that is already known to the developer.

2. **High cognitive load of traditional code**: Writing agents in general-purpose programming languages (Python, TypeScript) is heavy-handed. The resulting code is difficult to review and maintain because the agent logic is buried under boilerplate, framework abstractions, and glue code.

3. **Debugging is opaque**: It is hard to see what an agent is doing during execution. Current tools provide poor visibility into agent decision-making, making it difficult to diagnose why an agent chose a particular path or where it went wrong.

4. **Fragile coordination beyond map-reduce**: Simple parallel patterns (fan-out/fan-in, map-reduce) work reasonably well, but any coordination pattern more complex than that -- pipelines with conditional branching, consensus, negotiation, iterative refinement -- is extremely difficult to write and execute reliably.

5. **No memory model for learning**: There is no established model for agents to learn from past runs. When an agent run fails or deviates from its plan, that experience is lost. Ideally, the agent could be asked what it learned, and that knowledge could feed back into finetuning or re-engineering the agent's approach for future runs.

Writing control flow in plain text or markdown is inherently ambiguous. Agents need structured coordination patterns and schema-based communication. Dagent addresses this by giving developers a purpose-built language where deterministic logic is expressed deterministically, and LLM reasoning is invoked only where it genuinely adds value.

### Target Audience & Positioning

Dagent's primary audience is **domain experts** -- operations teams, analysts, researchers, and business specialists -- not software developers. In the post-coding-agent era, the people building agent workflows are increasingly the people who understand the domain, not the people who understand programming languages. They describe what they want, coding agents or Dagent's own Agent Designer generate the `.dg` files, and the domain expert reads, reviews, and debugs the agent's behavior.

This positioning drives every major design decision in Dagent:

**The DSL is an output format optimized for human comprehension, not an input format competing with Python.** State machines, transitions, record definitions, and prompt blocks read as pseudocode. A domain expert can look at `state diagnosing:` → `transition escalating` and understand the agent's behavior without programming knowledge. Python code -- even well-written Python using frameworks like LangGraph or Pydantic AI -- is incomprehensible to this audience. Decorators, async/await, callback handlers, and class hierarchies are language-level concepts that require developer fluency.

**Determinism is the killer feature for non-developers.** When a model-driven agent (Claude Code, OpenAI Agents SDK, AWS Strands) does something unexpected, non-developers are lost. There's nothing to read -- the LLM just decided. In Dagent, the control flow is explicit and inspectable: which state was the agent in, what did the prompt return, which branch did it take? This is legible to anyone who can follow a flowchart.

**`@python def` is a trust and comprehension boundary, not a leaky abstraction.** Domain experts see typed function signatures (`fetch_diff(repo: str, branch: str) -> Diff`) as opaque actions with clear inputs and outputs. They never need to look inside. The Python implementation is written by coding agents or developers and is explicitly quarantined from the control flow that domain experts care about. This separation means domain experts can fully understand an agent's behavior by reading only the `.dg` file, without ever encountering Python.

**No existing framework serves this audience.** Every major agent framework in 2025-2026 (LangGraph, CrewAI, Pydantic AI, OpenAI Agents SDK, Claude Agent SDK, Google ADK) is code-first and designed for developers. Even CrewAI's YAML configuration requires understanding Python decorators to connect everything. Dagent occupies an empty niche: agent programs designed to be read, reviewed, and debugged by non-developers, with AI-assisted authoring built into the development environment (see Agent Designer below).

## Design

### Overview

Dagent is a domain-specific language (DSL) with a dedicated file format (`.dg` files) and a Python-based interpreter/runtime. Users write agent programs in the Dagent DSL, which provides deterministic control flow constructs alongside elegant prompt embedding for LLM calls. The interpreter parses and executes these programs, handling orchestration, inter-agent communication, and LLM integration via the Claude Agent SDK.

**Distribution model**: The interpreter is packaged as a standard Python project with `pyproject.toml`, installable as a CLI tool via `uv tool install dagent`. This exposes a `dagent` command that bootstraps the correct dagent version for the project.

**Agent project structure**: Each dagent project has its own `pyproject.toml` that declares both the dagent runtime version and Python dependencies used by `@python def` blocks. The system-installed `dagent` CLI reads the project's `pyproject.toml`, resolves the pinned dagent version and all dependencies via `uv`, and runs the agent in that environment. This means the global `dagent` install is just a thin bootstrapper — the actual runtime version is controlled per-project.

```
my_agent_project/
  pyproject.toml          # Dagent version + Python dependencies
  dagent.toml             # Runtime configuration (models, security, etc.)
  research_team.dg        # Top-level agent
  agents/
    researcher.dg
    debater.dg
    synthesizer.dg
  shared/
    types.dg              # Shared records and enums
```

```toml
# pyproject.toml
[project]
name = "my-research-agent"
requires-python = ">=3.11"
dependencies = [
    "dagent>=0.3,<0.4",
    "httpx>=0.27",
    "beautifulsoup4>=4.12",
]

[project.optional-dependencies]
dev = ["pytest"]
```

This keeps agent projects self-contained and reproducible — the dagent version, Python dependencies, and runtime configuration are all versioned together.

**DSL versioning**: The dagent version pin in `pyproject.toml` is the backward compatibility mechanism. Each agent project locks to a dagent version range (`dagent>=0.3,<0.4`). Breaking language changes bump the minor version. The compiler can emit deprecation warnings for syntax that will change in the next version. It is too early to define a formal migration or backward compatibility strategy — version pinning is sufficient for now.

**Key architectural layers**:
1. **Dagent DSL** -- the language users write (`.dg` files)
2. **Compiler** -- parses `.dg` source, performs parse-time checks, resolves references, and produces a Dagent IR. The IR is a graph of Python class instances that mirror the syntactic structures of the DSL exactly (agents, states, defs, prompt blocks, expressions, etc.), connected by indexes. All references are resolved and validated; no optimizations are applied -- the IR is a faithful, validated representation of the source. Every IR node carries a backlink to its source location (file, line, column) so that runtime errors, trace events, and Studio can always attribute back to the original `.dg` source
3. **Runtime** -- executes over the IR graph using execution pointers and a context, dispatching each node type (state transition, prompt call, channel operation, etc.) to its handler
4. **LLM Gateway** -- centralized LLM call management with throttling, transparent retry, and provider abstraction (Claude Agent SDK)
5. **Python Interop Layer** -- allows Dagent programs to call into Python functions and libraries
6. **Shared Memory** -- a fact store that sub-agents can read from and write to, enabling knowledge sharing during and across runs
7. **Channel System** -- the foundational concurrency primitive; typed conduits for all inter-agent event communication
8. **Declarative Pattern Layer** -- syntactic sugar (e.g., `concurrent:`, `pipeline:`) that compiles down to channel-based patterns
9. **Agent Designer** -- an AI-powered dagent built into Studio that helps domain experts design agents conversationally; itself runs on the Dagent runtime, dogfooding the framework

### Functional Requirements

#### Intra-Agent Control Flow

An agent needs to express three kinds of behavior, unified into a coherent model rather than treated as separate constructs:

- **Stateful progression**: Moving through named states with a context dictionary, so multi-step behaviors are explicit and inspectable. The context dictionary is shared across all states and can contain any data the agent needs.
- **Deterministic logic via defs**: Reusable function blocks (defined with `def`, mirroring Python) with branching (if/else, match/case), iteration (for/while), and sub-calls. Defs are independent of states -- callable from any state, other defs, or interrupt handlers. `match/case` uses positional pattern matching (like Python's structural pattern matching) -- `case [_, x, _]` matches a 3-element list with `x` at position 1, not "contains `x` anywhere". Use guards for containment checks: `case actions if x in actions`.
- **Reactive interrupts**: Interrupt handlers (declared with `interrupt`) that can pause the agent's current state and force a transition or action when events arrive on channels.

The design challenge is to unify these three capabilities into a single coherent agent model. The approach is explored through concrete syntax examples in the DSL Examples section below.

Note: "Agent" in Dagent refers to a top-level agent that is triggered externally and can spawn many sub-agents internally. The top-level agent is the orchestration entry point.

#### Inter-Agent Orchestration Patterns

Dagent provides first-class support for orchestration patterns beyond simple map-reduce:

1. **Sequential** (pipeline/prompt chaining): Agents in predefined linear order, each passing output to the next.
2. **Concurrent** (fan-out/fan-in, scatter-gather, shuffle-map-reduce): Multiple agents simultaneously on same task or partitions, with results aggregated.
3. **Group Chat** (roundtable, collaborative debate, maker-checker): Agents in a shared conversation thread.
4. **Handoff** (routing, triage, delegation): Dynamic delegation between specialized agents.
5. **Adaptive** (dynamic planning with task ledger): Orchestrator dynamically plans and assigns tasks for open-ended problems.
6. **Multi-stage with Loops**: Stages where later stages can loop back to earlier stages based on results.
7. **Dynamic Agent Spawning**: Agents spin up new sub-agents at runtime based on discovered needs.

#### Agent Definition

- Lower cognitive overhead than a formal programming language
- Unambiguously parseable by the compiler
- Makes agentic control flow and orchestration intent easy to express and read
- Syntax style leans toward markdown/yaml/prototext readability

#### Expression Capabilities

The DSL supports the core expression types needed for agent logic without becoming a general-purpose language:

- **Arithmetic**: `+`, `-`, `*`, `/`, `%` on numbers; `+` for string concatenation
- **Variables**: Local variables with assignment (`x = value`), scoped to the current def/state
- **Dictionaries**: Literal syntax (`{key: value, ...}`), key access (`dict["key"]`), iteration
- **Lists**: Literal syntax (`[a, b, c]`), indexing (`list[0]`), `len()`, `append()`, iteration via `for`
- **Record manipulation**: Field access (`record.field`), construction (`MyRecord(field: value)`), spread/copy with overrides
- **String formatting**: f-string syntax (`f"Hello {name}, you have {count} items"`) for general string building; `{}` interpolation within prompt blocks
- **Comparisons and logic**: `==`, `!=`, `<`, `>`, `<=`, `>=`, `and`, `or`, `not`, `in`

The DSL deliberately omits list comprehensions and other general-purpose constructs. When logic becomes complex, it belongs in a `@python def`.

#### Record / Type System

- Data structures defined with the `record` keyword, inspired by JSON Schema but easier to read and write
- Records support inline enum definitions for constrained fields
- Records define the shape of data agents send, receive, and store in memory
- Record validation enforced by the interpreter at runtime
- **Records carry inline comments that serve as semantic descriptions**. When a prompt uses `output: SomeRecord`, the interpreter includes the record's top-level comment and field comments in the LLM request so the model understands what the record represents and the meaning of each field. This makes records double as structured output instructions for the LLM
- Enums can be defined **inline** within a record field or **standalone** when shared across multiple records

**Import rules**: Records defined in the same `.dg` file are automatically available to all agents and defs in that file. Records from other files require explicit import:

```dagent
# Explicit import of agent + records from another file
import researcher, Finding, Claim from ./agents/researcher.dg

# Import only records (no agent)
import Ticket, Priority from ./shared/types.dg

# Import a standalone enum
import Priority from ./shared/types.dg
```

This keeps dependencies visible and auditable -- you can always see which files an agent depends on by reading its imports. Auto-importing records with their agent was considered but rejected: it hides dependencies, makes it unclear which records are available, and breaks when a file defines records used by multiple agents.

**Type checking: parse-time where possible, runtime everywhere else**. Dagent checks what it can before execution and validates the rest at runtime:

- **Parse-time** (before execution): Import resolution, record/enum definitions (field names, nested types), agent/def signatures (parameter names and declared types), and arity of calls. This catches typos, missing imports, and wiring errors before the agent runs. Studio shows these as inline errors.
- **Runtime** (during execution): All value-level type checking happens at runtime. LLM output records are validated when the prompt returns. Memory loads and channel receives are validated when assigned to typed variables or passed to typed parameters. `@python def` return values are validated against their declared return type (if one is provided). Python type annotations on `@python def` are optional -- if omitted, the return value passes through unchecked.

**Value model**: Dagent values map 1:1 to Python types at runtime. Records are Python dataclasses, enums are Python enums, lists are Python lists, strings/ints/floats/bools are their Python equivalents. This makes `@python def` marshaling trivial -- Dagent values are Python objects, no conversion needed.

**Python interop** has two forms:

```dagent
# Form 1: Define a Python function inline
@python def fetch_page(url: str) -> str:
  import httpx
  return httpx.get(url).text

# Form 2: Import an existing Python function directly
@python:
  from datetime import datetime
  from mylib.utils import parse_document
```

`@python def` blocks are extracted as Python source at compile time and executed via `exec` into a module namespace scoped to the agent project at runtime. The namespace persists for the agent's lifetime, so imports and module-level state are cached. `@python` import blocks make existing Python functions callable from the DSL without wrapping them.

This keeps the language lightweight (no mandatory annotations on Python interop) while still catching structural errors early and validating LLM output rigorously.

#### Concurrency Model

**Foundation layer: Channels and Events**

All concurrency in Dagent is built on channels -- typed conduits through which agents send and receive events. Channels are the single primitive that unifies inter-agent communication, concurrency, and lifecycle management.

Key primitives:
- **Channels**: Typed, buffered, FIFO event streams that agents read from and write to. Buffer size is configurable per channel (default: 16). Sending to a full buffer suspends the sender (backpressure). Channels can be closed — sending to a closed channel is an error; receiving from a closed channel drains the buffer then returns a sentinel value.
- **Completion Events**: Automatically emitted when an agent finishes, carrying its result
- **spawn_and_wait**: Spawns an agent and blocks until its Completion Event
- **spawn_concurrent**: Spawns multiple agents and waits for all Completion Events
- **emit**: Sends an event to a channel (suspends if buffer is full)
- **interrupt**: Handles events on a channel, can pause current state and force transitions

**Time and external events**:

- **`wait(duration)`**: Built-in primitive that suspends the agent for a duration. Asyncio-friendly and checkpoint-friendly — cooperatively yields to the event loop and can be cleanly interrupted.
- **`schedule(interval, channel)`**: A plugin that emits a tick event on a channel at regular intervals. Composes naturally with `interrupt` handlers for periodic polling patterns.
- **External event listeners**: Implemented as plugins that bridge external systems into the channel model. A listener plugin connects to an external source (e.g., Slack, webhook, message queue) and emits incoming events as typed records on a Dagent channel. This lets long-lived agents react to real-world events using the same `interrupt` mechanism used for inter-agent communication.

```dagent
# wait is a built-in
wait(30)                          # suspend for 30 seconds

# schedule is a plugin -- emits ticks on a channel
ticks = channel(Tick)
schedule(3600, ticks)             # tick every hour

# External listener is a plugin -- bridges Slack into a channel
slack_msgs = listener("slack", channel=incoming, record=SlackMessage)
```

Plugins are registered in `dagent.toml` and loaded by the runtime at startup. This keeps the core language small while allowing extensibility for I/O integrations.

**Sequential flows via orchestrator pattern**: Sequential orchestration (A then B then C) is expressed as an orchestrator agent that spawns agents one at a time:

```
agent pipeline(input):
  result_a = spawn_and_wait(agent_a(input))
  result_b = spawn_and_wait(agent_b(result_a))
  result_c = spawn_and_wait(agent_c(result_b))
  return result_c
```

**Declarative sugar layer**: Common orchestration patterns are provided as Pythonic function calls that compile down to the channel primitives:

```
# Fan-out / fan-in:
results = spawn_concurrent(worker(task) for task in tasks)
```

**Agent lifecycle**: Agents are dynamically spawnable and come in two forms:

1. **Run-to-completion agents**: Defined with a return type (`agent foo(...) -> OutputType`). They execute, produce a result, emit a Completion Event, and terminate. Used for task-oriented work (analysis, generation, transformation).

2. **Long-lived agents**: Defined without a return type (`agent foo(...)`). They run indefinitely, receiving or polling events and producing their effects through:
   - Emitting events on channels (output to other agents or external systems)
   - Updating memory (shared facts, learned patterns)
   - Calling side-effecting procedures (external APIs, databases, notifications)
   - Transitioning between states in response to incoming events

Both forms share the same lifecycle phases:
1. **Spawned** -- created by another agent or by the top-level program
2. **Running** -- executing logic, listening on channels, can be interrupted by events
3. **Completed** -- (run-to-completion only) Completion Event emitted with result

**Termination model**: Agents terminate through these mechanisms:

- **Natural completion**: Run-to-completion agents return a value and terminate. Long-lived agents transition to an explicit terminal state (e.g., `transition done`).
- **Interrupt-driven termination**: An `interrupt` handler receives a shutdown event on a channel and transitions to a terminal state. This is the primary graceful shutdown mechanism for long-lived agents.
- **Cascade shutdown**: When a parent agent terminates (for any reason), all its spawned sub-agents receive a `shutdown` event on their built-in `lifecycle` channel. Sub-agents can handle this via `interrupt on lifecycle` to run cleanup logic. Sub-agents that don't handle the event are terminated after a grace period.
- **Timeout**: Configurable per-agent or globally. Run-to-completion agents that exceed their timeout are terminated with an error (catchable by the parent via `try/recover`). Long-lived agents that exceed their timeout receive a shutdown event first, then are killed after the grace period.
- **Unhandled exception**: When an agent hits an exception not caught by `try/recover`, the runtime initiates a graceful shutdown sequence: (1) capture a full trace snapshot (context dictionary, state, prompt_context history, memory writes, channel state, stack trace), (2) send `shutdown` events to all child agents (cascade), (3) persist the trace for debugging. The parent receives the error as a failed Completion Event (catchable via `try/recover`). The trace is always available in Studio and via `dagent trace list` for post-mortem analysis.

```toml
[runtime]
default_agent_timeout = 300       # seconds, for run-to-completion agents
shutdown_grace_period = 10        # seconds, after shutdown event before hard kill
```

```dagent
# Per-agent timeout override
result = spawn_and_wait(researcher(topic), timeout=60)

# Long-lived agent handling graceful shutdown
agent monitor(ch: channel):
  interrupt on lifecycle:
    match event:
      shutdown ->
        # cleanup logic here
        transition stopped
```

### DSL Examples

The following examples explore Dagent syntax through five scenarios of increasing complexity. They exercise the full language surface: records with semantic comments, standalone and inline enums, prompt blocks, state machines, channels, interrupts, error handling, memory scopes, Python interop, sub-agent spawning, and long-lived agents.

---

#### Example 1: Code Reviewer (simple, single agent)

A single run-to-completion agent. Takes a diff, produces a structured review. Demonstrates: records with semantic comments, inline enum, `@python def`, prompt block with `instructions:` / `output:`, simple error handling with `try/recover`.

```dagent
# code_reviewer.dg

# A set of file changes from a version control diff
record Diff:
  files: list[FileDiff]  # All changed files in the diff

# A single file's changes
record FileDiff:
  path: str       # File path relative to repo root
  additions: str  # Added lines with + prefix
  deletions: str  # Removed lines with - prefix

# A structured code review produced by the reviewer agent
record Review:
  summary: str           # One paragraph overview of the change
  concerns: list[str]    # Specific problems found, each as one sentence
  suggestions: list[str] # Actionable improvements, each as one sentence
  verdict: enum(         # Overall review decision
    approve,             #   Code is good to merge as-is
    request_changes,     #   Specific changes required before merge
    needs_discussion     #   Ambiguous tradeoffs, needs team input
  )

@python
def fetch_diff(repo: str, branch: str) -> Diff:
  import dagent_tools.git as git
  return git.get_diff(repo, branch)

agent code_reviewer(repo: str, branch: str) -> Review:
  diff = fetch_diff(repo, branch)

  review = try:
    prompt:
      instructions:
        Review this code diff. Identify concerns, suggest improvements,
        and provide a verdict.

        {diff}
      output: Review
  recover(retries=2):
    Review(
      summary: "Review failed after retries.",
      concerns: [],
      suggestions: [],
      verdict: needs_discussion
    )

  return review
```

---

#### Example 2: Research Team (fan-out, shared memory, iterative refinement)

A top-level orchestrator that plans research, fans out to specialist sub-agents, iterates when confidence is low, runs a group debate, and synthesizes a final report. Demonstrates: imports, `spawn_concurrent`, `spawn_and_wait`, shared memory, `memory.recall_agent` for cross-run learning, state machine with loops, standalone enum.

**Orchestrator:**

```dagent
# research_team.dg

import researcher, Finding from ./agents/researcher.dg
import debater from ./agents/debater.dg
import synthesizer from ./agents/synthesizer.dg

# What kind of research lens to apply
enum SpecialistType:
  technical    # Engineering, architecture, implementation
  historical   # Timeline, evolution, prior art
  comparative  # Alternatives analysis, pros/cons
  statistical  # Data-driven, metrics, benchmarks

# A user's request to research a topic
record ResearchQuery:
  topic: str                   # The research topic
  depth: enum(                 # How deeply to investigate
    shallow,                   #   Quick overview, 1-2 sources per subtopic
    moderate,                  #   Thorough, 3-5 sources per subtopic
    deep                       #   Exhaustive, all available sources
  )
  constraints: list[str] = [] # Boundaries, e.g. "post-2020 data only"

# A plan for investigating a research topic
record ResearchPlan:
  subtopics: list[Subtopic]   # Ordered list of areas to investigate
  approach: str               # High-level strategy description

# A single area within the research plan
record Subtopic:
  name: str                   # Descriptive name
  specialist: SpecialistType  # Research lens to apply
  questions: list[str]        # Specific questions to answer

# The final deliverable to the user
record FinalReport:
  title: str                  # Descriptive report title
  executive_summary: str      # 2-3 paragraph overview
  sections: list[Section]     # One section per subtopic
  confidence: float           # Overall confidence, 0.0 to 1.0
  open_questions: list[str]   # Unanswered questions

# One section of the final report
record Section:
  heading: str                # Section title
  content: str                # Prose content
  claims: list[Claim]         # Factual claims in this section

# A factual claim with evidence
record Claim:
  statement: str              # The claim, one sentence
  evidence: str               # Supporting evidence or source
  confidence: float           # Confidence in this claim, 0.0 to 1.0

agent research_team(query: ResearchQuery) -> FinalReport:
  context:
    iteration: 0
    max_iterations: 3
    plan: null

  state planning:
    past = memory.recall_agent("plans", topic: query.topic)

    ctx.plan = prompt:
      instructions:
        Create a research plan for this topic. Break it into subtopics,
        each with a specialist type and specific questions.
        Depth: {query.depth}

        Topic: {query.topic}
        Constraints: {query.constraints}
        Learnings from past runs: {past}
      output: ResearchPlan

    transition researching

  state researching:
    results = spawn_concurrent(
      researcher(sub, shared=memory) for sub in ctx.plan.subtopics
    )

    weak = [r for r in results if r.confidence < 0.5]

    if weak and ctx.iteration < ctx.max_iterations:
      ctx.plan.subtopics = prompt:
        instructions:
          These subtopics had low confidence. Generate targeted
          follow-up subtopics.

          Low confidence findings: {weak}
        output: list[Subtopic]

      ctx.iteration += 1
      transition researching
    else:
      transition debating

  state debating:
    roles = ["advocate", "critic", "synthesizer"]
    for round in range(2):
      spawn_concurrent(
        debater(role, query.topic, shared=memory) for role in roles
      )
    transition synthesizing

  state synthesizing:
    report = spawn_and_wait(synthesizer(query, shared=memory))
    transition done

  state done:
    memory.store_agent.plans.topic[query.topic] = (
      confidence: report.confidence,
      open_questions: report.open_questions
    )
    memory.store_user.research_history.topic[query.topic] = (
      summary: report.executive_summary
    )
    return report
```

**Sub-agent -- researcher:**

```dagent
# agents/researcher.dg

# Research findings for a single subtopic
record Finding:
  subtopic: str              # Which subtopic this addresses
  claims: list[Claim]        # Claims discovered during research
  confidence: float          # Overall confidence, 0.0 to 1.0
  sources_needed: list[str]  # Sources that would strengthen weak claims

@python
def web_search(query: str) -> list[str]:
  import dagent_tools.search as search
  return search.query(query, max_results=10)

agent researcher(subtopic: Subtopic, shared: memory) -> Finding:
  existing = shared.recall_run("findings", subtopic: subtopic.name)
  results = web_search(subtopic.name)

  finding = prompt:
    instructions:
      Research this subtopic thoroughly. Answer the questions.
      Assess confidence in each claim.

      Subtopic: {subtopic.name}
      Questions: {subtopic.questions}
      Search results: {results}
      Existing findings from others: {existing}
    output: Finding

  shared.store_run("findings", subtopic: subtopic.name, data: finding)
  return finding
```

**Sub-agent -- debater:**

```dagent
# agents/debater.dg

# A contribution to a structured research debate
record DebateMessage:
  author: str            # Role name, e.g. "advocate"
  content: str           # The argument, 2-3 paragraphs
  references: list[str]  # Claims being referenced
  position: enum(        # Stance in this message
    support,             #   Strengthens existing findings
    challenge,           #   Identifies weaknesses
    synthesize           #   Reconciles conflicts
  )

agent debater(role: str, topic: str, shared: memory) -> DebateMessage:
  findings = shared.recall_run("findings")
  prior = shared.recall_run("debate")

  message = prompt:
    instructions:
      You are a {role} in a research debate about: {topic}
      Review findings. Support, challenge, or synthesize.
      Reference specific claims. Be rigorous.

      Findings: {findings}
      Prior debate: {prior}
    output: DebateMessage

  shared.store_run("debate", author: role, data: message)
  return message
```

**Sub-agent -- synthesizer:**

```dagent
# agents/synthesizer.dg

agent synthesizer(query: ResearchQuery, shared: memory) -> FinalReport:
  findings = shared.recall_run("findings")
  debate = shared.recall_run("debate")

  return prompt:
    instructions:
      Synthesize all findings and debate into a final report.
      Assess overall confidence. List open questions.

      Topic: {query.topic}
      Depth: {query.depth}
      Constraints: {query.constraints}
      Findings: {findings}
      Debate: {debate}
    output: FinalReport
```

---

#### Example 3: Customer Support Bot (state machine, interrupts, prompt context, escalation)

A stateful support agent that handles a customer conversation across multiple turns. Demonstrates: standalone enums shared across records, `context:` dictionary, `prompt_context` for multi-turn LLM memory, state machine with loops, `await` on channels, `emit` to channels, `interrupt` for priority changes, `match` expressions, memory scopes, `try/recover` on prompts.

```dagent
# support_bot.dg

# Ticket priority determining SLA response times
enum Priority:
  low        # Resolve within a week
  medium     # Resolve within 24 hours
  high       # Resolve within 4 hours
  critical   # Immediate, SLA at risk

# Actions the support agent can take
enum SupportAction:
  escalate      # Hand off to human specialist
  close_ticket  # Mark resolved
  transfer      # Move to another department
  none          # Continue conversation

# A customer support ticket from the CRM
record Ticket:
  id: str              # CRM ticket identifier
  customer_name: str   # Customer's display name
  issue: str           # Initial problem description
  priority: Priority   # Current priority level

# A message from the customer
record CustomerMessage:
  text: str                   # What the customer said
  attachments: list[str] = [] # URLs to attachments

# The agent's response to the customer
record AgentResponse:
  text: str                       # Message to send to customer
  actions: list[SupportAction] = [] # Actions to take alongside response

# A request to escalate to the specialist team
record EscalationRequest:
  reason: str          # Why escalation is needed
  context_summary: str # Conversation summary for the specialist
  ticket: Ticket       # The original ticket

channel customer_input: CustomerMessage
channel agent_output: AgentResponse
channel escalations: EscalationRequest
channel priority_updates: Ticket

@python
def lookup_kb(issue: str) -> list[str]:
  import dagent_tools.kb as kb
  return kb.search(issue, limit=5)

def should_escalate(ctx) -> bool:
  return ctx.failed_attempts >= 3 or ctx.ticket.priority == critical

agent support_bot(ticket: Ticket) -> str:
  context:
    ticket: ticket
    history: []
    failed_attempts: 0
    resolution: null

  # Prompt context persists across all prompt(support_llm) calls
  support_llm = prompt_context:
    You are a helpful customer support agent.
    Be empathetic and professional.
    Customer: {ctx.ticket.customer_name}
    Issue: {ctx.ticket.issue}

  state greeting:
    response = prompt(support_llm):
      instructions:
        Greet the customer by name and acknowledge their issue.
      output: AgentResponse

    emit agent_output <- response
    transition diagnosing

  state diagnosing:
    msg = await customer_input
    ctx.history.append(msg)

    kb_results = lookup_kb(msg.text)

    diagnosis = try:
      prompt(support_llm):
        instructions:
          The customer said: {msg.text}
          Knowledge base results: {kb_results}
          Diagnose the issue. Determine if solved or need more info.
        output: AgentResponse
    recover(retries=1):
      AgentResponse(
        text: "I'm having trouble processing that. Let me connect you with a specialist.",
        actions: [escalate]
      )

    emit agent_output <- diagnosis

    match diagnosis.actions:
      case [_, close_ticket, _]:
        transition solving
      case _ if should_escalate(ctx):
        transition escalating
      case _:
        ctx.failed_attempts += 1
        transition diagnosing

  state solving:
    resolution = prompt(support_llm):
      instructions:
        Provide the resolution steps and confirm with the customer.
      output: AgentResponse

    emit agent_output <- resolution
    ctx.resolution = resolution.text
    transition done

  state escalating:
    summary = prompt(support_llm):
      instructions:
        Summarize the conversation for the escalation team.
        What was tried, why it didn't work.
      output: EscalationRequest

    emit escalations <- summary
    emit agent_output <- AgentResponse(
      text: "I've escalated your issue to our specialist team.",
      actions: [escalate]
    )
    transition done

  state done:
    memory.store_run.resolution = (
      ticket: ctx.ticket,
      resolution: ctx.resolution
    )
    memory.store_agent.patterns.issue[ctx.ticket.issue] = (
      worked: ctx.resolution != null,
      attempts: ctx.failed_attempts
    )
    return ctx.resolution

  interrupt priority_updates as update:
    ctx.ticket.priority = update.priority
    if update.priority == critical and current_state != escalating:
      transition escalating
```

---

#### Example 4: Content Publishing Pipeline (multi-stage, conditional branching, loops, long-lived monitor)

A multi-stage content pipeline: draft, review, optionally revise in a loop, publish, then monitor performance. The monitor is a long-lived agent (no return type) that polls metrics and emits alerts. Demonstrates: multi-file orchestration, conditional branching, revision loops with a cap, fire-and-forget `spawn`, long-lived agent with `await` loop, `@python def` side effects, `try/recover` on sub-agent failures.

**Orchestrator:**

```dagent
# content_pipeline.dg

import drafter from ./agents/drafter.dg
import reviewer from ./agents/reviewer.dg
import performance_monitor from ./agents/performance_monitor.dg

# The content brief provided by the user
record Brief:
  topic: str             # What the content should cover
  audience: str          # Target audience description
  tone: str              # Desired tone, e.g. "professional but approachable"
  max_words: int = 1500  # Word limit

# A draft produced by the drafter agent
record Draft:
  title: str             # Article title
  body: str              # Full article text
  word_count: int        # Actual word count

# Feedback on a draft from the reviewer agent
record ReviewResult:
  quality: enum(         # Overall quality assessment
    publish,             #   Ready to publish as-is
    revise,              #   Needs specific changes before publishing
    reject               #   Fundamentally flawed, start over
  )
  feedback: list[str]    # Specific feedback items, each one sentence
  strengths: list[str]   # What works well

# The final published content
record PublishedContent:
  title: str             # Final title
  body: str              # Final body text
  revision_count: int    # How many revision cycles it went through
  review_notes: str      # Final reviewer notes

channel alerts: str

@python
def publish_to_cms(content: PublishedContent):
  import dagent_tools.cms as cms
  cms.publish(content)

agent content_pipeline(brief: Brief) -> PublishedContent:
  context:
    revision: 0
    max_revisions: 3
    current_draft: null
    feedback_history: []

  state drafting:
    ctx.current_draft = try:
      spawn_and_wait(drafter(brief, ctx.feedback_history))
    recover(retries=2):
      Draft(
        title: "Draft generation failed",
        body: "",
        word_count: 0
      )

    if ctx.current_draft.body == "":
      transition failed

    transition reviewing

  state reviewing:
    review = spawn_and_wait(reviewer(ctx.current_draft, brief))

    match review.quality:
      case publish:
        transition publishing(review)
      case revise if ctx.revision < ctx.max_revisions:
        ctx.feedback_history.append(review.feedback)
        ctx.revision += 1
        transition drafting
      case revise:
        # Max revisions hit, publish anyway with a note
        transition publishing(review)
      case reject:
        ctx.feedback_history.append(review.feedback)
        ctx.revision += 1
        if ctx.revision < ctx.max_revisions:
          transition drafting
        else:
          transition failed

  state publishing(final_review: ReviewResult):
    content = PublishedContent(
      title: ctx.current_draft.title,
      body: ctx.current_draft.body,
      revision_count: ctx.revision,
      review_notes: final_review.strengths.join("; ")
    )

    publish_to_cms(content)

    # Fire-and-forget: start monitoring, don't wait for it
    spawn performance_monitor(content.title, alerts)

    memory.store_agent.publishing_patterns.topic[brief.topic] = (
      revisions_needed: ctx.revision,
      final_quality: final_review.quality
    )

    return content

  state failed:
    memory.store_agent.failures.topic[brief.topic] = (
      revisions_attempted: ctx.revision,
      feedback: ctx.feedback_history
    )
    return PublishedContent(
      title: "FAILED: " + brief.topic,
      body: "",
      revision_count: ctx.revision,
      review_notes: "Pipeline failed after max attempts."
    )
```

**Sub-agent -- drafter:**

```dagent
# agents/drafter.dg

agent drafter(brief: Brief, prior_feedback: list) -> Draft:
  draft_llm = prompt_context:
    You are a professional content writer.
    Audience: {brief.audience}
    Tone: {brief.tone}

  if prior_feedback:
    return prompt(draft_llm):
      instructions:
        Rewrite the article based on this feedback.
        Topic: {brief.topic}
        Word limit: {brief.max_words}

        Previous feedback to address:
        {prior_feedback}
      output: Draft
  else:
    return prompt(draft_llm):
      instructions:
        Write an article on this topic.
        Topic: {brief.topic}
        Word limit: {brief.max_words}
      output: Draft
```

**Sub-agent -- reviewer:**

```dagent
# agents/reviewer.dg

agent reviewer(draft: Draft, brief: Brief) -> ReviewResult:
  return prompt:
    instructions:
      Review this article draft against the brief.
      Assess quality. Provide specific feedback and note strengths.

      Brief topic: {brief.topic}
      Target audience: {brief.audience}
      Desired tone: {brief.tone}
      Word limit: {brief.max_words}

      Draft:
      {draft.body}
    output: ReviewResult
```

**Long-lived sub-agent -- performance monitor:**

```dagent
# agents/performance_monitor.dg

# Performance metrics for published content
record ContentMetrics:
  views: int             # Total page views
  avg_read_time: float   # Average read time in seconds
  bounce_rate: float     # Percentage who left immediately, 0.0 to 1.0

channel alerts: str

@python
def fetch_metrics(title: str) -> ContentMetrics:
  import dagent_tools.analytics as analytics
  return analytics.get_metrics(title)

@python
def sleep(seconds: int):
  import time
  time.sleep(seconds)

# Long-lived agent: no return type. Runs until stopped.
agent performance_monitor(title: str, alerts: channel):
  context:
    checks: 0
    max_checks: 24

  state monitoring:
    sleep(3600)  # check hourly

    metrics = fetch_metrics(title)
    ctx.checks += 1

    if metrics.bounce_rate > 0.7:
      analysis = prompt:
        instructions:
          This content has a high bounce rate. Analyze possible causes
          based on the metrics.

          Title: {title}
          Metrics: {metrics}
          Check number: {ctx.checks}
        output: str

      emit alerts <- "High bounce for '{title}': {analysis}"

    if ctx.checks >= ctx.max_checks:
      memory.store_agent.performance.title[title] = (
        final_metrics: metrics,
        total_checks: ctx.checks
      )
      transition stopped

    transition monitoring

  state stopped:
    # Agent terminates. No return value.
    pass
```

---

### DSL Syntax Observations

Patterns that emerged across the five examples:

**What works well**:
1. `prompt:` / `instructions:` / `output:` is visually distinct from control flow and self-documenting.
2. Record comments at record level and field level double as LLM output instructions -- define once, used for both validation and prompt guidance.
3. `spawn_and_wait()` and `spawn_concurrent()` immediately communicate orchestration intent. Bare `spawn` for fire-and-forget.
4. `record` with inline `enum()` for local use, standalone `enum` for shared use.
5. States without transition declarations -- transitions visible in the code where they happen.
6. `@python def` for interop is minimal and obvious.
7. `import` keeps orchestrators focused on coordination logic.
8. Named `prompt_context` for multi-turn LLM conversations.
9. `agent ... -> Type` vs `agent ...` (no return) naturally distinguishes run-to-completion from long-lived.
10. `try/recover` with retries and fallback values for error handling.
11. `interrupt` for cross-cutting event handling that can preempt any state.

**Error handling model (as shown in examples)**:
- `try/recover(retries=N)` wraps any expression (prompt calls, spawn calls, procedure calls). On failure, retries up to N times, then falls through to the fallback value.
- For sub-agent failures, `try/recover` around `spawn_and_wait` provides the same pattern.
- For unrecoverable failures, agents can transition to explicit failure states.
- Long-lived agents handle errors per-iteration and continue operating.

**Design decisions from the examples** (resolved in later sections):
- **Prompt context lifecycle**: History is the compaction target; current turn data is never compacted (see Context Overflow and Compaction).
- **Record imports**: Always explicit across files; same-file records auto-available (see Record / Type System).
- **Type checking**: Parse-time for structural errors, runtime for dynamic values (see Record / Type System).
- **Agent termination**: Natural completion, interrupt-driven, cascade shutdown, timeout, graceful exception handling with trace capture (see Agent lifecycle).

### Memory and Learning Model

Dagent's memory system addresses pain point #5 (no way for agents to learn from past runs) and provides three distinct storage layers: operational memory for structured agent data, a knowledge base for semantic retrieval, and a reflection system for continuous improvement.

#### 1. Operational Memory (Structured, Scoped)

Operational memory stores structured data produced during agent execution. It uses a record-access-path syntax that reads like navigating a nested data structure.

**Four scopes**, from narrowest to broadest:

| Scope | Lifetime | Visibility | Purpose |
|-------|----------|-----------|---------|
| `agent_run` | Single agent instance | Only the writing agent | Scratch space across states. Discarded on agent completion. |
| `run` | Single top-level run | Writing agent + all sub-agents (via `shared=memory`) | Fact sharing between collaborating sub-agents. |
| `agent` | Permanent, per agent type | All invocations of the same agent definition | Cross-run history for a specific agent type. |
| `user` | Permanent, per user | All agents triggered by the same user | Cross-agent knowledge for a user. |

**Syntax -- record-access-path style:**

```dagent
# Storing
memory.store_run.findings.subtopic["X"].data = finding
memory.store_agent.patterns.topic["quantum"].confidence = 0.8
memory.store_user.preferences.tone = "formal"
memory.store_agent_run.scratch.step = 3

# Loading
existing = memory.load_run.findings.subtopic["X"].data
past = memory.load_agent.patterns.topic["quantum"]
all_findings = memory.load_run.findings

# Sub-agents receive shared memory via shared=memory
agent researcher(subtopic: Subtopic, shared: memory) -> Finding:
  existing = shared.load_run.findings.subtopic[subtopic.name].data
  shared.store_run.findings.subtopic[subtopic.name].data = finding
```

**Concurrent access -- transaction model**: When multiple agents share memory (via `shared=memory`), concurrent writes to overlapping paths require coordination. Dagent uses a transaction model:

- A `transaction` block covers a set of instructions: load values, compute, store updates. Only one transaction per store can run at a time -- other agents attempting a transaction on the same store block until it completes.
- Transactions **cannot** include channel sends/receives (`emit`, `await`) or state transitions. They are strictly for read-compute-write on a single store.
- A bare `store`/`load` outside a transaction is implicitly a single-instruction transaction (atomic by default).

```dagent
# Explicit transaction: read-compute-write atomically
transaction memory.run:
  current = memory.load_run.stats.total_findings
  memory.store_run.stats.total_findings = current + 1
  memory.store_run.stats.last_updated = now()

# Bare store: implicitly atomic (single-instruction transaction)
memory.store_run.findings.subtopic["X"].data = finding
```

This keeps the concurrency model simple: channels coordinate between agents, transactions coordinate access to shared stores.

**Storage backend**: SQLite by default. Path structure stored as a hierarchical key tree. Entries carry metadata: `agent_type`, `run_id`, `timestamp`, `ttl`.

**Lifecycle**: `agent_run` and `run` scopes are automatically discarded. `agent` and `user` scopes persist permanently, managed via TTL, capacity limits, and `dagent memory` CLI commands.

#### 2. Knowledge Base (Vector DB, Scoped, Read/Write)

The knowledge base is a vector database for semantic retrieval. Unlike operational memory (exact path lookup), the knowledge base supports similarity search -- finding relevant content by meaning.

**Problem it solves**: When an LLM needs to answer "how do I look up an issue in the issue tracker?", the relevant documentation should be retrievable efficiently without nondeterministic crawling. When agents work on large artifacts (design documents, research, codebases), they need to store and retrieve knowledge semantically. When a prompt needs to reference a large HTTP page or document, the content can be indexed into the KB and searched rather than stuffing the entire document into the prompt context.

**Three initial scopes**:

| Scope | Lifetime | Use case |
|-------|----------|----------|
| `run` | Single top-level run | Sub-agents working on a large codebase index their findings for semantic cross-search. Discarded on run completion. |
| `agent` | Permanent, per agent type | Patterns indexed across all runs. A code review agent indexes patterns it has seen. |
| `user` | Permanent, per user | Indexed documentation, codebase, personal reference material. Shared across all agents. |

**Deferred scopes** (Phase 7 — KB Extended Scopes): `prompt_run` (ephemeral indexing for a single prompt call) and `prompt` (knowledge reused across invocations of the same prompt). These reduce conceptual overhead in early phases.

**Syntax in .dg files**:

```dagent
# User-scoped: pre-indexed reference material
docs = kb.search_user.product_docs("issue tracker API", limit=5)

# Run-scoped: sub-agents sharing findings semantically
kb.store_run.claims[subtopic.name] = claim
relevant = kb.search_run.claims("authentication patterns", limit=10)

# Agent-scoped: persistent cross-run patterns
kb.store_agent.review_patterns[file_path] = analysis_summary
past_similar = kb.search_agent.review_patterns("SQL injection", limit=5)

# (Deferred to Phase 7 — KB Extended Scopes)
# Prompt-scoped: knowledge reused across invocations of this prompt
# kb.store_prompt.troubleshooting_guides = guide_text
# guides = kb.search_prompt.troubleshooting_guides(msg.text, limit=3)

# (Deferred to Phase 7 — KB Extended Scopes)
# Prompt-run-scoped: ephemeral indexing for a single prompt call
@python
def fetch_page(url: str) -> str:
  import httpx
  return httpx.get(url).text

agent web_researcher(url: str, question: str) -> str:
  page_content = fetch_page(url)

  # Index the page for this prompt call only
  kb.store_prompt_run.page_content = page_content

  # Search it -- only relevant sections enter the prompt context
  relevant_sections = kb.search_prompt_run.page_content(question, limit=5)

  answer = prompt:
    instructions:
      Answer this question based on the relevant page sections.
      Question: {question}
      Relevant sections: {relevant_sections}
    output: str

  return answer
  # prompt_run KB entries are discarded here
```

**Incremental updates**: When underlying data changes (e.g., a source file is modified), its indexed chunks must be re-indexed, not duplicated.

```dagent
# Re-index: replaces existing chunks for that key
kb.store_user.source_code[file_path] = updated_file_content
```

From the CLI:

```bash
dagent kb index ./docs --scope user --collection "product_docs"
dagent kb index ./src --scope user --collection "source_code" --chunking=function
dagent kb reindex --scope user --collection "source_code"  # re-indexes modified files
dagent kb watch ./src --scope user --collection "source_code"  # auto re-index on change
```

**Backend**: Local vector DB (LanceDB by default). Configurable:

```toml
[knowledge_base]
backend = "lancedb"
path = "./dagent_kb"
embedding_model = "default"
chunk_size = 512
chunk_overlap = 64
```

#### 3. Reflection System (Continuous Improvement)

The reflection system is separate from operational memory and the knowledge base. It captures lessons from completed runs and improves agents through three mechanisms.

**Trigger**: After a run completes or fails, the runtime captures a **run trace** (state transitions, prompt I/O, sub-agent spawns, errors) and invokes a reflection prompt.

```dagent
agent research_team(query: ResearchQuery) -> FinalReport:
  reflect:
    when: always             # always | on_failure | on_low_confidence | never
    confidence_threshold: 0.7
```

**Three output channels**:

**a) Prompt improvement suggestions (requires user approval)**: Identifies prompts that produced weak results, suggests rewording. Developer reviews via `dagent reflect apply`:

```
[Reflection] Run #42 of research_team
  Prompt in "planning" produced no statistical subtopics.

  Suggested change:
    BEFORE: "Break it into subtopics with specialist type..."
    AFTER:  "Break it into subtopics with specialist type...
             Include at least one statistical subtopic for quantitative claims."
  Apply? [y/n/edit]
```

Approved changes are written back to the `.dg` file.

**b) Agent graph improvement suggestions (requires user approval)**: Identifies structural problems -- states that always fail, unnecessary loops. Developer reviews:

```
[Reflection] Run #42 of research_team
  researching loop hit max on 4 of 5 recent runs.
  Suggested: Increase max_iterations or improve follow-up prompt.
  Apply? [y/n/edit]
```

**c) Automatic prompt context enrichment (opt-in, no approval needed per injection)**: Reflections produce contextual learnings automatically injected into future prompts when relevant. Does not modify agent code. **This is opt-in** (`context_injection = false` by default) because it is the least deterministic part of the framework. Enabling it means the same agent with the same input may produce different results as reflections accumulate. The user consciously opts into this trade-off.

1. Reflection produces `key_facts` and `suggestions`.
2. Stored in reflection-specific store with embedding vectors.
3. Before each prompt, candidate reflections are selected by vector similarity against the current prompt context, then a lightweight LLM call (cheapest configured model) scores the top-K for relevance. Stale reflections are aged out by configurable TTL and usage counters.
4. Relevant reflections appended as context.

The relevance evaluation mechanism is the highest-risk part of the reflection system. The detailed algorithm (scoring thresholds, token budgets, staleness heuristics, contradiction detection) is deferred to the Phase 7 feature design.

```
# Developer writes:
diagnosis = prompt(support_llm):
  instructions: Diagnose the issue. Customer said: {msg.text}
  output: AgentResponse

# Runtime sends:
# > Diagnose the issue. Customer said: {msg.text}
# > [Learnings from previous runs]
# > - "error 503" is usually the rate limiter, not a server outage.
# > - Customers with screenshots usually have UI issues -> transfer to frontend.
```

**Storage and CLI**:

```toml
[reflection]
enabled = true
default_when = "on_failure"
storage_path = "./dagent_reflections.db"
max_reflections_per_agent = 200
context_injection = false         # opt-in: auto-inject reflections into prompts
context_injection_max_tokens = 500
```

**Model selection**: Each prompt block can specify its model. The reflection system's internal prompts (reflection analysis, injection relevance evaluation) use the same mechanism -- they are regular prompts with a configurable model. A project-wide default model is set in `dagent.toml`:

```toml
[llm]
default_model = "sonnet"            # used when a prompt doesn't specify a model
```

```dagent
# Prompt using the default model
answer = prompt:
  instructions: Analyze this data.
  output: Analysis

# Prompt with an explicit model override
summary = prompt(model="haiku"):
  instructions: Summarize this text.
  output: str
```

The reflection system's prompts are good candidates for cheaper models (e.g., `haiku`), but this is a configuration choice, not a runtime enforcement. All LLM costs (including reflection and injection evaluation) are recorded in the trace with per-prompt breakdowns (model, tokens, cost), visible in Studio and via `dagent trace`.

```bash
dagent reflect list --agent research_team
dagent reflect apply
dagent reflect prune --older-than 60d
```

**Determinism and reflection**: Dagent's determinism guarantee applies to *control flow* — states, transitions, branches, channel routing. These are fully deterministic given the same inputs. The reflection system operates at a different layer: it enriches *prompt content*, which affects LLM output quality but not which code path the agent follows. The three reflection channels have increasing levels of non-determinism:

- **Prompt/graph suggestions** (a, b): Require user approval. The `.dg` source changes are visible and auditable. Determinism is preserved until the user approves a change.
- **Auto context enrichment** (c): Opt-in. When enabled, the same prompt may produce different LLM outputs as reflections accumulate. The user explicitly opts into this by setting `context_injection = true`, understanding the trade-off between learning and reproducibility.

#### 4. Context Overflow and Compaction

When a prompt's total context exceeds the token budget, the runtime compacts it.

**Per-prompt compaction**: A prompt can define a `compact:` sub-prompt:

```dagent
diagnosis = prompt(support_llm):
  instructions:
    The customer said: {msg.text}
    Diagnose the issue.
  output: AgentResponse
  compact:
    instructions:
      Summarize this conversation history into key diagnostic facts.
      Preserve: customer name, issue, what was tried, error codes.
      Discard: pleasantries, repeated information.
    output: str
```

On overflow, the runtime invokes `compact:` on overflowing portions, replaces them with the compacted output, then sends the main prompt.

**Default compaction** (when no `compact:` block is provided):
1. Keep the most recent N messages in prompt_context history.
2. Summarize older messages via a built-in compaction prompt.
3. Never compact the current turn's interpolated data.

```toml
[compaction]
default_strategy = "summarize_old"
keep_recent_messages = 5
summary_max_tokens = 200
```

**Prompt context lifecycle**: A `prompt_context` is a named, ordered list of message pairs (prompt sent + LLM response) that grows as the agent makes `prompt(ctx_name)` calls. The compaction rules are:

1. **Current turn is sacred**: The current prompt's interpolated data (`{msg.text}`, `{ctx.ticket}`, etc.) and the record schema are never compacted. They are always sent in full.
2. **History is the compaction target**: When the total context (history + current turn + system prompt + reflection enrichment) exceeds the token budget, compaction runs on the `prompt_context` history -- the oldest message pairs first.
3. **Custom `compact:` runs on history**: If the prompt defines a `compact:` block, the runtime passes the oldest N message pairs to the compact prompt and replaces them with the compacted output. The compacted summary becomes the first "message" in the history, followed by the remaining recent pairs, followed by the current turn.
4. **Prompt context persists across states**: A `prompt_context` defined in one state is accessible in other states. Its lifetime is the agent instance. It is discarded when the agent completes.
5. **Prompt context is not stored in memory**: It is ephemeral runtime state, not written to operational memory or KB. If an agent needs to persist conversation history across runs, it should explicitly store it in memory.

### Interfaces

CLI only for the initial release. The `dagent` command is the sole interface:

```bash
dagent run <agent.dg>              # execute an agent
dagent test [<file.test.dg>]       # run tests
dagent studio [<agent.dg>]         # open Studio IDE
dagent kb <subcommand>             # manage knowledge base
dagent reflect <subcommand>        # manage reflections
dagent memory <subcommand>         # manage operational memory
dagent trace <subcommand>          # browse traces
```

Programmatic APIs (Python SDK for embedding agents, HTTP API for remote triggering) are deferred to later releases.

### Data Model

Deferred to individual feature designs. Each feature design will define the concrete schemas for its storage (trace format, memory store schema, KB index structure, reflection DB schema).

## System Architecture

### Architecture Overview

The Dagent runtime is a single-process Python application built on **asyncio**. Each agent runs as an async task; the asyncio event loop multiplexes concurrent agents within the single process. This integrates naturally with the checkpoint system: instruction boundaries are `await` points where the runtime can snapshot state before yielding to the next agent or I/O operation.

Component structure:

```
┌─────────────────────────────────────────────────────────────┐
│  CLI (dagent run / test / studio / resume / ...)            │
├─────────────────────────────────────────────────────────────┤
│  Bootstrapper                                               │
│  Reads pyproject.toml, resolves pinned dagent version +     │
│  Python deps via uv, launches the correct runtime           │
├─────────────────────────────────────────────────────────────┤
│  Compiler                                                   │
│  .dg files → Dagent IR (graph of Python class instances)    │
│  Reference resolution, parse-time validation, no optimization│
├─────────────────────────────────────────────────────────────┤
│  Runtime Engine                                             │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ Agent Executor                                        │  │
│  │ State machines, defs, control flow, interrupt dispatch │  │
│  ├───────────────┬───────────────┬───────────────────────┤  │
│  │ Channel       │ Checkpoint    │ Python Interop        │  │
│  │ System        │ Engine        │ Layer                 │  │
│  │ Typed message │ COW snapshots │ @python def dispatch, │  │
│  │ passing,      │ at instruction│ optional microVM      │  │
│  │ completion    │ boundaries,   │ isolation             │  │
│  │ events,       │ resume from   │                       │  │
│  │ lifecycle     │ checkpoint    │                       │  │
│  ├───────────────┴───────────────┴───────────────────────┤  │
│  │ LLM Gateway                                           │  │
│  │ Centralized call management, throttling, transparent   │  │
│  │ retry, checkpoint-on-unavailability                    │  │
│  ├───────────────────────────────────────────────────────┤  │
│  │ Memory Layer                                          │  │
│  │ ┌─────────────────┐ ┌──────────────┐ ┌────────────┐  │  │
│  │ │ Operational Mem  │ │ Knowledge    │ │ Reflection │  │  │
│  │ │ (SQLite)         │ │ Base         │ │ System     │  │  │
│  │ │ 4 scopes:        │ │ (LanceDB)    │ │ Post-run   │  │  │
│  │ │ agent_run, run,  │ │ 5 scopes     │ │ analysis,  │  │  │
│  │ │ agent, user      │ │ Vector       │ │ prompt     │  │  │
│  │ │                  │ │ search       │ │ enrichment │  │  │
│  │ └─────────────────┘ └──────────────┘ └────────────┘  │  │
│  └───────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│  Trace / Observability                                      │
│  Structured trace files: state transitions, prompt I/O,     │
│  LLM costs, channel events, errors                          │
├─────────────────────────────────────────────────────────────┤
│  Studio (optional, dagent studio)                           │
│  FastAPI backend + React frontend                           │
│  Live agent graph, state inspector, trace viewer            │
│  Communicates with agent processes via RPC (separate proc)  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ Agent Designer (itself a dagent, separate process)     │  │
│  │ Conversational agent design: elicits requirements,     │  │
│  │ proposes state machines, generates .dg files + tests.  │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

**Data flow for a single agent run**:

1. CLI invokes the bootstrapper, which resolves the correct runtime via `uv`
2. Compiler reads `.dg` files, resolves references, validates structure, produces IR (graph of Python class instances)
3. Runtime walks the IR graph with execution pointers — state transitions, defs, control flow
4. When a `prompt:` block is reached, the executor sends the request through the LLM Gateway
5. LLM Gateway throttles, retries transient errors, returns typed output (validated against the record schema)
6. Memory reads/writes go to SQLite (operational) or LanceDB (knowledge base), scoped by the access path
7. Channel sends/receives coordinate between concurrent agents within the process
8. Checkpoint Engine snapshots state at each instruction boundary (COW)
9. All activity is recorded in the trace file
10. After run completion, the Reflection System analyzes the trace and produces improvement suggestions

### Architecture Decision Records (ADRs)

#### ADR-001: Channel-based concurrency with declarative sugar

**Context**: Dagent needs a concurrency model that supports simple patterns (map-reduce, pipelines) with low cognitive overhead while also enabling complex coordination (group chat, adaptive orchestration, dynamic spawning).

**Decision**: Use channels and events as the foundational concurrency primitive (inspired by CSP/Go channels), with declarative orchestration blocks (`pipeline:`, `concurrent:`, etc.) as syntactic sugar that compiles down to channel patterns.

**Alternatives considered**:
- **(A) Explicit spawn with mailboxes (Erlang/actor model)**: Too verbose for simple patterns; users must manage agent lifecycles manually.
- **(B) Declarative patterns only**: Insufficient for complex or dynamic coordination; escape hatches become ad-hoc.
- **(C) Hybrid without shared foundation**: Two mental models without a unifying primitive; unclear when to use which.

**Consequences**:
- Sequential flows are expressed via orchestrator agents that spawn and await Completion Events, which is slightly more verbose than a built-in `pipeline` keyword but consistent with the model.
- Declarative sugar keeps simple cases simple.
- All orchestration patterns can be expressed in terms of channels, making the system extensible.
- The runtime must implement an efficient event loop / channel scheduler.

## Quality Attributes

### Security

Dagent's security model is fundamentally different from typical AI agent frameworks. In most frameworks, the LLM directly invokes tools, executes shell commands, and triggers side effects -- the LLM is the actor. In Dagent, **the LLM only produces structured data (records)**. All actions are triggered by deterministic code written by the agent author in `.dg` files. The LLM cannot escape the `prompt:` block; it returns a record, and the surrounding code decides what to do with it.

The attack surface is not "what can the LLM be tricked into doing?" but "what did the agent author wire up?" -- which is explicit, auditable, and visible in the source.

#### LLM Output Is Data, Not Execution

A prompt returns a record. Even if malicious input causes the LLM to produce unexpected field values (e.g., a `recommendation` field containing shell injection text), the runtime treats it as a string in a typed record field. It only becomes dangerous if the agent author explicitly passes that string to a `@python def` that executes it -- which is visible in the code and the author's responsibility.

Record validation narrows this further: a field typed `verdict: enum(approve, request_changes, needs_discussion)` cannot produce an arbitrary string. Enum constraints, type checking, and record structure limit what the LLM can express.

#### Agent Author as Trust Boundary

The person writing the `.dg` file introduces risk through `@python def` blocks, the external APIs they call, and the file paths they access. This is the same trust model as writing any software. The `.dg` file is the auditable artifact -- code review of `.dg` files reveals exactly which side effects an agent can trigger, because all side effects flow through explicit `@python def` declarations and deterministic control flow.

#### Built-In Tool Security

Dagent ships default tools (web search, file read/write, shell execution, HTTP requests) accessible via `@python def`. These have configurable security limits enforced by the runtime before execution:

```toml
# dagent.toml
[security.tools]
file_read  = { allow = ["./workspace/**", "./docs/**"], deny = ["/etc/**", "~/.ssh/**"] }
file_write = { allow = ["./workspace/**"], deny = ["**/*.dg"] }
shell      = { allow = ["git", "npm", "pytest"], deny = ["rm -rf", "sudo"] }
http       = { allow = ["*.github.com", "api.example.com"], deny = ["*.internal.corp"] }
web_search = { enabled = true }
```

Allow/deny lists use glob patterns. Denied operations raise a runtime error (catchable with `try/recover`). The `deny` list for `file_write` on `**/*.dg` prevents agents from modifying their own code (reflection prompt suggestions go through the developer approval flow instead).

#### Isolation via MicroVMs

For high-risk operations (running untrusted code, processing untrusted input, agents with broad shell access), individual `@python def` blocks can run in isolated microVMs with configurable network access:

```toml
# dagent.toml
[security.isolation]
enabled = false                  # off by default for local dev
backend = "firecracker"          # firecracker | docker | none

[security.isolation.profiles]
sandboxed  = { network = "none",       filesystem = "read-only",      timeout = 30 }
restricted = { network = "allow-list", filesystem = "workspace-only", timeout = 120 }
open       = { network = "full",       filesystem = "full",           timeout = 600 }
```

```dagent
@python(isolation = "sandboxed")
def analyze_untrusted_code(code: str) -> AnalysisResult:
  # Runs in a microVM: no network, read-only filesystem
  import ast
  return analyze(ast.parse(code))

@python(isolation = "restricted")
def fetch_external_data(url: str) -> str:
  # Runs in a microVM: allow-listed network, workspace-only filesystem
  import httpx
  return httpx.get(url).text

@python
def lookup_kb(issue: str) -> list[str]:
  # No isolation -- runs in host process (default)
  import dagent_tools.kb as kb
  return kb.search(issue, limit=5)
```

Default is no isolation (host Python process) because most development is local and trusted. Isolation is opt-in per tool and configurable per deployment environment.

#### What Dagent Does NOT Protect Against

- **Malicious agent authors**: If the developer writes a destructive `@python def`, Dagent runs it. The `.dg` file is the trust boundary, not a sandbox for the developer.
- **Prompt injection via input data**: Untrusted input interpolated into prompts may cause unexpected LLM output. But since output is constrained to typed records, the impact is limited to unexpected field values -- not arbitrary execution.
- **Exfiltration via LLM output**: The LLM could encode sensitive prompt data into output fields. This is a general LLM risk. Mitigation: do not interpolate secrets into prompts.

### Reliability

Reliability in Dagent addresses three dimensions: LLM call failures, agent crash recovery, and data consistency.

#### Centralized LLM Call Management

All LLM calls from all agents flow through a single runtime-managed LLM gateway. This gateway is responsible for:

- **Request throttling**: Rate-limits outbound requests per provider/model to minimize rate-limit errors. Configurable in `dagent.toml`.
- **Transparent retry for transient errors**: Rate-limit responses (429), server errors (5xx), and network timeouts are retried automatically with exponential backoff. These retries are invisible to the agent -- they do **not** count toward the `try/recover` retry budget defined in agent code.
- **Persistent API unavailability**: If an LLM provider remains unavailable beyond a configurable timeout (`llm_unavailable_timeout`), the runtime checkpoints all running agents and suspends execution. The agent can be resumed once the API is available again via `dagent resume`.

```toml
[llm]
default_model = "sonnet"
max_concurrent_requests = 10      # per-provider throttle
llm_unavailable_timeout = 120     # seconds before checkpoint-and-suspend
```

The distinction is clear: transient failures are the runtime's problem; persistent failures are surfaced to the operator. Agent code never sees rate-limit errors.

#### Checkpoint and Resume

Checkpoint-based resume is a required feature. The runtime checkpoints agent state at **instruction boundaries** -- after each instruction completes and the agent is in a clean, consistent state. Checkpoints are never taken mid-instruction, because intermediate state may contain partial writes or skewed data.

Instruction boundaries are natural consistency points: all side effects of the instruction have been committed, prompt results have been assigned, and the context dictionary is stable.

A checkpoint captures:
- Agent state machine position (current state, context dictionary)
- `prompt_context` history for all active conversations
- Channel buffers (pending messages)
- Memory writes since last checkpoint (operational memory + knowledge base)
- Data store snapshot (see Data Integrity below)

```bash
# Resume a previously suspended or crashed agent
dagent resume <run-id>

# List resumable runs
dagent runs --resumable
```

State transitions are also checkpoint boundaries (a `transition` is itself an instruction):

```toml
[runtime]
checkpoint_on_state_transition = true  # default: true
```

#### Idempotency

Idempotency is the agent author's responsibility, not something the framework can determine automatically. Whether an agent is safe to resume (eventually consistent) or requires a specific repair procedure depends on the agent's side effects -- external API calls, database writes, notifications sent.

Dagent addresses this through tooling rather than runtime enforcement:

- **Design-time assistance**: A Claude skill (`dagent-idempotency-advisor`) helps agent authors design and review agents for idempotency issues. It identifies non-idempotent side effects, suggests guard patterns (deduplication keys, at-least-once vs exactly-once semantics), and advises on recovery strategies.
- **Documentation convention**: Agent authors declare their resumability posture in the agent file header as a comment, making it visible to operators and tooling:

```dagent
# resume: safe          -- idempotent, safe to resume from any checkpoint
# resume: manual        -- requires review before resuming (see repair.md)
# resume: unsafe        -- must restart from scratch; side effects are not idempotent
```

The runtime does not enforce these declarations -- they are documentation for operators and the Studio UI, which can display warnings when resuming an agent marked `manual` or `unsafe`.

### Data Integrity

Data integrity is handled by the checkpoint system. Since checkpoints are taken at every instruction boundary (clean, consistent state), the data store snapshot is always consistent by construction.

- Checkpoints use **copy-on-write** where the underlying storage supports it (SQLite WAL mode, LanceDB versioning) -- only changed pages are copied, making per-instruction checkpoints cheap
- On recovery, the runtime restores the data store to the last checkpoint snapshot -- no partial state, no repair needed
- Work done between the last checkpoint and the crash (at most one instruction's worth) is lost, which is acceptable since a single instruction is the smallest unit of meaningful progress

### Privacy

Not a framework concern. All agent state (memory, checkpoints, traces) is stored locally on the machine running the agent. What data is sent to LLM providers is determined by the agent's prompt blocks -- this is the responsibility of the agent author and operator, not the framework.

### Scalability

Not in scope for the initial release. The CLI runs a single agent process locally. Multi-agent concurrency (channels, `spawn`) happens within that single process. Distributed execution across machines may be explored in the future but is not an HLD concern.

### Latency

Dominated by LLM call round-trips, which are outside Dagent's control. Framework overhead (DSL interpretation, checkpoint COW snapshots, memory reads/writes to local SQLite/LanceDB) is negligible in comparison.

### Error Messages

Error message quality is critical for a DSL — it determines whether users can self-diagnose problems. The IR's source location backlinks ensure every error points to the original `.dg` source. Three categories:

**Compile errors** — point to the exact line and column in the `.dg` file with a human-readable explanation. Inspired by Rust/Elm-quality diagnostics:

```
error: Unknown record type 'Findings' in output declaration
  --> agents/researcher.dg:24:14
   |
24 |     output: Findings
   |             ^^^^^^^^ did you mean 'Finding'?
   |
   = help: available records: Finding, Claim, Subtopic
```

**Runtime type errors** — show the expected record schema, what the LLM actually returned, and which field failed validation. Source location comes from the IR backlink on the prompt block node:

```
error: LLM output validation failed for prompt at agents/researcher.dg:31
  expected: Finding { subtopic: str, claims: list[Claim], confidence: float }
  received: { "subtopic": "quantum", "claims": "none found" }
                                      ^^^^^^ expected list[Claim], got str
  in state: researching (agent: researcher, run: #42)
```

**Channel/concurrency errors** — deadlock detection with a trace of which agents are waiting on which channels:

```
error: Deadlock detected — 2 agents blocked
  agent 'researcher' waiting on channel 'findings' (receive) at agents/researcher.dg:45
  agent 'synthesizer' waiting on channel 'claims' (receive) at agents/synthesizer.dg:12
  no agent is sending to either channel
  in state: research_team.researching (run: #42)
```

All errors include the source location (`file:line:column`), the current agent/state, and the run ID for correlation with traces and Studio.

### Observability, Debugging, and Development Environment

#### Running Agents (CLI)

The `dagent run` command executes an agent with basic progress logging to the terminal:

```bash
$ dagent run research_team.dg --input '{"topic": "quantum logistics", "depth": "moderate"}'

[research_team] started
[research_team] state: planning
[research_team] state: researching (3 sub-agents)
[research_team] state: researching (iteration 2, 1 low confidence)
[research_team] state: debating (2 rounds)
[research_team] state: synthesizing
[research_team] state: done
[research_team] completed (1m46s, 14 prompts, ~$0.34)
```

Compact, high-level, no noise. State transitions, sub-agent counts, duration, prompt count, cost. All detailed work happens in Studio.

#### Trace Format

Traces are the connective tissue between the runtime, Studio, reflection system, and testing framework. A trace is a structured event log (JSON Lines) where each event carries:

- **Timestamp** (monotonic + wall clock)
- **Agent ID** and **parent span ID** (for nesting sub-agents)
- **Source location** (file, line, column) — from the IR node's backlink to the `.dg` source
- **Event type** and type-specific payload

Core event types:

| Event Type | Payload |
|------------|---------|
| `state_transition` | from_state, to_state, context snapshot |
| `prompt_request` | model, instructions text, output schema, prompt_context ID |
| `prompt_response` | raw LLM output, parsed record, token counts, cost, latency |
| `channel_emit` | channel name, event type, payload |
| `channel_receive` | channel name, event type, payload |
| `memory_write` | scope, path, value |
| `memory_read` | scope, path, value (or miss) |
| `agent_spawn` | child agent ID, agent type, parameters |
| `agent_complete` | agent ID, result or error, duration |
| `checkpoint` | checkpoint ID, data store snapshot reference |
| `error` | error category, message, stack trace |

The source location on every event is what makes Studio's "click on a trace event, jump to the `.dg` line" workflow possible. It also enables the reflection system to attribute prompt quality issues to specific source locations.

#### Dagent Studio (Browser-Based IDE)

Studio is the primary development environment for Dagent agents. It is a browser-based application served by the runtime on a local HTTP port. It is both an IDE for building agents and a debugger for running them.

**Technology stack**: Python backend (FastAPI) serving a TypeScript/React frontend. The backend exposes a WebSocket connection for live agent state updates and a REST API for trace retrieval, memory/KB browsing, and agent management. The frontend uses a graph visualization library (e.g., React Flow) for the visual state machine editor, and a code editor component (e.g., CodeMirror) for `.dg` file editing with syntax highlighting. This split is necessary because the rich interactive features (drag-and-drop graph editing, live animation, checkpoint controls, trace replay with scrubbing) exceed what Python-only web frameworks (NiceGUI, Gradio, Streamlit) can reasonably deliver. The frontend is bundled with the Python package -- `dagent studio` starts the backend and opens the browser, no separate npm install required.

```bash
dagent studio                   # open Studio (no agent running)
dagent studio research_team.dg  # open Studio with an agent loaded
dagent run --studio agent.dg    # run agent with Studio attached
```

Studio has two major modes: **Edit mode** (building and editing agents) and **Run mode** (executing, debugging, and analyzing).

##### Edit Mode

**Visual State Machine Editor**: State machines are painful to write and maintain as text. Studio provides a drag-and-drop graph editor where developers can:
- Create states as nodes on a canvas
- Draw transitions between states by connecting nodes
- Click a state node to edit its body (the procedural logic inside the state) in a code editor pane
- Add/remove interrupt handlers as special nodes connected to the state machine
- See the full agent graph: which sub-agents this agent spawns, and how they connect via channels

The visual editor and the `.dg` text are always in sync. Editing the graph updates the file. Editing the file updates the graph. Developers can switch between the visual and text views at any time. The `.dg` file remains the source of truth.

**Code Editor**: A built-in code editor for `.dg` files with:
- Syntax highlighting for the Dagent DSL
- Inline errors from the parser (underlined, with messages)
- Autocomplete for record fields, enum values, memory paths, agent names
- Go-to-definition for agents, records, enums, defs (including across imported files)
- Inline documentation: hover over a record to see its comments, hover over a memory path to see what scope it targets
- Side-by-side view: code on the left, visual state machine on the right

**Record Editor**: A form-based view for editing records. Developers can:
- Add/remove/reorder fields
- Set types, defaults, and enum values from dropdowns
- Edit field comments (which serve as LLM output instructions) in a dedicated column
- Preview how the record will appear to the LLM when used in a `prompt:` output clause

**Project Navigator**: File tree of `.dg` files, organized by agents, records, and shared enums. Shows import dependencies between files.

##### Run Mode

When an agent is running (or a past trace is loaded), Studio switches to Run mode with these panels:

**Agent Graph (live)**: The visual state machine, but now animated:
- Active state is highlighted; completed states are grayed
- Sub-agents appear as child graphs when spawned
- Channel connections between agents shown as edges with event counts
- Failed agents marked red; low-confidence results marked yellow
- Click any node to inspect its detail

**Prompt Inspector**: Click any prompt call to see:
- Full text sent to the LLM (after interpolation, record schema injection, reflection enrichment, compaction)
- Raw LLM response and how it was parsed into the output record
- Token counts, latency, cost
- Diff view: before vs. after compaction
- Which reflections were injected and why

**Checkpoint Controls**: Set checkpoints on state transitions, prompt calls, sub-agent spawns, channel events, or memory/KB operations. At a checkpoint:
- Inspect context dictionary, memory scopes, KB contents, prompt_context history
- Modify context values, inject memory entries, force channel events
- Step one operation at a time, continue, force a transition, or abort
- Checkpoints can be set before the run or hot-added during execution

**Data Store Browser**: Unified viewer for all storage:
- Operational memory: browse the path tree, filter by scope
- Knowledge base: browse collections, run semantic searches, inspect chunks
- Reflection store: review pending suggestions, approve/reject from the UI

**Timeline**: Horizontal timeline with state transitions, prompt calls (with duration bars), sub-agent swim lanes, channel events, and memory/KB markers. Scrub back and forth; click any element to inspect it.

**Trace Replay**: Load past runs and replay them as if live:
- Renders agent graph, timeline, all panels
- Set retrospective checkpoints to inspect state at any point
- **Trace comparison**: two traces side by side, differences highlighted (divergent states, different prompt outputs)

##### Testing Panel

Covered in detail below. Studio integrates the test runner with visual results: which test cases passed, which prompts produced unexpected output, coverage of states and transitions.

##### Agent Designer

###### Problem

Domain experts need to build agent workflows but don't write code. The current workflow assumes someone -- a developer or an external coding agent -- produces the `.dg` files, but this creates a gap: external coding agents have no `.dg` training data, and developers may not be available. There is no path from "I want an agent that handles customer support with escalation" to a working `.dg` file that stays entirely within Studio.

###### Solution

The Agent Designer is an AI-powered agent design system built into Studio. It is itself a dagent -- a multi-agent program running on the Dagent runtime that helps domain experts create agents through conversation. The domain expert describes what they want in natural language, the Agent Designer elicits requirements, proposes state machines, generates `.dg` files and records, and produces tests. The entire lifecycle -- from idea to running agent -- stays inside Studio.

###### User Workflow

1. **Initiate**: Domain expert opens Studio, selects "New Agent" or "Modify Agent", and describes the desired behavior in natural language (e.g., "I want a support bot that triages tickets, tries to diagnose the issue, and escalates to a human after 3 failed attempts").

2. **Requirements Elicitation**: The Agent Designer asks clarifying questions through a conversational interface:
   - "What triggers a failure? A customer saying they're not satisfied, or the bot being unable to find a KB match?"
   - "What information should the escalation include? Just the ticket, or a conversation summary?"
   - "Should the bot handle priority changes mid-conversation?"

   The domain expert answers in natural language. The Designer synthesizes answers into a structured requirements summary displayed alongside the conversation.

3. **Architecture Proposal**: The Designer proposes a state machine, rendered visually on the Studio canvas in real-time:
   - States appear as nodes (e.g., `greeting`, `diagnosing`, `escalating`, `done`)
   - Transitions appear as edges between nodes
   - The domain expert sees the agent's structure as a flowchart while the Designer explains the rationale for each state

4. **Record Generation**: The Designer generates records with semantic comments:
   - Data structures for inputs, outputs, and intermediate data (e.g., `Ticket`, `AgentResponse`, `EscalationRequest`)
   - Enum definitions for constrained fields (e.g., `Priority`, `SupportAction`)
   - The domain expert reviews records in a form view -- field names, types, and descriptions are all readable without code knowledge

5. **Prompt Crafting**: The Designer writes `instructions:` blocks for each prompt, wiring in the correct record references and context variables. The domain expert reviews what the LLM will be asked to do at each step.

6. **Iterative Refinement**: The domain expert reviews the visual graph and generated code, and requests changes in natural language:
   - "Add a priority interrupt that escalates critical tickets immediately"
   - "Move the KB lookup before the diagnosis prompt"
   - "Add a loop limit of 5 on the diagnosis state"

   The Designer modifies the `.dg` files and updates the visual graph. Changes are shown as diffs: before/after for both the graph and the code.

7. **Test Generation**: The Designer generates Level 1 (deterministic) and Level 2 (prompt unit) tests:
   - Test cases for the happy path and key edge cases (e.g., escalation after max failures, priority interrupt mid-conversation)
   - Mock definitions for external dependencies (`@python def` stubs)
   - The domain expert reviews test descriptions in plain language (e.g., "Test: escalation happens after 3 failed diagnosis attempts")

8. **Run and Debug**: The domain expert runs the agent directly from Studio, using Run mode to observe execution, inspect prompts, and identify issues. If behavior is wrong, they return to the Designer conversation to iterate.

###### Sub-Agent Architecture

The Agent Designer is itself a multi-agent dagent program, exercising the same orchestration patterns it helps users build. Its internal architecture:

| Sub-Agent | Role | Output |
|-----------|------|--------|
| **Requirements Elicitor** | Conversational agent that asks clarifying questions, identifies ambiguities, and synthesizes structured requirements | `RequirementsSpec` record |
| **Architect** | Proposes state machines, orchestration patterns (sequential, concurrent, handoff), and channel topology based on requirements | State machine graph + orchestration plan |
| **Record Designer** | Defines data structures with semantic comments, choosing appropriate types, enums, and field descriptions | `.dg` record and enum definitions |
| **Prompt Crafter** | Writes `instructions:` blocks for each prompt, selecting the right context variables and output records | Prompt blocks within agent definitions |
| **Test Generator** | Produces Level 1 and Level 2 tests covering happy paths, edge cases, and state machine transitions | `.test.dg` files |
| **Reviewer** | Reviews the generated agent for common anti-patterns: unbounded loops, missing error handling, overly broad prompts, missing state transitions | Review feedback or approval |

The orchestrator coordinates these sub-agents in a pipeline with iterative refinement loops: requirements → architecture → records → prompts → tests → review → (iterate if review finds issues).

###### Dogfooding and Bootstrapping

The Agent Designer is the **first non-trivial user of Dagent**. Building it exercises multi-agent orchestration, state machines, channels, shared memory, prompt blocks with structured output, and the testing framework. If the Designer cannot be built effectively in Dagent, it signals a problem with the framework itself. This creates a healthy forcing function: the framework must be good enough to build its most important feature.

The Designer also solves the **bootstrapping problem**. External coding agents (Claude Code, Cursor, etc.) have no `.dg` training data because the language doesn't exist in their training corpus. The Agent Designer sidesteps this entirely: it has the DSL grammar specification baked into its prompts and validated output via record schemas. It doesn't need to have seen millions of `.dg` files -- it has the authoritative language spec as context and the compiler as a validation backend. After generating `.dg` code, the Designer invokes the compiler to validate it and iterates on parse errors automatically.

**DSL grammar as context**: The core DSL syntax (records, states, prompts, channels, control flow) is included directly in the Designer's prompt. For extended constructs and edge cases, the Designer is instructed to query its KB (agent-scoped, indexed with the full grammar reference) for what it needs. This balances prompt size with completeness — the exact partitioning between in-prompt core and KB-indexed reference will require experimentation to optimize.

**`@python def` generation**: The Designer generates complete `@python def` blocks for small inline functions and `@python:` import blocks for existing Python libraries. There is no signature-only mode — Python has no separation between declaration and implementation. The Designer writes the full function body for simple cases (data formatting, API calls) and imports for everything else.

###### Compensating for Early Studio Limitations

In Studio v1, the Agent Designer compensates for missing manual editing features. Domain experts don't need a drag-and-drop graph editor if they can say "move the escalation check before the diagnosis loop" and the Designer makes the change. Manual graph editing becomes a power-user feature introduced in Studio v2/v3, not a prerequisite for agent creation. The Agent Designer reduces the minimum viable Studio to: a conversation panel, a read-only visual graph, and Run mode.

###### File Persistence

The `.dg` file is the source of truth, not the Designer's session history. The Designer writes out `.dg` files at checkpoint moments:
- When the user triggers a run
- When the user explicitly saves
- After a configurable delay since the last modification (auto-save)

This means the Designer works equally well on files created manually, by external coding agents, or by a previous Designer session.

###### Modifying Existing Agents

The Agent Designer supports both creating new agents and modifying existing ones. When modifying:
- The Designer loads the existing `.dg` file (the source of truth) and renders it visually
- The domain expert describes the desired change in natural language
- The Designer analyzes the current structure, proposes modifications, and shows diffs
- Existing tests are updated or new tests are added to cover the changed behavior

This mode is critical because agents evolve: business rules change, new edge cases emerge, and integration points shift. The domain expert should be able to iterate on agents the same way they created them -- conversationally, with visual feedback.

###### CLI Access

The Agent Designer is available via CLI (`dagent design`) as well as Studio. The CLI mode enables bootstrapping new agent projects without Studio:

```bash
dagent design                         # interactive conversational design
dagent design --from requirements.md  # seed from a requirements document
```

The development approach is CLI-first: get the Designer running as a CLI conversation first, then integrate into Studio for the visual feedback loop. This derisks the Studio dependency — the Designer's core value (conversational agent creation) works without a browser.

###### Process Isolation

The Agent Designer runs as a **separate process** from Studio. Studio monitors the Designer process and communicates via RPC (e.g., JSON-RPC over a local socket). This ensures that bugs in the Designer dagent or its dependencies cannot crash Studio. Studio remains a stable observation and control plane; the Designer is the volatile execution plane.

This separation also applies to any dagent run observed by Studio — the agent runs in its own process, Studio connects to it for live state updates. The RPC protocol is the same whether Studio is observing the Agent Designer or a user-built agent.

#### Testing Framework

Dagent provides a built-in testing framework for verifying agent behavior. Tests are written in `.dg` files and run via CLI or Studio.

The core challenge of testing agents is that LLM responses are nondeterministic. Dagent's testing approach addresses this by providing three levels of testing: deterministic tests (no LLM), mock-LLM tests (controlled responses), and evaluation tests (real LLM with assertions on output quality).

##### Test File Structure

Test files live alongside agent files and use a `.test.dg` extension:

```
project/
  agents/
    researcher.dg
    researcher.test.dg
  support_bot.dg
  support_bot.test.dg
  research_team.dg
  research_team.test.dg
```

```bash
dagent test                           # run all tests
dagent test support_bot.test.dg       # run specific test file
dagent test --filter "escalation"     # run tests matching name
```

##### Level 1: Deterministic Tests (no LLM)

Test defs, state transitions, and control flow logic without any LLM calls. All prompts are replaced with mock responses provided in the test.

```dagent
# support_bot.test.dg

import support_bot, Ticket, AgentResponse, Priority from ./support_bot.dg

test "escalation after 3 failed attempts":
  # Mock all prompts to return controlled responses
  mock prompts:
    "greeting" -> AgentResponse(text: "Hello!", actions: [none])
    "diagnosing" -> AgentResponse(text: "Not sure.", actions: [none])

  # Mock the knowledge base lookup
  mock lookup_kb -> ["No results found"]

  ticket = Ticket(
    id: "T-100",
    customer_name: "Alice",
    issue: "login fails",
    priority: medium
  )

  # Provide channel inputs that will be consumed by await
  mock channel customer_input:
    - CustomerMessage(text: "Still broken")
    - CustomerMessage(text: "Tried that, didn't work")
    - CustomerMessage(text: "This is frustrating")

  result = run support_bot(ticket)

  # Assertions
  assert result == null  # escalated, no resolution
  assert_state_visited "escalating"
  assert_state_visited "done"
  assert_emitted escalations, count=1
  assert_memory_stored "agent.patterns", issue_type: "login fails", worked: false

test "direct resolution on known issue":
  mock prompts:
    "greeting" -> AgentResponse(text: "Hello!", actions: [none])
    "diagnosing" -> AgentResponse(text: "Found it!", actions: [close_ticket])
    "solving" -> AgentResponse(text: "Reset your password.", actions: [close_ticket])

  mock lookup_kb -> ["Password reset: Go to settings > security > reset"]

  mock channel customer_input:
    - CustomerMessage(text: "Can't log in since this morning")

  ticket = Ticket(id: "T-101", customer_name: "Bob", issue: "login fails", priority: low)
  result = run support_bot(ticket)

  assert result != null
  assert_state_not_visited "escalating"
  assert_state_sequence ["greeting", "diagnosing", "solving", "done"]
```

Deterministic tests verify that the agent's control flow logic is correct: the right states are visited in the right order, the right channels are emitted to, and the right memory operations occur. The LLM is completely mocked out.

##### Level 2: Prompt Unit Tests (mock LLM with controlled input/output)

Test individual prompts in isolation. Verify that the prompt is constructed correctly (right interpolation, right record schema) and that the output parsing works.

```dagent
# researcher.test.dg

import researcher, Subtopic, Finding, Claim from ./agents/researcher.dg

test "researcher prompt includes existing findings":
  subtopic = Subtopic(
    name: "quantum algorithms",
    specialist: technical,
    questions: ["What algorithms exist?"]
  )

  # Provide controlled search results
  mock web_search -> ["Paper 1: Grover's algorithm", "Paper 2: QAOA"]

  # Provide existing findings in shared memory
  mock shared.load_run.findings.subtopic["quantum algorithms"].data = Finding(
    subtopic: "quantum algorithms",
    claims: [Claim(statement: "Grover's provides quadratic speedup", evidence: "...", confidence: 0.9)],
    confidence: 0.9,
    sources_needed: []
  )

  # Capture the prompt that would be sent to the LLM
  captured = capture_prompt researcher(subtopic, shared=memory)

  # Assert on the prompt contents
  assert "Existing findings from others:" in captured.instructions
  assert "Grover's provides quadratic speedup" in captured.instructions
  assert captured.output_type == Finding

  # Now test with a controlled LLM response
  mock prompts:
    "research" -> Finding(
      subtopic: "quantum algorithms",
      claims: [
        Claim(statement: "QAOA shows promise for logistics", evidence: "Paper 2", confidence: 0.6)
      ],
      confidence: 0.6,
      sources_needed: ["benchmark dataset"]
    )

  result = run researcher(subtopic, shared=memory)

  assert result.confidence == 0.6
  assert len(result.claims) == 1
  assert_memory_stored shared, "run.findings.subtopic[\"quantum algorithms\"].data"
```

##### Level 3: Evaluation Tests (real LLM, quality assertions)

Test with the actual LLM to verify output quality. These tests are more expensive and nondeterministic, so they use statistical assertions and are typically run less frequently (e.g., on CI before merges).

```dagent
# research_team.eval.dg

import research_team, ResearchQuery, FinalReport from ./research_team.dg

eval "research produces coherent report":
  query = ResearchQuery(
    topic: "renewable energy storage",
    depth: shallow,
    constraints: ["focus on battery technology"]
  )

  result = run research_team(query)

  # Structural assertions
  assert result.confidence > 0.3
  assert len(result.sections) >= 2
  assert len(result.open_questions) > 0

  # Quality assertions: use the LLM itself to evaluate
  quality = prompt:
    instructions:
      Rate this research report on a scale of 1-10 for:
      - Relevance to the topic "renewable energy storage"
      - Coherence of the sections
      - Quality of evidence for claims

      Report:
      {result}
    output: QualityScore

  assert quality.relevance >= 5
  assert quality.coherence >= 5

eval "research improves on second run" (runs=2):
  # Run the same query twice to verify the reflection system helps
  query = ResearchQuery(topic: "AI in healthcare", depth: moderate)

  result_1 = run research_team(query)
  result_2 = run research_team(query)  # should benefit from reflection

  assert result_2.confidence >= result_1.confidence
```

Evaluation tests use `eval` instead of `test` to signal that they invoke real LLM calls. They can use the LLM itself as a judge (LLM-as-judge pattern) for quality assessment. The `runs=N` parameter runs the same test multiple times to check consistency or improvement.

##### Test Assertions Reference

```dagent
# Value assertions
assert expression
assert expression, "failure message"

# State machine assertions
assert_state_visited "state_name"
assert_state_not_visited "state_name"
assert_state_sequence ["s1", "s2", "s3"]   # exact order

# Channel assertions
assert_emitted channel_name                 # at least one event
assert_emitted channel_name, count=N        # exactly N events
assert_emitted channel_name, matching: predicate

# Memory assertions
assert_memory_stored "scope.path.to.key"
assert_memory_stored "scope.path", field: value

# Prompt assertions (with capture_prompt)
assert "text" in captured.instructions
assert captured.output_type == SomeRecord
assert captured.reflection_injections > 0

# Evaluation assertions (for eval tests)
# These are normal assertions but expected to be used with LLM-as-judge
```

##### Running Tests in Studio

Studio's Testing Panel provides:
- A test explorer listing all test files and test cases
- Run individual tests, files, or the full suite
- Visual results: green/red per test, with failure details
- For deterministic tests: click a failed test to see the trace, including which state or assertion failed
- For prompt tests: click to see the captured prompt and compare against expectations
- For eval tests: see quality scores across runs, track improvement over time
- **Coverage view**: which states, transitions, and prompts are exercised by the test suite, and which are untested

#### In-Code Debug Hooks

```dagent
agent support_bot(ticket: Ticket) -> str:
  state diagnosing:
    msg = await customer_input

    # Appears in Studio log panel and trace files
    debug "Received: {msg.text}, attempts: {ctx.failed_attempts}"

    # Runtime error if violated -- triggers Studio checkpoint
    assert ctx.failed_attempts < 10, "Too many failed attempts"
```

`debug` statements appear in Studio and traces. Suppressed in CLI-only mode unless the run fails.
`assert` always runs. On failure: clear error with context snapshot. In Studio: automatic checkpoint.

#### Configuration

```toml
# dagent.toml
[studio]
port = 4200
auto_open_browser = true

[traces]
enabled = true
dir = ".dagent/traces"
retention = "30d"
max_size_mb = 50
include_prompt_payloads = true
include_memory_operations = true
include_kb_operations = true

[cost_tracking]
enabled = true

[testing]
eval_parallel = false          # run eval tests sequentially by default (cost control)
eval_cost_limit = 5.00         # abort eval suite if cumulative cost exceeds this
```

## Open Questions

No open questions remain. All architectural decisions have been resolved and documented in this HLD.

### Feature Roadmap

The HLD is designed to be sliced into smaller feature designs. The following roadmap defines the order in which features should be designed and implemented. Each phase produces a usable system and each feature design can reference the HLD as its north star.

**Phase 1 — Minimum Viable Language** (goal: Example 1 works end-to-end)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 1 | **DSL Compiler** — lexer, parser, compilation to Dagent IR, expressions, variables, control flow (if/else, for/while, match), `def` | — | Everything |
| 2 | **Record & Type System** — record/enum definitions, parse-time structural checks, runtime validation | 1 | Typed data throughout |
| 3 | **Prompt Blocks & LLM Integration** — `prompt:`/`instructions:`/`output:`, record schema injection (semantic comments), Claude SDK | 1, 2 | Agents can call LLMs |
| 4 | **Python Interop** — `@python def`, type marshaling Dagent <-> Python | 1, 2 | Real-world side effects |
| 5 | **Error Handling** — `try/recover` with retries and fallback values | 1 | Robustness |
| 6 | **CLI Runner v1** — `dagent run`, progress logging, `pyproject.toml` bootstrapping via uv | 1-5 | You can actually run agents |

*Milestone: A single-file, single-agent program like the Code Reviewer (Example 1) runs from CLI and produces a typed result.*

**Phase 2 — Stateful Agents** (goal: single complex agents with multi-turn conversations)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 7 | **State Machines** — states, transitions, context dictionary | Phase 1 | Multi-step agent behavior |
| 8 | **Import System** — cross-file records, enums, agents; dependency resolution | 1, 2 | Multi-file projects |
| 9 | **Prompt Context & Compaction** — named `prompt_context`, multi-turn LLM memory, overflow compaction | 3, 7 | Conversational agents |
| 10 | **Tracing v1** — structured trace files (state transitions, prompt I/O, costs) | Phase 1, 7 | Post-mortem debugging |

*Milestone: Support Bot (Example 3 minus channels/interrupts) works — a stateful agent that maintains conversation context across states.*

**Phase 3 — Multi-Agent Orchestration** (goal: Examples 2, 3, 4 work fully)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 11 | **Channel System** — typed channels, `emit`, `await`, completion events, backpressure/buffering semantics | Phase 1, 2 | Inter-agent communication |
| 12 | **Agent Spawning** — `spawn_and_wait`, `spawn_concurrent`, `spawn` (fire-and-forget), long-lived agents | 7, 8, 11 | Multi-agent programs |
| 13 | **Interrupts & Lifecycle** — `interrupt` handlers, `lifecycle` channel, cascade shutdown, per-agent timeouts | 7, 11, 12 | Reactive behavior, graceful shutdown |
| 14 | **Operational Memory** — 4 scopes, store/load API, `shared=memory`, SQLite backend, concurrent write semantics | Phase 1, 12 | Cross-agent knowledge sharing |

*Milestone: Research Team (Example 2) and full Support Bot (Example 3) work. Multiple agents coordinate through channels and shared memory.*

**Phase 4 — Reliability & Robustness** (goal: agents survive real-world failures)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 15 | **LLM Gateway** — centralized call management, throttling, transparent retry, provider abstraction | 3 | Reliable LLM calls at scale |
| 16 | **Checkpoint & Resume** — COW snapshots at instruction boundaries, `dagent resume`, checkpoint-on-unavailability | 7, 14, 15 | Crash recovery, long-running agents |
| 17 | **Security v1** — tool allow/deny lists in `dagent.toml`, file/shell/HTTP restrictions | 4 | Safe deployment |

*Milestone: A multi-hour agent run survives API outages and process restarts. Operators can constrain what tools agents access.*

**Phase 5 — Studio v1 & Agent Designer** (goal: domain experts can create and run agents visually)

This phase is the first **user-facing milestone**. Phases 1-4 build the runtime; Phase 5 puts it in the hands of domain experts. The Agent Designer compensates for missing manual editing features -- domain experts create agents through conversation, not by hand-editing `.dg` files.

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 18 | **Studio v1** — FastAPI backend + React frontend; read-only agent graph visualization, prompt inspector, trace viewer, run mode with live state updates | 10 | Visual debugging and agent observation |
| 19 | **Agent Designer v1** — Conversational agent creation within Studio; requirements elicitation, state machine proposal (rendered on graph), record generation, prompt crafting; itself a dagent running on the runtime | Phase 3, 18 | Domain experts can create agents without writing code |

*Milestone: A domain expert opens Studio, describes a support bot in natural language, the Agent Designer generates a working `.dg` file with records and state machine, and the domain expert runs it and observes execution visually. This is the first complete workflow from idea to running agent.*

**Phase 6 — Testing** (goal: agents are testable)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 20 | **Testing Framework** — `test`/`eval` keywords, mock system (prompts, channels, memory), `capture_prompt`, assertions, `dagent test` CLI | Phases 1-3 | Confidence in agent correctness |
| 21 | **Agent Designer: Test Generation** — Designer generates Level 1 and Level 2 tests alongside agent code; Studio Testing Panel integration | 19, 20 | Domain experts get tests for free |

*Milestone: All three test levels work. CI can gate merges on agent test suites. Agent Designer produces tested agents.*

**Phase 7 — Knowledge & Learning** (goal: agents improve over time)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 22 | **Knowledge Base** — LanceDB integration, 3 initial scopes (run, agent, user), `kb.store_*`/`kb.search_*`, `dagent kb` CLI, incremental re-indexing | Phase 1, 14 | Semantic retrieval |
| 23 | **Reflection System** — post-run trace analysis, prompt suggestions (user-approved), graph suggestions (user-approved), auto context enrichment | 10, 14, 22 | Continuous improvement |
| 24 | **KB Extended Scopes** — `prompt` and `prompt_run` scopes | 9, 22 | Ephemeral indexing, per-prompt knowledge |

*Milestone: An agent run's failures feed back into improved prompts. Research agents index and semantically search large documents.*

**Phase 8 — Studio Maturity** (goal: full IDE for power users)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 25 | **Studio v2** — code editor (CodeMirror), syntax highlighting, inline parse errors, live run mode, `.dg` file editing | 18 | Manual editing for power users |
| 26 | **Studio v3** — visual state machine editor (React Flow), bidirectional graph-text sync, checkpoint controls, record editor | 25 | Full visual IDE |
| 27 | **Agent Designer v2** — Modify existing agents conversationally; diff view for proposed changes; integration with Reflection System suggestions | 19, 23, 26 | Iterative agent evolution |

*Milestone: Full browser-based IDE for building, running, and debugging agents. Power users can edit visually or in code; domain experts continue using the Agent Designer.*

**Phase 9 — Advanced Security** (goal: untrusted code execution)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 28 | **MicroVM Isolation** — Firecracker/Docker isolation for `@python def` | 4, 17 | Untrusted code execution |

*Milestone: High-risk Python code runs in isolated sandboxes with configurable network and filesystem access.*

Resolved questions (addressed in this document):
- ~~Unified agent model~~: Explored through DSL examples (state machines + defs + interrupts)
- ~~Agent definition syntax~~: Defined through five examples
- ~~Prompt embedding syntax~~: `prompt:` / `instructions:` / `output:` with named `prompt_context`
- ~~Memory/learning model~~: Three-layer system (operational memory, knowledge base, reflection)
- ~~Python interop~~: `@python def` decorator
- ~~Schema syntax~~: `record` with inline/standalone `enum` and semantic comments
- ~~Debugging/observability~~: Dagent Studio (browser IDE) + testing framework + CLI runner
- ~~Prompt context lifecycle~~: History is compaction target; current turn interpolated data is never compacted; prompt_context persists across states but is ephemeral (not stored in memory)
- ~~Record imports~~: Always explicit. Same-file records are auto-available; cross-file records require `import`
- ~~Static vs. runtime typing~~: Parse-time checks for structural errors (imports, signatures, record definitions); runtime checks for dynamic values (LLM outputs, memory loads, channel receives). Python type annotations optional
- ~~Agent termination model~~: Natural completion, interrupt-driven, cascade shutdown (lifecycle channel), timeout, and graceful shutdown on unhandled exceptions with full trace capture
- ~~Reflection LLM cost~~: Model is per-prompt with a project-wide default; no runtime cost budgets; all costs (including reflection) tracked in traces with per-prompt breakdowns
- ~~Studio technology stack~~: FastAPI backend + TypeScript/React frontend (React Flow for graph editor, CodeMirror for code editor), bundled with Python package
- ~~Target audience~~: Domain experts, not developers. The DSL is an output format optimized for human comprehension. Coding agents and the Agent Designer generate `.dg` files; domain experts read, review, and debug
- ~~`@python def` role~~: A trust and comprehension boundary, not a leaky abstraction. Domain experts see typed signatures; Python implementation is quarantined from control flow
- ~~Agent Designer concept~~: AI-powered dagent built into Studio that helps domain experts create agents conversationally; itself a multi-agent dagent that dogfoods the framework
- ~~Studio phasing~~: Studio v1 with Agent Designer moves to Phase 5 (first user-facing milestone), not Phase 7. Agent Designer compensates for missing manual editing in early Studio versions
- ~~Memory API syntax~~: Access-path style (`memory.store_run.key = value` / `memory.load_run.key`). Function-call style rejected for readability
- ~~Interpreter architecture~~: Compile `.dg` to Dagent IR (intermediate representation), then execute IR in runtime. No tree-walking
- ~~Concurrency model~~: asyncio event loop. Instruction boundaries are `await` points where checkpoints can be taken before yielding
- ~~Dagent value model~~: 1:1 mapping to Python types (records → dataclasses, enums → Python enums, lists → lists). No marshaling needed for `@python def`
- ~~Channel semantics~~: Buffered (configurable, default 16), FIFO, backpressure on full buffer (sender suspends), closeable (send-to-closed is error, receive drains then sentinel)
- ~~`match` pattern semantics~~: Positional matching like Python structural pattern matching. Use guards for containment checks
- ~~Concurrent writes to `shared=memory`~~: Transaction model. A `transaction` block covers read-compute-write; no channel ops or state transitions inside. One transaction per store at a time. Bare store/load is an implicit single-instruction transaction
- ~~DSL expression capabilities~~: Arithmetic, variables, dictionaries, lists, record manipulation, f-strings, comparisons/logic. Complex logic belongs in `@python def`
- ~~Polling / time / external events~~: `wait(duration)` is a built-in. `schedule(interval, channel)` and external event listeners (e.g., Slack) are implemented as plugins registered in `dagent.toml`
- ~~Compiler & IR design~~: IR is a graph of Python class instances mirroring DSL syntax exactly, connected by indexes. References resolved, validated, no optimizations. Every node carries source location backlinks. Runtime executes over the graph with execution pointers and context
- ~~Python interop mechanics~~: `@python def` extracted as source, `exec`'d into a scoped module namespace at runtime. Also supports `@python:` import blocks for importing existing Python functions directly. 1:1 value mapping means no marshaling
- ~~Reflection relevance evaluation~~: Vector similarity for candidate selection, lightweight LLM scoring for top-K. Staleness via TTL + usage counters. Detailed algorithm deferred to Phase 7 feature design
- ~~Error message strategy~~: Three categories with source locations from IR backlinks: compile errors (Rust/Elm-quality with suggestions), runtime type errors (expected vs actual with field-level detail), channel/concurrency errors (deadlock detection with agent-channel trace)
- ~~Trace format schema~~: JSON Lines event log. Core event types: state_transition, prompt_request/response, channel_emit/receive, memory_write/read, agent_spawn/complete, checkpoint, error. Every event carries timestamp, agent ID, parent span ID, and source location (file:line:column)
- ~~Determinism vs. reflection tension~~: Determinism applies to control flow (states, transitions, branches). Reflection applies to prompt content. Auto context enrichment is opt-in (`context_injection = false` by default) so users consciously trade reproducibility for learning
- ~~Knowledge Base scope count~~: Reduced to 3 initial scopes (run, agent, user). `prompt_run` and `prompt` scopes deferred to Phase 7 (KB Extended Scopes)
- ~~DSL versioning~~: Version pinning in `pyproject.toml` is the compatibility mechanism. Breaking changes bump the minor version. Formal migration strategy is premature at this stage
- ~~Agent Designer: new vs. modify workflow~~: The `.dg` file is the source of truth (not session history). Designer writes files at checkpoint moments (run trigger, save, auto-save delay). Works on files from any source
- ~~Agent Designer: DSL grammar as context~~: Core DSL syntax in the prompt directly; extended constructs in KB-indexed reference. Exact partitioning requires experimentation
- ~~Agent Designer: `@python def` generation~~: Generates complete inline `@python def` blocks for small functions and `@python:` import blocks for existing libraries. No signature-only mode
- ~~Agent Designer: CLI access~~: Available via `dagent design` CLI as well as Studio. CLI-first development approach: get Designer running as CLI conversation first, then integrate into Studio
- ~~Agent Designer: validation loop~~: Invokes the compiler after generating `.dg` code. Iterates on parse errors automatically. Process isolation (separate process, RPC) ensures Designer bugs don't crash Studio

