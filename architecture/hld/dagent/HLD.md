# Dagent High-Level Design

## Glossary

| Term | Definition |
|------|-----------|
| Dagent | A framework/language for making AI agent behavior more deterministic by separating control flow from LLM reasoning |
| Control Flow | The deterministic parts of agent execution: branching, looping, sequencing, error handling -- expressed in Dagent's language rather than in natural language prompts |
| LLM Call | A point in a Dagent program where the large language model is invoked for planning, generative output, or analysis of unstructured data |
| Agent Run | A single end-to-end execution of a Dagent program, from initial input to final output |
| Dagent DSL | The domain-specific language with `.dg` file extension that users write to define agent programs |
| Compiler + Runtime | The Python-based system that produces and executes Dagent IR. Two input paths: (1) `.dg` files parsed into IR node trees, (2) direct Python instantiation of IR node classes. The runtime executes IR regardless of how it was produced |
| Dagent IR | The intermediate representation — a graph of Python class instances (IR nodes) that mirrors the DSL syntax exactly. Every construct (agent, state, record, prompt block, transition, expression) is an IR node class. IR can be produced by the `.dg` parser or by direct Python instantiation. The runtime executes over this graph. Every node carries source location backlinks for error reporting and tracing. IR nodes validate their structure at construction time |

Additional terms are introduced in the sections where they are first used.

## Context

### Objective

Dagent is a framework/language that makes AI agent behavior more deterministic by expressing control flow, orchestration, and inter-agent communication in a deterministic programming language, while reserving LLM calls for tasks where they have maximum impact: creating plans, generating answers, and analyzing schema-less data.

### Background

Current approaches to building AI agents suffer from several fundamental problems:

1. **Inefficient plans, not loops**: Modern reasoning models rarely get stuck in infinite loops, but they produce grossly inefficient plans -- bumbling through straightforward tasks that a deterministic program could execute directly. The LLM is asked to "figure out" control flow that is already known to the developer.

2. **High cognitive load of traditional code**: Writing agents in general-purpose programming languages (Python, TypeScript) is heavy-handed. The resulting code is difficult to review and maintain because the agent logic is buried under boilerplate, framework abstractions, and glue code.

3. **Debugging is opaque**: It is hard to see what an agent is doing during execution. Current tools provide poor visibility into agent decision-making, making it difficult to diagnose why an agent chose a particular path or where it went wrong.

4. **Fragile coordination beyond map-reduce**: Simple parallel patterns (fan-out/fan-in, map-reduce) work reasonably well, but any coordination pattern more complex than that -- pipelines with conditional branching, consensus, negotiation, iterative refinement -- is extremely difficult to write and execute reliably.

5. **No memory model for learning**: There is no established model for agents to learn from past runs. When an agent run fails or deviates from its plan, that experience is lost.

6. **LLM tool-use competence is narrow**: Commercial agents like Codex and Claude Code perform well because the LLM behind them has been trained extensively on their specific built-in tools. When the same LLMs are given unfamiliar tools (e.g., MCP actions), performance degrades noticeably — the model stumbles more, produces invalid tool calls, and needs more attempts to accomplish simple tasks. This means that for a given set of domain-specific tools, either the LLM needs fine-tuning on those tools, or the agent framework needs to reduce the LLM's exposure to tool-use decisions. Dagent takes the latter approach: deterministic control flow handles orchestration and tool execution, so the LLM is only asked to produce structured data (plans, analysis, generation) — tasks where general-purpose LLMs already excel. This mitigates the tool-use competence gap without requiring model fine-tuning, though fine-tuning remains an option for further improvement.

Writing control flow in plain text or markdown is inherently ambiguous. Agents need structured coordination patterns and schema-based communication. Dagent addresses this by giving developers a purpose-built language where deterministic logic is expressed deterministically, and LLM reasoning is invoked only where it genuinely adds value.

### Target Audience & Positioning

**Primary motivation**: Dagent exists because the author needs more deterministic and reliable agents to scale agentic workloads. Current agent frameworks produce inefficient plans for tasks where the control flow is already known to the developer. The LLM is asked to "figure out" orchestration that could be expressed directly in code — wasting tokens, latency, and reliability.

**Why a DSL**: Writing agent orchestration in general-purpose languages (Python, TypeScript) is high-cognitive-load. The resulting code buries agent logic under boilerplate, framework abstractions, and glue code. A purpose-built language makes control flow, state machines, and inter-agent communication explicit and inspectable. This is a bet that the language and tooling cost pays for itself in agent reliability and debuggability.

**Target audience**: Developers building agent workflows who want deterministic control flow and explicit state machines instead of model-driven orchestration. Other users finding value in Dagent would be a genuine benefit but is not a requirement — the project is justified by the author's own needs.

**Determinism is the core value proposition.** When a model-driven agent does something unexpected, there's nothing to read — the LLM just decided. In Dagent, the control flow is explicit and inspectable: which state was the agent in, what did the prompt return, which branch did it take?

**`@python def` is a trust and comprehension boundary.** Users see typed function signatures as opaque actions with clear inputs and outputs. Standard library calls (like `dtools.file_read`, `dtools.web_search`) read like plain-English operations.

**The Agent Designer** (Phase 5+) is a north-star aspiration — a conversational tool that generates `.dg` files for domain experts. It is not a guaranteed deliverable. The DSL must be valuable on its own as a developer tool, without the Designer.

**Dagent is not a workflow platform.** Because Studio presents agent programs as visual graphs, it is easy to mistake Dagent for a workflow automation platform like n8n, Make, or Zapier. The resemblance is superficial. Workflow platforms are DAG engines: the user wires together nodes and the platform executes them in order. Dagent inverts this: the agent is the organizing principle. Each agent is a state machine with typed channels, pattern-matched transitions, scoped memory, and dynamic sub-agent spawning.

The practical consequences of this distinction:

- **Concurrency model**: Workflow platforms run parallel branches within a fixed DAG. Dagent agents spawn sub-agents dynamically, communicate through typed channels, and coordinate via pattern-matched transitions.
- **Inter-agent communication**: In a workflow platform, nodes pass data along edges. In Dagent, agents bind to named channels with explicit directionality and exchange typed records.
- **Memory and learning**: Workflow platforms have limited per-execution state. Dagent has volatile `store.run.*`, persistent `store.agent.*`, plus named KB stores passed as explicit parameters.
- **Dynamic behavior**: A workflow DAG is fixed at design time. A Dagent program can spawn agents at runtime, pass `AgentSpec` values through channels, and adapt its coordination topology on the fly.

Where workflow platforms excel is connecting to hundreds of integrations with minimal code. Dagent is for agent programs where the complexity is in the agent coordination itself — multi-step reasoning, multi-agent collaboration, adaptive planning — and where deterministic, inspectable control flow is more important than breadth of pre-built connectors.

## Design

### Overview

Dagent is a domain-specific language (DSL) with a dedicated file format (`.dg` files) and a Python-based runtime. Users write agent programs in the Dagent DSL, which provides deterministic control flow constructs alongside elegant prompt embedding for LLM calls. The runtime executes Dagent IR (intermediate representation) — a graph of Python class instances that can be produced by either the `.dg` parser or by direct Python instantiation of IR node classes (see ADR-002). The `.dg` DSL is the primary authoring interface from Phase 1 onward — the grammar is defined in Phase 0, and the parser ships alongside the runtime in Phase 1 so developers experience the DSL ergonomics from day one. Python IR instantiation remains available for programmatic agent generation and testing.

**Distribution model**: The interpreter is packaged as a standard Python project with `pyproject.toml`, installable as a CLI tool via `uv tool install dagent`. This exposes a `dagent` command that bootstraps the correct dagent version for the project.

**Agent project structure**: Each dagent project has its own `pyproject.toml` that declares both the dagent runtime version and Python dependencies used by `@python def` blocks. The system-installed `dagent` CLI reads the project's `pyproject.toml`, resolves the pinned dagent version and all dependencies via `uv`, and runs the agent in that environment.

```
my_agent_project/
  pyproject.toml          # Dagent version, Python dependencies, and runtime configuration
  research_team.dg        # Top-level agent
  agents/
    researcher.dg
    debater.dg
    synthesizer.dg
  shared/
    types.dg              # Shared records and enums
    user_store.dg          # User-scoped memory schema (shared across all agents)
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

[tool.dagent]
# Runtime configuration lives here (see Configuration section for full reference)
default_model = "default"
```

This keeps agent projects self-contained and reproducible — the dagent version, Python dependencies, and runtime configuration are all versioned together in a single `pyproject.toml`.

**DSL versioning**: The dagent version pin in `pyproject.toml` is the backward compatibility mechanism. Each agent project locks to a dagent version range. Breaking language changes bump the minor version.

**Key architectural layers**:
1. **Dagent DSL** -- the language users write (`.dg` files)
2. **Dagent IR** -- the intermediate representation: a graph of Python class instances (IR nodes) that mirror the DSL syntax exactly. Every IR node carries a backlink to its source location and validates its structure at construction time. IR can be produced by two paths: (a) the `.dg` parser (primary, from Phase 1), or (b) direct Python instantiation (for programmatic generation and testing). See ADR-002
3. **Parser** (Phase 1) -- reads `.dg` source, performs parse-time checks, resolves references, and produces Dagent IR
4. **Runtime** -- executes over the IR graph using execution pointers and a context. Prompts are invoked as inline prompt blocks within states, using `route` blocks (non-blocking, multi-channel) or terminal `transition` blocks (blocking, single-source). Both are desugared by the compiler into channel operations (see ADR-003)
5. **LLM Gateway** -- a channel-based service for centralized LLM call management. Receives `PromptRequest` records asynchronously, queues them in a per-provider FIFO with configurable concurrency, optional priority lanes, and delivers `PromptResult` records back to agents' reply channels. Ships with an Anthropic provider; additional providers can be added behind the same interface
6. **Python Interop Layer** -- allows Dagent programs to call into Python functions and libraries
7. **Channel System** -- the foundational concurrency primitive; typed conduits for all inter-agent event communication
8. **Standard Library Orchestration Agents** -- reusable agents (`map_reduce`, `pipeline`, `fan_out`) that receive `AgentSpec` and `fn` values as parameters
9. **Studio** (aspirational) -- browser-based development environment and debugger. See `Studio-HLD.md` for the north-star design
10. **Agent Designer** (aspirational) -- AI-powered conversational agent design system. See `Studio-HLD.md` for the north-star design

### Functional Requirements

#### Intra-Agent Control Flow

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| State Machine | An intra-agent control flow construct where an agent transitions between named states. Each state has a signature, a body, and ends with a `transition{}` block, `return`, or immediate transition (`->`). Two built-in semantic states: `start` (initial, receives input via stdin) and `stop` (terminal). `return value` sends the value to the bound result channel and `AgentComplete` on stdout, then transitions to `stop` |
| Transition Block | The construct that ends every non-terminal state. A multi-channel select with pattern matching: the agent blocks until a message on any listed channel matches a pattern, then transitions to the target state with data extracted from the message. Supports an optional `timeout(seconds)` clause |
| timeout clause | An optional clause in a `transition{}` block that fires when no channel message matches within the specified duration. At most one per `transition{}` block |
| Store Block | The `store:` block at the top of an agent definition declares typed fields with initial values under `run:` (volatile, per-instance) and `agent:` (persistent, cross-run) sub-scopes. Types are checked at parse-time; assignments validated at runtime. On agent crash, the `store.run` state is captured in the `ChildError` snapshot and trace |
| ref | An agent reference — a value returned by `spawn` that uniquely identifies a running agent. Composed of the agent's **label** (provided at spawn or auto-generated as a UUID) scoped to its parent. Refs are opaque values in the DSL — agents use them with `wrap_up()` and for matching on `children` |
| Sub-Agent | An agent dynamically spawned by another agent at runtime. Sub-agents may be run-to-completion (returning a result via a bound result channel) or long-lived (running indefinitely, communicating through explicitly bound channels) |
| MainAgent | The designated entry point agent in a `.dg` file, named `main`. When a `.dg` file is executed or imported, the MainAgent is the agent that gets instantiated. Other agents defined in the file are internal/private |
| AgentSpec | An opaque value representing a deferred agent instantiation. Produced by calling an agent's name with arguments without `spawn`. Captures the agent type and bound arguments but does not start execution. Only `spawn` activates an `AgentSpec`. Specs support partial application. `AgentSpec` values are first-class — they can be passed as agent arguments, sent through channels, stored in context, and returned from prompts |
| def | Keyword for defining a reusable block of deterministic logic. Defined at the file level (outside agent definitions). A `def` cannot access channels, KB stores, `prompt`, `spawn`, or agent context — it is purely a data transformation. `@python def` has two invocation modes: **Mode A (default, synchronous)** — blocks and returns inline; **Mode B (background, opt-in)** — runs asynchronously and reports via a `route` block |
| fn | The type of callable values — both named `def` references and anonymous lambdas. Parameterized by signature: `fn(ArgType1, ArgType2) -> ReturnType`. `fn` values are pure deterministic functions — no `prompt`, `spawn`, channel sends, or agent context access |
| lambda | An anonymous `def` — syntactically `lambda args: expr`. Returns a value of type `fn(...)`. Lambdas and named `def` references are interchangeable at the type level |

An agent needs to express three kinds of behavior, unified into a coherent model:

- **Stateful progression**: Moving through named states with a typed context, so multi-step behaviors are explicit and inspectable.
- **Deterministic logic via defs**: Reusable function blocks (defined with `def`, mirroring Python) with branching (if/else, match/case), iteration (for/while), and sub-calls. Defs are defined at the file level, outside agent definitions, and cannot access channels, KB stores, prompts, spawn, or agent context — they are purely data transformations. `match/case` uses positional pattern matching (like Python's structural pattern matching) -- `case [_, x, _]` matches a 3-element list with `x` at position 1, not "contains `x` anywhere". Use guards for containment checks.
- **Message-driven transitions**: Each state ends with a `transition{}` block that pattern-matches across multiple channels, or a `return`. The agent blocks until a message arrives on a bound channel and matches a pattern, then transitions to the target state with extracted data.

Note: "Agent" in Dagent refers to a top-level agent that is triggered externally and can spawn many sub-agents internally.

#### Inter-Agent Orchestration Patterns

Dagent supports orchestration patterns beyond simple map-reduce. These are expressed as standard library agents (not language constructs), composed from `spawn`, channels, and `transition{}` blocks:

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
- **Lists**: Literal syntax (`[a, b, c]`), indexing (`list[0]`), `len()`, `append()`, iteration via `for`, list comprehensions (`[x for x in items if x.score > 0.5]`)
- **Record manipulation**: Field access (`record.field`), construction (`MyRecord(field: value)`), spread/copy with overrides
- **String formatting**: f-string syntax (`f"Hello {name}, you have {count} items"`) for general string building; `{}` interpolation within prompt blocks
- **Comparisons and logic**: `==`, `!=`, `<`, `>`, `<=`, `>=`, `and`, `or`, `not`, `in`
- **Lambdas**: `lambda args: expr` — anonymous functions that return a value of type `fn(...)`. Lambdas are pure deterministic functions. Used to inject domain logic into generic agents: `spawn map_reduce(items, mapper=lambda x: transform(x), reducer=lambda rs: merge(rs))`
- **Agent specs**: `agent_name(args)` — calling an agent's name with arguments produces an `AgentSpec` value without starting execution. Only `spawn` activates an `AgentSpec`. Specs support partial application and are first-class values

List comprehensions with optional `if` filters are included because filtering and transforming lists is fundamental to agent logic. Beyond this, complex logic belongs in a `@python def`.

#### Record / Type System

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| Record | A data structure definition with fields and inline enum definitions. Records are mutable within a single state's execution. At state boundaries (transitions, channel sends, spawn parameters), records are deep-copied — the receiving side gets a logically independent instance. For mutable state across states within an agent, use `store.run.*` |
| DefError | Built-in record delivered on a reply channel when a background `@python def` (Mode B) raises an exception. Contains: `function` (qualified name), `error` (error message), `traceback` (Python traceback string). Unhandled `DefError` propagates via the normal error system |
| dtools | The standard tool library of `@python tool` definitions that ship with the Dagent runtime. Provides common operations as procedures callable from any state or def. Configured and scoped via `[tool.dagent]` in `pyproject.toml`. Follows the same Mode A/Mode B distinction as `@python def`: by default (Mode A), dtools are synchronous. Mode B (background, with `route` block) is available but not the default. dtools are implemented incrementally as example agents require them |

- Data structures defined with the `record` keyword, inspired by JSON Schema but easier to read and write
- Records support inline enum definitions for constrained fields

**Mutability model**:

- **Records are mutable within a single state's execution.** Fields can be reassigned, list fields can be appended to, etc. — but only during the state that owns the record.
- **Records are copied at state boundaries.** When a state transitions (via `->`, `return`, or `transition{}`), records passed as state parameters are copied. The receiving state gets a fresh mutable instance.
- **For mutable state across states, use `store.run.*`.** The store is the mechanism for carrying mutable data across state boundaries within an agent.
- **Deep copy for channel sends.** When a record is sent to a channel (`value -> channel`), the runtime deep-copies the record. The sent record is logically independent — mutations by either side do not affect the other.
- **Same for spawn parameters.** Records passed to `spawn` are deep-copied. The child gets a logically independent instance.
- **Copy metrics.** The runtime tracks deep copy costs (count, size, duration) as `record_copy` trace events, enabling developers to identify hot paths where copy overhead is significant and optimize data structures accordingly.
- **`store.run.*` and `store.agent.*` fields are mutable.** Store fields hold mutable values — records, lists, dicts, and scalars. Records in stores behave the same as records in state locals: mutable within the current state.

- Record validation enforced by the runtime
- **Record comments are LLM output instructions**. When a prompt uses `output: SomeRecord`, the interpreter includes the record's comments in the LLM request. Comments should be written for the LLM audience — clear, explicit, and unambiguous
- Enums can be defined **inline** within a record field or **standalone** when shared across multiple records

**Import rules**: Records defined in the same `.dg` file are automatically available. Records from other files require explicit import:

```dagent
import researcher, Finding, Claim from ./agents/researcher.dg
import Ticket, Priority from ./shared/types.dg
import Priority from ./shared/types.dg
```

**Type checking: parse-time where possible, runtime everywhere else**:

- **Parse-time**: Import resolution, record/enum definitions, agent/def signatures, arity of calls.
- **Runtime**: All value-level type checking. LLM output records validated when delivered. `@python def` return values validated against declared return type (if provided).

**Value model**: Dagent values map 1:1 to Python types at runtime. Records are Python dataclasses, enums are Python enums, lists are Python lists. This makes `@python def` marshaling trivial.

**Built-in record for `@python def` errors**:

```dagent
record DefError:
  function: str     # qualified function name
  error: str        # error message
  traceback: str    # Python traceback
```

`DefError` is delivered on a reply channel when a background `@python def` (Mode B) raises an exception.

**Serializable boundary**: All values passed to and returned from `@python def` must be serializable -- records, primitives, lists, and dicts. Channel objects, agent refs, `PromptContext` values, and `AgentSpec` values cannot cross the `@python def` boundary. This constraint serves two purposes: (1) clean separation and (2) future-proofing for process isolation.

**Python interop** has two forms:

```dagent
# Form 1: Synchronous Python function (auto-wrapped in asyncio.to_thread)
@python def parse_document(raw: str) -> Document:
  import json
  return json.loads(raw)

# Form 2: Async Python function (runs directly on the event loop)
@python async def fetch_page(url: str) -> str:
  import httpx
  async with httpx.AsyncClient() as client:
    resp = await client.get(url)
    return resp.text

# Form 3: Import existing Python functions directly
@python:
  from datetime import datetime
  from mylib.utils import parse_document
```

`@python def` blocks are compiled via Python's `ast` module with source location tracing back to the original `.dg` file. Python's native error reporting (tracebacks, debuggers) references the `.dg` file directly -- no source map indirection needed.

**`@python def` and the event loop**: The Dagent runtime is asyncio-based. `@python async def` runs directly on the event loop. Plain `@python def` is automatically wrapped in `asyncio.to_thread()`. Both return awaitables — `await` to read the value, or let the runtime `asyncio.gather()` all outstanding awaitables at state end.

**`@python def` invocation modes**:

**Mode A — Synchronous (default)**:
The function blocks until completion. The return value is available immediately.

```dagent
@python def get_time() -> str:
  from datetime import datetime
  return datetime.now().isoformat()

now = get_time()
```

**Mode B — Background (opt-in)**:
For long-running functions declared with `@python def(background)`. Uses a `route` block for channel routing, or a `transition` block when the def is the last async operation in the state (see **Terminal `transition` on inline prompts and background defs**):

```dagent
@python def(background) fetch_page(url: str) -> str:
  import httpx
  return httpx.get(url).text

# Terminal transition — the def result directly drives the state transition
state fetching(url: str):
  fetch_page(url):
  transition {
    str as content -> processing(content),
    DefError as e -> failed(e)
  }

# Route form — needed when the transition also listens on other channels
state fetching_with_cancel(url: str):
  fetch_page(url):
  route {
    str as content -> fetch_results,
    DefError as e -> fetch_results
  }

  transition {
    fetch_results {
      str as content -> processing(content),
      DefError as e -> failed(e)
    },
    user_in {
      Cancel -> cancelled
    }
  }
```

**Boundary with `dtools.*`**: Common operations (file I/O, search, web, git) are available as `dtools.*` procedures. `@python def` is for domain-specific operations. There is no shell/bash tool — agents that need to run external commands provide specific `@python def` tools for each operation.

#### `await` Keyword

`await` suspends a state's execution until an asynchronous operation completes, then resumes at the point after the `await` expression. It can be used anywhere in a state body.

**Works with**: inline prompts, background `@python def`, `dtools` calls, and `prompt_context_compact`.

**Desugars to**: The compiler creates an ephemeral channel, routes the async result to it, and suspends the state until a message arrives.

```dagent
state analyzing(data: Data):
  y = compute(data)
  result = await prompt(name="analyze"):
    system: You are an analyst.
    user: Analyze {data.content}
    output: Analysis

  # execution resumes here after prompt returns
  if result.confidence > 0.8:
    -> done(result, y)
  else:
    -> retry(data)
```

**`await` with `try/recover`** — unifies sync and async error handling:

```dagent
state fetching(url: str):
  try:
    content = await fetch_page(url)
    -> processing(content)
  recover:
    -> failed("fetch failed")
```

`try/recover` works identically for synchronous expressions and `await` expressions. This eliminates the need for separate error handling patterns for sync vs. async operations.

**When to use `await` vs. `route`/`transition`**:

| Situation | Use |
|---|---|
| Single async operation, wait for result | `await` |
| Single async operation with error handling | `try/recover` + `await` |
| Multiple concurrent async operations | `route` on each, state-level `transition` |
| Async result plus other channel sources (children, user_in, etc.) | `route` + `transition` |
| Streaming with `stream_parser` | `route` |

`await` is the simple path for the common case. `route`/`transition` is the powerful path when you need multi-channel select.

#### State Body Control Flow

State bodies support three early-exit mechanisms:

- **`return value`** — terminates the agent entirely. Sends the value to the bound result channel and `AgentComplete` on stdout, then transitions to `stop`.
- **`-> state(args)`** — immediate transition to another state. Skips the rest of the state body. Execution of the current state stops immediately.
- **`yield_to_transition`** — jumps from the middle of a state's instruction execution directly to the state's `transition{}` block, skipping remaining instructions. Does not exit the agent or transition to another state — it hands control to the transition block to wait for messages.

```dagent
state processing(data: Data):
  if not data.valid:
    -> error_state("invalid data")     # early exit: immediate transition

  result = transform(data)
  if result.needs_review:
    yield_to_transition                  # skip to transition{} block

  # more processing that is skipped if yield_to_transition was hit
  store.run.processed += 1

  transition {
    reviews {
      ReviewResult as r -> reviewed(r)
    }
  }
```

#### Concurrency Model

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| Channel | The fundamental concurrency primitive in Dagent -- a named, typed, point-to-point, opaque conduit through which agents send and receive messages. Each channel has exactly one sender and one receiver binding. Channels are opaque: agents cannot inspect buffer contents or depth; the only observable is backpressure. A channel that loses one endpoint (agent death) is permanently closed — no rebinding |
| stdin | Built-in channel every agent has. Carries the agent's input message. The `start` state signature defines the expected type |
| stdout | Built-in channel every agent has. A one-way channel from the agent to its parent carrying lifecycle signals only: `AgentComplete(ref)` (terminal), `AgentEmit(ref, value)` (non-terminal), and `ChildError` (terminal). Result values are sent to the result channel bound at spawn time. All stdout messages flow to the parent's `children` channel, tagged with the child's ref |
| children | Built-in runtime-managed multiplexer. Aggregates stdout channels of all direct child agents into a single receive-side stream, tagged with child's ref. Carries only lifecycle signals — no result values. The only fan-in mechanism in Dagent |
| Bind | The explicit act of registering an agent's relationship to a channel with directionality and allowed record types: `bind send`, `bind receive`, or `bind send_receive`. Runtime validates message types at send time |
| EOC | End Of Channel — built-in record delivered on a channel after it is closed and its buffer is drained. Matchable in `transition{}` blocks |
| ChildError | Built-in record delivered on an agent's stdout when it errors. Contains: `agent_id` (ref), `agent_type` (type), `spawn_params`, `state`, `state_params`, `error`, `store` (read-only snapshot at time of death) |
| on_child_error | Agent-level default error policy for unhandled `ChildError` records. Options: `propagate` (default), `defer`, or a state name |
| Prompt Block | A section within a Dagent program for asynchronous LLM invocation. Uses `route` blocks for channel routing (non-blocking, multi-channel) or terminal `transition` blocks when the prompt is the sole async source in the state (blocking, single-source). The `await` keyword provides the simplest path for single-source operations. The compiler manages reply channels in all cases |
| prompt_ref | An opaque handle to an in-flight prompt request. Returned by `prompt(...)` calls. Can be cancelled with `cancel(prompt_ref)`. When using `await prompt(...)`, the prompt_ref is not exposed — use a `route`/`transition` form if cancellation is needed |
| Prompt Context | An opaque value representing accumulated conversation history. Created via `prompt_context_new()`, passed via `prompt(ctx=...)`. The agent manages the lifecycle explicitly |
| PromptChunk | Built-in record for streaming prompts. Contains a partial content fragment and `prompt_id`. Only available via inline prompts with `stream_parser` |
| stream_parser | A pure `fn` value that transforms raw text stream into semantic chunks. Runs in the agent's execution context (not the gateway). Only available on prompt blocks with `route` handlers |
| WrapUp | Built-in record sent on an agent's stdin to request cooperative termination. The agent must handle it in a `transition{}` block. If unhandled after a grace period, the runtime force-terminates (this is a bug) |
| await | Keyword that suspends a state's execution until an asynchronous operation completes, then resumes. Works with inline prompts, background `@python def`, dtools, and `prompt_context_compact`. Desugars to an ephemeral channel + wait |
| yield_to_transition | Keyword that jumps from the middle of a state's instruction execution to the state's `transition{}` block, skipping remaining instructions |
| first | Keyword in `transition{}` patterns that restricts matching to the oldest (head) message in a channel's buffer, preserving FIFO ordering |

**Foundation layer: Channels and Events**

All concurrency in Dagent is built on channels -- named, typed conduits through which agents send and receive messages.

**Channel fundamentals**:

- **Typed, buffered, FIFO**: Each channel carries messages of a specific record type. Buffer size is configurable per channel (default: 16). Sending to a full buffer suspends the sender (backpressure). Channels can be closed — sending to a closed channel is a `ChannelClosed` error; receiving from a closed channel drains the buffer then delivers `EOC`.
- **Deep copy for channel sends**: Records sent through channels are deep-copied. The sent record is logically independent — mutations by either side do not affect the other.
- **Point-to-point**: Each channel has exactly one sender and exactly one receiver. A second binding of the same direction is a runtime error.
- **Name and description**: Every channel is created with a name and a description (used in debugging, Studio visualization, error messages).
- **Lifetime**: A channel is alive as long as any agent holds a reference to it. When all references are released, the channel is garbage collected.

**Channel creation syntax**:

User-declared channels can be created in any state. Channels created in a state are scoped to that state's lifetime (see **Channel creation** under State machine structure). Two forms:

```dagent
# Naked declaration — channel is available by its name
channel(results, "Aggregated results from workers back to orchestrator")

# Variable assignment — for complex topologies (rings, meshes, etc.)
ring = []
for i in range(n):
  ch = channel(f"ring_{i}", f"Link from node {i} to node {(i+1) % n}")
  ring.append(ch)
```

Compiler-managed anonymous channels (for prompt `route` blocks, background `@python def` `route` blocks, and spawn `route` blocks) are created implicitly by the compiler as needed in any state — these do not count as user-declared channels.

**Closing channels**:

An agent with a `write` or `readwrite` binding can close a channel with `close(channel)`. A `read`-only reference cannot close — attempting to do so is a runtime error.

```dagent
close(results)
```

When a channel is closed:
1. The buffer drains in FIFO order
2. After the buffer is empty, `EOC` is delivered to all bound listeners
3. Suspended senders are unblocked with a `ChannelClosed` error
4. Subsequent sends raise `ChannelClosed` immediately

`close` is idempotent. Built-in channels (stdin, stdout, children) cannot be closed explicitly.

**Channel send with overflow (backpressure-aware sending)**:

By default, `value -> channel` suspends indefinitely when the buffer is full. The optional `overflow` parameter specifies a channel for immediate notification:

```dagent
finding -> results, overflow: backpressure_events
```

If the buffer cannot accept the message, the send is cancelled and an `EmitOverflow` record is delivered on the overflow channel:

```dagent
record EmitOverflow:
  channel: str        # Name of the channel the send was targeting
  record: any         # The record that was not delivered
```

**Prompt overflow**: When the gateway queue is full, the same mechanism applies via `PromptOverflow`:

```dagent
record PromptOverflow:
  prompt_name: str    # Name of the prompt that could not be queued
  model: str          # Model alias that was requested
```

**Channel opacity — no buffer inspection**:

Channels are opaque conduits. An agent cannot inspect a channel's buffer contents, depth, or the identity of the agent on the other end. The only observable is backpressure. An agent that needs to reason about in-flight messages tracks them in its own `store`.

**Built-in channels (stdin, stdout, children)**:

| Channel | Direction | Purpose |
|---------|-----------|---------|
| **stdin** | parent -> agent | Carries the agent's input message. The `start` state signature defines the expected type |
| **stdout** | agent -> parent | Lifecycle signals only: `AgentComplete(ref)` (terminal), `AgentEmit(ref, value)` (non-terminal), `ChildError` (terminal). Result values are delivered via the result channel bound at spawn time. All stdout messages flow to parent's `children` channel, tagged with child's ref |
| **children** | direct children -> agent | Runtime-managed multiplexer. Not a regular point-to-point channel. Carries lifecycle signals only — no result values. The only fan-in mechanism in Dagent. Fan-out collection bookkeeping belongs in orchestration agents — not in `children` itself |

Agent signatures desugar to stdin/stdout + result channel:

```dagent
# What you write:
agent researcher() -> ResearchResult:
  state start(topic: str):
    # ...
    return result

# What it means at the channel level:
# - stdin carries a str (the topic)
# - `return result` sends the ResearchResult to the result channel bound at spawn,
#   then sends AgentComplete on stdout, transitions to stop
# - If no result channel is bound, the value is discarded (fire-and-forget)
```

**Spawn with result channel binding**:

```dagent
state researching(query, plan):
  channel(findings, "Research findings")
  bind receive findings: [Finding]

  for sub in plan.subtopics:
    spawn researcher(sub), result -> findings

  transition {
    findings {
      Finding as f -> collecting(f)
    },
    children {
      AgentComplete -> ...,
      ChildError as e -> handle_error(e)
    }
  }
```

`spawn agent_spec, result -> channel` binds the child's result output to the specified channel. The channel must be typed to accept the agent's return type.

**Error propagation via stdout and children**:

When an agent encounters an unhandled error:

1. The agent terminates
2. A `ChildError` record is sent on stdout, arriving on the parent's `children` channel
3. The parent can match `ChildError` in its `transition{}` block
4. If unhandled, the `on_child_error` policy determines behavior

**The `ChildError` record**:

```dagent
record ChildError:
  agent_id: ref            # the direct child's ref
  agent_type: type         # what kind of agent it was
  spawn_params: record     # the original arguments passed to spawn
  state: enum              # which state the agent was in when it errored
  state_params: record     # the message that triggered the failing state
  error: Error             # the error itself
  store: snapshot          # read-only store snapshot at time of death

record AgentComplete:
  ref: ref
  # no value field — result values are sent to the result channel bound at spawn

record AgentEmit:
  ref: ref
  value: any
```

**Built-in records for runtime monitoring**:

```dagent
record RuntimeMetrics:
  state_changes_per_second: float
  agents_waiting: int
  agents_active: int
  channels_at_capacity: int
  prompt_queue_depth: int
  timestamp: str

record StallWarning:
  stalled_agents: list[ref]
  waiting_on: list[str]
  stall_duration: float
```

**`on_child_error` policy**:

| Policy | Behavior |
|--------|----------|
| **`propagate`** (default) | Terminate the agent, deliver `ChildError` on own stdout. Cascades up until handled or root terminates |
| **`defer`** | Keep buffered on `children` in FIFO order. Deferred errors are consumed sequentially — each subsequent state that matches `ChildError` in its `transition{}` block processes the oldest deferred error first. If the agent reaches `stop` with unhandled deferred errors, they propagate via the normal error system |
| **state name** | Transition to the named error-handling state |

Per-state overrides via explicit `ChildError` matching in `transition{}`:

```dagent
  state collecting(r: Result):
    store.run.results.append(r)
    transition {
      results_ch {
        Result as r -> collecting(r)
      },
      children {
        ChildError as e -> recovering(e)
      }
    }
```

**Error recovery model (single machine)**:

Agent failures on a single machine are predominantly deterministic — bugs, unhandled exceptions. The recovery model is **propagation with context enrichment**, not retry:

1. **Expression-level failures** caught by `try/recover` at the call site. With `await`, `try/recover` also handles async operations (prompts, background `@python def`). For multi-channel select patterns, errors are delivered via `route` handlers or `transition` blocks, with unhandled errors propagating via the normal error system.

2. **Agent-level failures** propagate upward via `ChildError`. Each parent can enrich the error with its own context before re-propagating.

**Subgraph recovery — rebuilding, not patching**: When a child dies, its channels are permanently closed. Recovery requires fresh channels and fresh agents. The scope depends on topology — hierarchical topologies need only replace the failed child; peer-to-peer or mesh topologies may require broader rebuilds.

**Binding**:

An agent must explicitly **bind** to a channel before sending or receiving. Binding declares directionality and the set of record types. Compiler-managed reply channels do not require user `bind` declarations.

```dagent
state start(config: Config):
  channel(results, "Worker results")
  bind receive results: [Result, PartialResult]

  for i in range(config.n):
    spawn worker(results)
```

| Bind type | Permits | Error if |
|-----------|---------|----------|
| `bind send channel: [types]` | `value -> channel` | Agent references channel in `transition{}` |
| `bind receive channel: [types]` | Channel in `transition{}` patterns | Agent sends `value -> channel` |
| `bind send_receive channel: [types]` | Both | — |

Binding is per-agent-lifetime. Built-in channels have implicit bindings.

**Channel reference annotations on agent parameters**:

```dagent
agent worker(jobs: read channel, results: write channel):
  state start():
    bind receive jobs: [Task]
    bind send results: [Finding, Error]

agent coordinator(bus: readwrite channel):
  state start():
    bind send_receive bus: [Command, Status]
```

An agent can pass a channel reference to sub-agents with a **narrower** annotation than it received, but never a wider one.

**Transition blocks: message-driven state transitions**:

```dagent
transition {
  channel_a {
    RecordType1{field="value"} -> state_x,
    RecordType1 as t -> state_y(t.msg),
    RecordType2 -> state_z,
  },
  channel_b {
    RecordType3 as entry -> state_w(f"received: {entry}")
  },
  timeout(300) -> state_timeout
}
```

- `return value` sends the result to the bound result channel and `AgentComplete` on stdout, then transitions to `stop`
- `timeout(seconds)` fires when no channel message matches within the duration

**Transition block evaluation algorithm**:

When a state's instructions complete and execution reaches the `transition{}` block, the runtime evaluates as follows:

1. **Scan buffered messages oldest-first across all listed channels.** For each buffered message (in global arrival order), check all patterns in declaration order. First match wins — that message is consumed, the transition fires.
2. **If no buffered message matches any pattern**, the runtime **waits** for new messages. Each new arrival is checked against all patterns immediately.
3. **Only the consumed message is removed.** All other buffered messages on all channels remain untouched.
4. **`default`** fires when no buffered message matches any pattern — whether buffers contain non-matching messages or are empty. `default` is an immediate fallback: "nothing matches right now, don't wait."
5. **Atomicity**: The evaluation is single-threaded (asyncio). No race between checking and consuming — the event loop processes one transition evaluation at a time.

**Head-only matching with `first`**:

By default, the runtime scans the entire buffer for a matching message (any-match mode). When FIFO ordering must be preserved, use the `first` keyword to restrict matching to the oldest message in the channel's buffer:

```dagent
transition {
  tasks {
    first TypeA as a -> handle_a(a),
    first TypeB as b -> handle_b(b),
  }
}
```

- `first TypeA as a` — only matches if the **oldest** message in `tasks` is a `TypeA`. If the head is a `TypeB`, the `TypeA` pattern does NOT match (even if a `TypeA` exists deeper in the buffer).
- This preserves message ordering: if the head message needs a different state to process it, the agent transitions to that state rather than skipping ahead.
- Without `first`, the runtime scans the full buffer — useful when message order doesn't matter (e.g., collecting results from independent workers).
- `first` and non-`first` patterns **cannot be mixed** on the same channel within one `transition{}` block — parse-time error. Either all patterns for a channel are head-only, or all are any-match.

**Immediate transitions (state daisy-chaining)**:

```dagent
  state diagnosing(msg: CustomerMessage):
    if should_escalate(store):
      -> escalating
    else:
      transition {
        customer_input {
          CustomerMessage as msg -> diagnosing(msg)
        }
      }
```

**Default clause in transition blocks**:

```dagent
transition {
  customer_input {
    PriorityUpdate{new_priority=Priority.critical} -> escalating
  },
  default -> waiting
}
```

**Terminal `transition` on inline prompts and background defs**

When the last async operation in a state (inline prompt or background `@python def`) is the sole source for the state's transition, the `route` block can be replaced with a `transition` block directly on the prompt or def. The compiler creates the anonymous reply channel internally. State locals remain accessible in the transition patterns.

```dagent
state analyzing(data: Data):
  y = compute(data)

  prompt(name="analyze"):
    system: You are an analyst.
    user: Analyze {data.content}
    output: Analysis
    transition {
      Analysis as a -> done(a, y),     # y is a state local, still in scope
      PromptError as e -> failed(e)
    }
```

**Rules for terminal `transition` on prompts/defs:**
1. At most one prompt/def per state can use `transition`. All others must use `route`.
2. The prompt/def with `transition` must be the last instruction in the state body — it is terminal.
3. No state-level `transition` block is allowed alongside a prompt/def `transition` — the prompt's `transition` IS the state's terminal block.

**When to use `await` vs. `transition` vs. `route` on a prompt/def:**

| Situation | Use |
|---|---|
| Single async operation, wait for result, continue in same state | `await` (simplest) |
| Single async operation with error handling | `try/recover` + `await` |
| Single prompt/def, result directly drives state transition | `transition` on the prompt/def |
| Multiple concurrent prompts/defs | `route` on each, state-level `transition` |
| Prompt/def result plus other channel sources (children, user_in, etc.) | `route` on prompt/def, state-level `transition` |
| Streaming with `stream_parser` and chunk routing to a progress channel | `route` |

---

**`route` block: prompt and background def channel routing**

When multiple async operations feed into the same `transition` block, or when the transition also listens on other channels, use `route` blocks. The `route` block is the routing specification for inline prompts and background `@python def` (Mode B) calls. Each handler line follows: `Pattern : RecordTemplate{...} -> channel` (or `Pattern -> channel` for direct forwards). The `:` separates the pattern match from the record template; `->` always means "flows to destination".

Note: state locals persist through async boundaries within the same state. When a state reaches its `transition` block, locals computed earlier in the state remain accessible. This means wrapper records are unnecessary in most cases — use `Pattern -> channel` (direct forward) and access state locals directly in the `transition` block.

**`route` on inline prompts:**

```dagent
state analyzing(data: Data):
  y = compute(data)

  prompt(name="analyze"):
    system: You are an analyst.
    user: Analyze {data.content}
    output: Analysis
    route {
      Analysis -> results,
      PromptError -> results
    }

  transition {
    results {
      Analysis as a -> done(a, y),     # y is a state local, still in scope
      PromptError as e -> failed(e)
    },
    user_in {
      Cancel -> cancelled
    }
  }
```

**Multiple concurrent prompts** each have their own `route` block and fire concurrently:

```dagent
state cross_checking(data: Data):
  prompt(name="analysis_a"):
    system: Analyze from perspective A.
    user: {data.content}
    output: AnalysisA
    route {
      AnalysisA as a : ResultA{analysis: a} -> results,
      PromptError as e : AnalysisError{prompt: "a", error: e} -> results
    }

  prompt(name="analysis_b"):
    system: Analyze from perspective B.
    user: {data.content}
    output: AnalysisB
    route {
      AnalysisB as b : ResultB{analysis: b} -> results,
      PromptError as e : AnalysisError{prompt: "b", error: e} -> results
    }

  transition {
    results {
      ResultA as a -> got_a(a),
      ResultB as b -> got_b(b),
      AnalysisError as e -> failed(e)
    }
  }
```

**`route` on `prompt_context_compact`:**

```dagent
state compacting(msg: CustomerMessage):
  prompt_context_compact(store.run.llm_ctx, instructions: "Preserve customer name, issue, error codes."):
  route {
    PromptContext as ctx : CompactDone{ctx: ctx} -> compaction_results,
    PromptError as e : CompactFailed{error: e} -> compaction_results
  }

  transition {
    compaction_results {
      CompactDone as r -> diagnosing(msg, r.ctx),
      CompactFailed -> diagnosing_fallback(msg)
    }
  }
```

**Streaming with `stream_parser`:**

```dagent
state generating(topic: str):
  prompt(name="write_essay"):
    system: You are a writer.
    user: Write about {topic}.
    output: str
    stream_parser: sentence_splitter
    route {
      chunk as c : StatusUpdate{text: c.content} -> progress,
      str as result : EssayDone{text: result} -> results,
      PromptError as e : EssayError{error: e} -> results
    }

  transition {
    results {
      EssayDone as r -> finished(r),
      EssayError as e -> failed(e)
    }
  }
```

**Default error propagation**: If a `route` block omits a `PromptError` or `DefError` handler, the error propagates via the normal error system — the agent terminates and a `ChildError` is sent to the parent. This allows happy-path-only code.

**`route` vs `transition` naming:**

| Context | Block name | Handler syntax | Semantics |
|---|---|---|---|
| Last inline prompt / background def as sole async source | `transition` | `Pattern -> state(args)` | State transition (terminal) |
| Inline prompt / background def with multiple async sources | `route` | `Pattern [: Record{...}] -> channel` | Channel routing |
| Spawn (ephemeral orchestrator) | `route` | `Pattern [: Record{...}] -> channel` | Channel routing |
---

**State machine structure**:

Every agent has a state machine. The first state is always `start`. No state can transition back to `start`.

**Channel creation**: Channels can be created in any state. A channel created in a state is scoped to that state's lifetime — it is available in the creating state and any state reachable from it, but is closed when the agent transitions to a state that is not a descendant of the creating state. A `transition{}` block can only reference channels that are in scope (created in the current state or any ancestor state in the current execution path). This is statically checkable by the compiler.

Channels created in `start` are available for the agent's entire lifetime. Channels created in later states enable dynamic topologies (e.g., creating per-worker channels after analyzing input) without requiring delegation to orchestration agents.

```dagent
agent main() -> FinalResult:
  store:
    run:
      accumulated: list[Result] = []

  state start(input: InputRecord):
    channel(results, "Worker results")
    bind receive results: [Result]

    for i in range(input.num_workers):
      spawn worker(), result -> results

    transition {
      results {
        Result as r -> processing(r)
      }
    }

  state processing(data: Result):
    store.run.accumulated.append(data)
    if len(store.run.accumulated) >= store.run.target:
      return summarize(store.run.accumulated)
    transition {
      results {
        Result as r -> processing(r)
      }
    }
```

**`.dg` file structure and MainAgent**:

```
my_file.dg:
  1. Imports
  2. Type definitions (records, enums)
  3. Python defs
  4. Internal agent definitions
  5. MainAgent (named `main`)
```

**Orchestration primitive: spawn**:

- **Agent instantiation** (`agent_name(args)`): Produces an `AgentSpec` — no agent is started. Specs support partial application and are first-class values.
- **`spawn spec`**: Takes a fully-applied `AgentSpec`, starts the agent, and returns a `ref`. The sub-agent's result is delivered to the parent's `children` channel.

There is no blocking `spawn_and_wait` — all sub-agent results arrive on channels and are handled in `transition{}` blocks. This gives every state a uniform execution model: do deterministic work, send async requests, then `transition{}` or `return`.

All other orchestration patterns (`map_reduce`, `pipeline`, `fan_out`, etc.) are standard library agents composed from `spawn`, channels, and `transition{}`.

**Structural vs. ephemeral orchestrator invocations**:

**Structural orchestrators** are spawned in the `start` state with the parent binding to their channels for the parent's lifetime.

**Ephemeral orchestrators** are spawned in any state with a `route` block routing outputs to parent-owned channels.

```dagent
  state researching(query: ResearchQuery, plan: ResearchPlan):
    spawn map_reduce(items=plan.subtopics, worker=researcher()):
      route {
        list[Finding] as findings -> results_ch,
        ChildError as e : ResearchFailed{error: e} -> results_ch
      }

    transition {
      results_ch {
        list[Finding] as f -> synthesizing(query, f),
        ResearchFailed as e -> failed(e)
      }
    }
```

**`AgentSpec` and partial application**:

```dagent
agent task_router(
  worker: AgentSpec,
  tasks: list[Task]
) -> list[Result]:

  state start(worker: AgentSpec, tasks: list[Task]):
    channel(results, "Collected results from workers")
    bind receive results: [Result]

    for t in tasks:
      spawn worker(task=t), result -> results

    transition {
      results {
        Result as r -> collecting(r)
      },
      children {
        ChildError as e -> handle_error(e)
      }
    }
```

Re-binding already-bound parameters is a runtime error.

**AgentSpec interfaces and generic types**:

Orchestrator agents need two things from an `AgentSpec`:
1. **Return type** — to create correctly typed result channels.
2. **Channel interface** — to know which named channels a sub-agent expects (input channels, output channels) so the orchestrator can wire its internal topology.

`AgentSpec` interfaces declare named channels with their directions and generic types:

```dagent
# Channel names are concrete (part of the interface contract)
# Channel types are generic (parameterized by T, R)
agent map_reduce[T, R](
  items: list[T],
  worker: AgentSpec(tasks: read channel[T], results: write channel[R]),
  reducer: fn(list[R]) -> R
) -> R:
  state start(items, worker, reducer):
    channel(tasks, "Task queue")
    channel(results, "Worker results")
    bind send tasks: [T]
    bind receive results: [R]

    for item in items:
      spawn worker(tasks=tasks, results=results)
      item -> tasks

    # ... collect results, reduce, return
```

Key design points:
- `AgentSpec(tasks: read channel[T], results: write channel[R])` declares the interface: the agent must have a `tasks` input channel and a `results` output channel.
- Channel **names** are concrete (part of the interface contract). Channel **types** are generic (parameterized by `T`, `R`).
- The orchestrator binds the spec's declared channels to its own channels at spawn time.
- This allows orchestrators to wire arbitrary sub-agent topologies without knowing concrete types.

**Note**: Full generic type system and interface design is deferred to a dedicated feature design. The HLD establishes the need, the concepts, and the intended syntax direction.

**Time and external events**:

- **`timeout(seconds)` clause**: Fires when no channel message matches within the duration. Also serves as the "wait" mechanism.
- **`schedule(interval, channel)`**: Sends tick events at regular intervals.
- **External event listeners**: Plugins that bridge external systems into the channel model.

```dagent
channel(ticks, "Hourly schedule ticks")
schedule(3600, ticks)
bind receive ticks: [Tick]

channel(incoming, "Slack messages from #support channel")
listener("slack", channel=incoming, record=SlackMessage)
bind receive incoming: [SlackMessage]
```

**Agent lifecycle**: Agents are dynamically spawnable in two forms:

1. **Run-to-completion agents**: Defined with a return type (`agent foo() -> OutputType`). Execute, produce a result, terminate.
2. **Long-lived agents**: Defined without a return type (`agent foo()`). Run indefinitely, communicating through channels.

**Termination model**:

- **Natural completion**: `return value` sends the value to the bound result channel and `AgentComplete` on stdout, transitions to `stop`.
- **Message-driven termination**: A shutdown message triggers a terminal state.
- **Cooperative wrap-up**: `wrap_up(agent_ref)` sends a `WrapUp` record on the target agent's stdin. The agent must handle `WrapUp` in a `transition{}` block. If the agent does not terminate within the grace period after receiving `WrapUp`, the runtime logs an error (this is a bug in the agent) and force-terminates. There is no `kill()` for agents — hanging agents are bugs to fix, not ignore.
- **Cascade shutdown**: Parent termination sends `WrapUp` to all children. Children handle it or get force-terminated after grace period.
- **Prompt cancellation**: `cancel(prompt_ref)` cancels an in-flight prompt request and delivers `PromptCancelled` on the prompt's reply channel. This is separate from agent lifecycle.
- **Error propagation**: Unhandled exception terminates agent, sends `ChildError` on stdout.
- **Timeout**: Configurable per-agent or globally.

```dagent
record WrapUp:
  reason: str = ""   # optional reason for the wrap-up request
```

```toml
[tool.dagent.runtime]
default_agent_timeout = 300
shutdown_grace_period = 10

[tool.dagent.runtime.monitoring]
enabled = true
metrics_interval = 5
stall_warning_threshold = 30

[tool.dagent.runtime.limits]
max_concurrent_agents = 100
max_channel_buffer_total_mb = 256
max_store_size_mb = 64
max_agent_depth = 10
warn_at_percentage = 80
```

#### User Interaction Model

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| user_in | Built-in channel on the top-level agent. Carries `UserMessage` records from the user (CLI or Studio). Exactly one agent can bind to it at a time |
| UserMessage | Built-in record arriving on `user_in`. Contains: `id` (unique message ID), `content` (user's message text), `surface` ("cli" or "studio"), `timestamp` (ISO 8601) |
| user_print | `dtools.user_print(content: str)` — prints text to the user. Output appears on stderr (CLI) or as a text card (Studio). One-way; no response expected |
| user_prompt | `dtools.user_prompt(question: str)` — asks the user a question. Non-blocking background operation; the user's response is delivered as a `str` via a compiler-managed reply channel, accessible through `route` or terminal `transition` blocks (same pattern as background `@python def`) |

Agents interact with the user via two mechanisms:

**Mechanism 1: User -> Agent (out-of-band messages)**

The user sends a message at any time. The runtime packages it as a `UserMessage` on the `user_in` channel.

```dagent
agent main():
  state start(config: Config):
    bind receive user_in: [UserMessage]

    transition {
      user_in {
        UserMessage as msg -> handling(msg)
      }
    }
```

**Mechanism 2: Agent -> User (output and input)**

```dagent
dtools.user_print("Research phase complete. 12 sources found.")

# User input request — uses terminal transition (no channel creation needed)
state awaiting_input(msg: UserMessage):
  dtools.user_prompt(question: "How should we proceed?"):
  transition {
    str as answer -> processing(answer)
  }
```

**Surface-specific rendering**:
- **CLI**: `user_print` outputs to stderr. `user_prompt` uses readline.
- **Studio**: `user_print` renders as text cards. `user_prompt` renders as a text input field.

### DSL Examples

**Note on syntax**: The syntax in these examples is **illustrative, not normative**. It conveys the intended semantics and feel of the language, but is not defined by a formal grammar. A formal grammar (EBNF or PEG) is produced in Phase 0 as a reference specification (Feature 0b) and validated against a corpus of edge cases (Feature 0c) before parser implementation begins in Phase 1. Where examples disagree with each other or with prose descriptions elsewhere in this document, the formal grammar will be the tiebreaker. Until the formal grammar is produced (Phase 0, Feature 0b), the examples in this document serve as the de facto syntax specification. When the grammar is written, it must be reconciled against every example in this document and any divergences resolved by updating the examples.

The following examples explore Dagent syntax through four scenarios of increasing complexity. They exercise the full language surface: records with semantic comments, standalone and inline enums, prompt blocks, state machines, channels with `transition{}` blocks, `bind`/channel sends, error handling, agent stores, KB store parameters, Python interop, sub-agent spawning, and long-lived agents.

---

#### Example 1: Code Reviewer (simple, single agent)

A single run-to-completion agent. Takes a diff, produces a structured review. Demonstrates: records with semantic comments, inline enum, `@python def`, prompt block with terminal `transition`, `PromptError` handling.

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

record ReviewResult:
  review: Review      # The parsed review from the LLM
  diff: Diff          # The original diff for context

agent code_reviewer(repo: str, branch: str) -> Review:
  state start(repo: str, branch: str):
    diff = dtools.git_diff(branch)
    -> analyze(diff)

  state analyze(diff: Diff):
    prompt(name="analyze_diff"):
      system: You are an expert code reviewer.
      user:
        Review this code diff. Identify concerns, suggest improvements,
        and provide a verdict.

        {diff}
      output: Review
      transition {
        Review as review -> done(review),
      PromptError as e -> done(Review(
        summary: "Review failed.",
        concerns: [],
        suggestions: [],
        verdict: needs_discussion
      ))
    }

  state done(review: Review):
    return review
```

---

#### Example 2: Research Team (fan-out, iterative refinement)

A top-level orchestrator that plans research, fans out to specialist sub-agents, iterates when confidence is low, runs a group debate, and synthesizes a final report. Demonstrates: imports, `spawn` + `transition{}` for sub-agent orchestration, `store.run`-based bookkeeping for fan-out collection, state machine with loops, standalone enum, prompt blocks with terminal `transition`.

**Orchestrator:**

```dagent
# research_team.dg

import researcher, Finding from ./agents/researcher.dg
import debater from ./agents/debater.dg
import synthesizer from ./agents/synthesizer.dg

enum SpecialistType:
  technical    # Engineering, architecture, implementation
  historical   # Timeline, evolution, prior art
  comparative  # Alternatives analysis, pros/cons
  statistical  # Data-driven, metrics, benchmarks

record ResearchQuery:
  topic: str
  depth: enum(shallow, moderate, deep)
  constraints: list[str] = []

record ResearchPlan:
  subtopics: list[Subtopic]
  approach: str

record Subtopic:
  name: str
  specialist: SpecialistType
  questions: list[str]

record FinalReport:
  title: str
  executive_summary: str
  sections: list[Section]
  confidence: float
  open_questions: list[str]

record Section:
  heading: str
  content: str
  claims: list[Claim]

record Claim:
  statement: str
  evidence: str
  confidence: float

record RefinedSubtopics:
  subtopics: list[Subtopic]
  query: ResearchQuery
  prior_results: list[Finding]

agent research_team(query: ResearchQuery) -> FinalReport:
  store:
    run:
      iteration: int = 0
      max_iterations: int = 3
      pending: int = 0
      findings: list[Finding] = []
      new_findings: list[Finding] = []
      debate_pending: int = 0
      round1: list[DebateMessage] = []
      round2: list[DebateMessage] = []

  state start(query: ResearchQuery):
    channel(findings_ch, "Research findings from sub-agents")
    bind receive findings_ch: [Finding]
    channel(debate_ch, "Debate messages from debaters")
    bind receive debate_ch: [DebateMessage]
    channel(report_ch, "Final report from synthesizer")
    bind receive report_ch: [FinalReport]
    -> planning(query)

  state planning(query: ResearchQuery):
    prompt(name="create_plan"):
      system: You are a research planning specialist.
      user:
        Create a research plan for this topic. Break it into subtopics,
        each with a specialist type and specific questions.
        Depth: {query.depth}

        Topic: {query.topic}
        Constraints: {query.constraints}
      output: ResearchPlan
      transition {
        ResearchPlan as plan -> researching(query, plan),
        PromptError as e -> done(query, FinalReport(
          title: "Planning failed",
          executive_summary: e.message,
          sections: [],
          confidence: 0.0,
          open_questions: []
        ))
      }

  state researching(query: ResearchQuery, plan: ResearchPlan):
    store.run.pending = len(plan.subtopics)
    store.run.findings = []
    for sub in plan.subtopics:
      spawn researcher(sub), result -> findings_ch
    transition {
      findings_ch {
        Finding as f -> collecting_research(query, f)
      }
    }

  state collecting_research(query: ResearchQuery, f: Finding):
    store.run.findings.append(f)
    store.run.pending -= 1
    if store.run.pending == 0:
      -> evaluating(query, store.run.findings)
    transition {
      findings_ch {
        Finding as f -> collecting_research(query, f)
      }
    }

  state evaluating(query: ResearchQuery, results: list[Finding]):
    prompt(name="refine_subtopics"):
      system: You are a research planning specialist.
      user:
        These subtopics had low confidence. Generate targeted
        follow-up subtopics.

        Low confidence findings: {[r for r in results if r.confidence < 0.5]}
      output: list[Subtopic]
      transition {
        list[Subtopic] as subtopics if subtopics and store.run.iteration < store.run.max_iterations -> refining(query, results, subtopics),
        list[Subtopic] -> debating_start(query, results),
        PromptError -> debating_start(query, results)
      }

  state refining(query: ResearchQuery, prior_results: list[Finding], subtopics: list[Subtopic]):
    store.run.iteration += 1
    store.run.pending = len(subtopics)
    store.run.new_findings = []
    for sub in subtopics:
      spawn researcher(sub), result -> findings_ch
    transition {
      findings_ch {
        Finding as f -> collecting_refinement(query, prior_results, f)
      }
    }

  state collecting_refinement(query: ResearchQuery, prior_results: list[Finding], f: Finding):
    store.run.new_findings.append(f)
    store.run.pending -= 1
    if store.run.pending == 0:
      -> evaluating(query, prior_results + store.run.new_findings)
    transition {
      findings_ch {
        Finding as f -> collecting_refinement(query, prior_results, f)
      }
    }

  state debating_start(query: ResearchQuery, results: list[Finding]):
    store.run.debate_pending = 3
    store.run.round1 = []
    for role in ["advocate", "critic", "synthesizer"]:
      spawn debater(role, query.topic, results), result -> debate_ch
    transition {
      debate_ch {
        DebateMessage as m -> collecting_round1(query, results, m)
      }
    }

  state collecting_round1(query: ResearchQuery, results: list[Finding], m: DebateMessage):
    store.run.round1.append(m)
    store.run.debate_pending -= 1
    if store.run.debate_pending == 0:
      -> debating_round2(query, results, store.run.round1)
    transition {
      debate_ch {
        DebateMessage as m -> collecting_round1(query, results, m)
      }
    }

  state debating_round2(query: ResearchQuery, results: list[Finding], round1: list[DebateMessage]):
    store.run.debate_pending = 3
    store.run.round2 = []
    for role in ["advocate", "critic", "synthesizer"]:
      spawn debater(role, query.topic, results, round1), result -> debate_ch
    transition {
      debate_ch {
        DebateMessage as m -> collecting_round2(query, results, round1, m)
      }
    }

  state collecting_round2(query: ResearchQuery, results: list[Finding], round1: list[DebateMessage], m: DebateMessage):
    store.run.round2.append(m)
    store.run.debate_pending -= 1
    if store.run.debate_pending == 0:
      -> synthesizing(query, results, round1 + store.run.round2)
    transition {
      debate_ch {
        DebateMessage as m -> collecting_round2(query, results, round1, m)
      }
    }

  state synthesizing(query: ResearchQuery, results: list[Finding], debate: list[DebateMessage]):
    spawn synthesizer(query, results, debate), result -> report_ch
    transition {
      report_ch {
        FinalReport as report -> done(query, report)
      }
    }

  state done(query: ResearchQuery, report: FinalReport):
    return report
```

**Sub-agent -- researcher:**

```dagent
# agents/researcher.dg

record Finding:
  subtopic: str
  claims: list[Claim]
  confidence: float
  sources_needed: list[str]

agent researcher(subtopic: Subtopic) -> Finding:
  state start(subtopic: Subtopic):
    results = dtools.web_search(subtopic.name)
    -> analyze(subtopic, results)

  state analyze(subtopic: Subtopic, results: list):
    prompt(name="research"):
      system: You are a thorough research analyst.
      user:
        Research this subtopic thoroughly. Answer the questions.
        Assess confidence in each claim.

        Subtopic: {subtopic.name}
        Questions: {subtopic.questions}
        Search results: {results}
      output: Finding
      transition {
        Finding as f -> done(f),
        PromptError as e -> done(Finding(
          subtopic: subtopic.name,
          claims: [],
          confidence: 0.0,
          sources_needed: []
        ))
      }

  state done(finding: Finding):
    return finding
```

**Sub-agent -- debater:**

```dagent
# agents/debater.dg

record DebateMessage:
  author: str
  content: str
  references: list[str]
  position: enum(support, challenge, synthesize)

agent debater(role: str, topic: str, findings: list[Finding], prior_debate: list[DebateMessage] = []) -> DebateMessage:
  state start(role: str, topic: str, findings: list[Finding], prior_debate: list[DebateMessage]):
    prompt(name="debate"):
      system: You are a {role} in a research debate. Be rigorous and evidence-based.
      user:
        Debate this topic: {topic}
        Review findings. Support, challenge, or synthesize.
        Reference specific claims.

        Findings: {findings}
        Prior debate: {prior_debate}
      output: DebateMessage
      transition {
        DebateMessage as m -> done(m),
        PromptError as e -> done(DebateMessage(
          author: role,
        content: "Debate contribution failed.",
        references: [],
        position: synthesize
      ))
    }

  state done(message: DebateMessage):
    return message
```

**Sub-agent -- synthesizer:**

```dagent
# agents/synthesizer.dg

agent synthesizer(query: ResearchQuery, findings: list[Finding], debate: list[DebateMessage]) -> FinalReport:
  state start(query: ResearchQuery, findings: list[Finding], debate: list[DebateMessage]):
    prompt(name="synthesize"):
      system: You are a research synthesis expert.
      user:
        Synthesize all findings and debate into a final report.
        Assess overall confidence. List open questions.

        Topic: {query.topic}
        Depth: {query.depth}
        Constraints: {query.constraints}
        Findings: {findings}
        Debate: {debate}
      output: FinalReport
      transition {
        FinalReport as report -> done(report),
        PromptError as e -> done(FinalReport(
          title: "Synthesis failed",
          executive_summary: e.message,
          sections: [],
          confidence: 0.0,
          open_questions: []
        ))
      }

  state done(report: FinalReport):
    return report
```

---

#### Example 3: Customer Support Bot (state machine, channels, prompt context, escalation)

A stateful support agent that handles a customer conversation across multiple turns. Demonstrates: standalone enums, `store:` dictionary, `prompt_context_new()` for multi-turn LLM memory, state machine with message-driven transitions, `->` channel sends, `bind`, `match` expressions, MainAgent pattern, prompt blocks with terminal `transition`.

```dagent
# support_bot.dg

enum Priority:
  low        # Resolve within a week
  medium     # Resolve within 24 hours
  high       # Resolve within 4 hours
  critical   # Immediate, SLA at risk

enum SupportAction:
  escalate
  close_ticket
  transfer
  none

record Ticket:
  id: str
  customer_name: str
  issue: str
  priority: Priority

record CustomerMessage:
  text: str
  attachments: list[str] = []

record AgentResponse:
  text: str
  actions: list[SupportAction] = []

record EscalationRequest:
  reason: str
  context_summary: str
  ticket: Ticket

record PriorityUpdate:
  ticket_id: str
  new_priority: Priority

def should_escalate(store) -> bool:
  return store.run.failed_attempts >= 3 or store.run.ticket.priority == Priority.critical

agent main(customer_input: read channel, agent_output: write channel,
           escalations: write channel, priority_updates: read channel,
           support_kb: read kb_store) -> str:
  store:
    run:
      ticket: Ticket | None = null
      history: list[CustomerMessage] = []
      failed_attempts: int = 0
      resolution: str | None = null
      support_llm: PromptContext | None = null

  state start(ticket: Ticket):
    store.run.ticket = ticket
    bind receive customer_input: [CustomerMessage]
    bind receive priority_updates: [PriorityUpdate]

    store.run.support_llm = prompt_context_new(f"""
      You are a helpful customer support agent.
      Be empathetic and professional.
      Customer: {store.run.ticket.customer_name}
      Issue: {store.run.ticket.issue}
    """)

    prompt(ctx=store.run.support_llm, name="greet_customer"):
      user: Greet the customer by name and acknowledge their issue.
      output: AgentResponse
      transition {
        AgentResponse as response, ctx -> greeted(response, ctx),
        PromptError as e -> escalating
      }

  state greeted(r: AgentResponse, ctx: PromptContext):
    store.run.support_llm = ctx
    r -> agent_output

    transition {
      customer_input {
        CustomerMessage as msg -> diagnosing(msg)
      },
      priority_updates {
        PriorityUpdate{new_priority=critical} -> escalating
      },
      timeout(300) -> escalating
    }

  state diagnosing(msg: CustomerMessage):
    prompt(name="diagnose_issue", ctx=store.run.support_llm):
      user:
        The customer said: {msg.text}
        Knowledge base results: {support_kb.search(msg.text, limit=5)}
        Diagnose the issue. Determine if solved or need more info.
      output: AgentResponse
      transition {
        AgentResponse as diagnosis, ctx -> diagnosed(msg, diagnosis, ctx),
        PromptError as e -> escalating
      }

  state diagnosed(msg: CustomerMessage, diagnosis: AgentResponse, ctx: PromptContext):
    store.run.support_llm = ctx
    store.run.history.append(msg)
    diagnosis -> agent_output

    if close_ticket in diagnosis.actions:
      transition {
        customer_input {
          CustomerMessage as msg -> solving(msg)
        },
        priority_updates {
          PriorityUpdate{new_priority=critical} -> escalating
        }
      }
    elif should_escalate(store):
      -> escalating
    else:
      store.run.failed_attempts += 1
      transition {
        customer_input {
          CustomerMessage as msg -> diagnosing(msg)
        },
        priority_updates {
          PriorityUpdate{new_priority=critical} -> escalating
        }
      }

  state solving(msg: CustomerMessage):
    prompt(name="provide_resolution", ctx=store.run.support_llm):
      user: Provide the resolution steps and confirm with the customer.
      output: AgentResponse
      transition {
        AgentResponse as resolution, ctx -> solved(resolution, ctx),
        PromptError as e -> escalating
      }

  state solved(resolution: AgentResponse, ctx: PromptContext):
    store.run.support_llm = ctx
    resolution -> agent_output
    store.run.resolution = resolution.text
    return store.run.resolution

  state escalating:
    prompt(name="summarize_escalation", ctx=store.run.support_llm):
      user:
        Summarize the conversation for the escalation team.
        What was tried, why it didn't work.
      output: EscalationRequest
      transition {
        EscalationRequest as summary, ctx -> escalated(summary, ctx),
        PromptError as e -> escalation_failed
      }

  state escalated(summary: EscalationRequest, ctx: PromptContext):
    store.run.support_llm = ctx
    summary -> escalations
    AgentResponse(
      text: "I've escalated your issue to our specialist team.",
      actions: [escalate]
    ) -> agent_output
    return store.run.resolution

  state escalation_failed:
    AgentResponse(
      text: "I've escalated your issue to our specialist team.",
      actions: [escalate]
    ) -> agent_output
    return store.run.resolution
```

**MainAgent channel bootstrapping**: The `main` agent declares channel and KB store parameters in its signature. When the runtime executes a `.dg` file, it creates the channels declared in the MainAgent's parameter list, wires the bindings, and passes the live channels to the agent before execution begins.

---

#### Example 4: Content Publishing Pipeline (multi-stage, conditional branching, loops, long-lived monitor)

A multi-stage content pipeline: draft, review, optionally revise in a loop, publish, then monitor performance. Demonstrates: multi-file orchestration, conditional branching, revision loops with a cap, long-lived agent with schedule ticks, `@python def` side effects, `ChildError` handling, MainAgent pattern.

**Orchestrator:**

```dagent
# content_pipeline.dg

import drafter from ./agents/drafter.dg
import reviewer from ./agents/reviewer.dg
import performance_monitor from ./agents/performance_monitor.dg

record Brief:
  topic: str
  audience: str
  tone: str
  max_words: int = 1500

record Draft:
  title: str
  body: str
  word_count: int

record ReviewResult:
  quality: enum(publish, revise, reject)
  feedback: list[str]
  strengths: list[str]

record PublishedContent:
  title: str
  body: str
  revision_count: int
  review_notes: str

@python
def publish_to_cms(content: PublishedContent):
  from my_cms import publish
  publish(content)

agent main() -> PublishedContent:
  store:
    run:
      revision: int = 0
      max_revisions: int = 3
      current_draft: Draft | None = null
      feedback_history: list[ReviewResult] = []
      published: PublishedContent | None = null

  state start(brief: Brief):
    channel(alerts, "Performance alerts from the content monitor")
    bind receive alerts: [str]
    channel(drafts, "Drafts from drafter sub-agent")
    bind receive drafts: [Draft]
    channel(reviews, "Reviews from reviewer sub-agent")
    bind receive reviews: [ReviewResult]

    spawn drafter(brief, store.run.feedback_history, label="drafter"), result -> drafts
    transition {
      drafts {
        Draft as d -> reviewing(brief, d)
      },
      children {
        ChildError -> draft_failed(brief)
      }
    }

  state draft_failed(brief: Brief):
    return PublishedContent(
      title: "FAILED: " + brief.topic,
      body: "",
      revision_count: store.run.revision,
      review_notes: "Drafter agent failed."
    )

  state reviewing(brief: Brief, draft: Draft):
    store.run.current_draft = draft
    spawn reviewer(store.run.current_draft, brief, label="reviewer"), result -> reviews
    transition {
      reviews {
        ReviewResult as review -> reviewed(brief, review)
      }
    }

  state reviewed(brief: Brief, review: ReviewResult):
    match review.quality:
      case publish:
        -> publishing(brief, review.strengths.join("; "))

      case revise if store.run.revision < store.run.max_revisions:
        -> revising(brief, review.feedback)

      case revise:
        -> publishing(brief, review.strengths.join("; "))

      case reject if store.run.revision < store.run.max_revisions:
        -> revising(brief, review.feedback)

      case reject:
        return PublishedContent(
          title: "FAILED: " + brief.topic,
          body: "",
          revision_count: store.run.revision,
          review_notes: "Pipeline failed after max attempts."
        )

  state publishing(brief: Brief, notes: str):
    content = PublishedContent(
      title: store.run.current_draft.title,
      body: store.run.current_draft.body,
      revision_count: store.run.revision,
      review_notes: notes
    )
    publish_to_cms(content)
    store.run.published = content
    spawn performance_monitor(content.title, alerts, label="monitor")
    transition {
      alerts {
        str as alert -> monitoring(brief, alert)
      },
      children {
        _ -> done(brief)
      }
    }

  state revising(brief: Brief, feedback: list[str]):
    store.run.feedback_history.append(feedback)
    store.run.revision += 1
    spawn drafter(brief, store.run.feedback_history), result -> drafts
    transition {
      drafts {
        Draft as d -> reviewing(brief, d)
      }
    }

  state monitoring(brief: Brief, alert: str):
    dtools.user_print(alert)
    transition {
      alerts {
        str as alert -> monitoring(brief, alert)
      },
      children {
        AgentComplete -> done(brief)
      }
    }

  state done(brief: Brief):
    return store.run.published
```

**Sub-agent -- drafter:**

```dagent
# agents/drafter.dg

import Brief, Draft, ReviewResult from ../content_pipeline.dg

agent main() -> Draft:
  state start(brief: Brief, prior_feedback: list[str]):
    prompt(name="draft"):
      system:
        You are a professional content writer.
        Audience: {brief.audience}
        Tone: {brief.tone}
      user:
        Write an article on this topic.
        Topic: {brief.topic}
        Word limit: {brief.max_words}
        Prior feedback to address: {prior_feedback}
      output: Draft
      transition {
        Draft as d -> done(d),
        PromptError as e -> done(Draft(
          title: "Draft failed",
          body: "",
          word_count: 0
        ))
      }

  state done(draft: Draft):
    return draft
```

**Sub-agent -- reviewer:**

```dagent
# agents/reviewer.dg

agent main() -> ReviewResult:
  state start(draft: Draft, brief: Brief):
    prompt(name="review_draft"):
      system: You are a professional content editor.
      user:
        Review this article draft against the brief.
        Assess quality. Provide specific feedback and note strengths.

        Brief topic: {brief.topic}
        Target audience: {brief.audience}
        Desired tone: {brief.tone}
        Word limit: {brief.max_words}

        Draft:
        {draft.body}
      output: ReviewResult
      transition {
        ReviewResult as r -> done(r),
        PromptError as e -> done(ReviewResult(
          quality: reject,
          feedback: ["Review failed."],
          strengths: []
        ))
      }

  state done(review: ReviewResult):
    return review
```

**Long-lived sub-agent -- performance monitor:**

```dagent
# agents/performance_monitor.dg

record ContentMetrics:
  views: int
  avg_read_time: float
  bounce_rate: float

@python
def fetch_metrics(title: str) -> ContentMetrics:
  from my_analytics import get_metrics
  return get_metrics(title)

agent main(alerts: write channel):
  store:
    run:
      checks: int = 0
      max_checks: int = 24
      title: str = ""

  state start(title: str):
    store.run.title = title
    channel(ticks, "Hourly metric check schedule")
    schedule(3600, ticks)
    bind receive ticks: [Tick]

    transition {
      ticks {
        Tick -> checking
      },
      stdin {
        WrapUp -> stop
      }
    }

  state checking:
    metrics = fetch_metrics(store.run.title)
    store.run.checks += 1

    if metrics.bounce_rate > 0.7:
      -> analyzing_bounce(metrics)
    elif store.run.checks >= store.run.max_checks:
      return
    else:
      transition {
        ticks {
          Tick -> checking
        },
        stdin {
          WrapUp -> stop
        }
      }

  state analyzing_bounce(metrics: ContentMetrics):
    prompt(name="analyze_bounce"):
      system: You are a content performance analyst.
      user:
        This content has a high bounce rate. Analyze possible causes
        based on the metrics.

        Title: {store.run.title}
        Metrics: {metrics}
        Check number: {store.run.checks}
      output: str
      transition {
        str as analysis -> alerting(analysis),
        PromptError as e -> alerting("Bounce analysis failed")
      }

  state alerting(analysis: str):
    "High bounce for '{store.run.title}': {analysis}" -> alerts

    if store.run.checks >= store.run.max_checks:
      return

    transition {
      ticks {
        Tick -> checking
      },
      stdin {
        WrapUp -> stop
      }
    }
```

---

### DSL Syntax Observations

Patterns that emerged across the examples:

**What works well**:
1. `prompt` / `system:` / `user:` / `output:` is visually distinct and self-documenting. Prompt blocks use `route` blocks (multi-channel) or terminal `transition` blocks (single-source). The compiler manages reply channels automatically. Named prompts decouple test mocks from state names.
2. Record comments are LLM output instructions — written for the model, not for human documentation.
3. Two-step agent model: `agent_name(args)` produces `AgentSpec`, `spawn` activates it. All complex patterns are standard library agents.
4. `record` with inline `enum()` for local use, standalone `enum` for shared use.
5. `transition{}` blocks make it explicit which channels and message patterns each state waits on. `timeout` eliminates boilerplate. `-> state` provides immediate transitions. `default` handles unmatched messages.
6. `dtools.*` provides common operations as a standard library. `@python def` reserved for domain-specific tools.
7. `import` keeps orchestrators focused on coordination logic.
8. Explicit prompt context management. The updated context flows back as part of the response record. In prompt blocks with terminal `transition`, the block captures it directly (via `OutputType as result, ctx`); with `route` blocks, the context is routed to a channel.
9. `agent ... -> Type` vs `agent ...` naturally distinguishes run-to-completion from long-lived.
10. `try/recover` + `await` unifies sync and async error handling. A developer switching a function from sync to background only adds `await` — the error handling stays the same.
11. Built-in channels (stdin, stdout, children) with `on_child_error` provide uniform lifecycle and error propagation. Result values flow through explicit typed channels bound at spawn.
12. Terminal `transition` on prompt blocks provides concise blocking-prompt syntax for the common case — a state that sends a single prompt and transitions based on the result.
13. `await` is the simple path for single-source async operations. `route`/`transition` is the powerful path when you need multi-channel select, concurrent prompts, or streaming.
14. `yield_to_transition` allows skipping to the `transition{}` block mid-state, enabling guard-clause patterns without restructuring the state.

**Separation of concerns -- no defs inside agents**: `def` blocks are defined at the file level and cannot access channels, store, KB stores, prompts, spawn, or agent context. This means code that touches channels or stores must be inlined in each state. **Future ergonomic improvement**: A "state template" or "state mixin" mechanism could reduce this duplication without breaking the separation of concerns. Deferred to post-v1.

**Future ergonomic improvement -- transition block factoring**: `transition{}` blocks are often repeated across multiple states. A mechanism for sharing common transition patterns is deferred to post-v1.

**Reasoning model integration pattern**: Dagent's separation of deterministic control flow from LLM reasoning becomes *more* valuable with reasoning models. Reasoning models multiply the cost per prompt call (thinking tokens can be 10-50x the output tokens). Dagent handles orchestration deterministically -- for free -- and reserves LLM calls for states where reasoning adds value. Per-prompt `model` and `thinking` parameters enable tiered strategies.

**No hot reload**: Dagent does not support hot-reloading `.dg` files during a running agent. The correct workflow is: stop, modify, re-run.

**Error handling model (as shown in examples)**:

1. **Expression-level failures** — `try/recover(retries=N)` wraps both synchronous expressions and `await` expressions. With `await`, `try/recover` handles async errors (prompt failures, background `@python def` exceptions) using the same syntax as sync errors.

2. **Agent-level failures** — `ChildError` records flow upward via `children`. Each parent can enrich before re-propagating.

**Error categories**: Two distinct categories:
1. **Infrastructure errors** — Python exceptions, runtime errors. Handled via `try/recover` (sync or `await`) or `on_child_error`.
2. **Agent semantic errors** — domain-level failures expressed as typed records. Handled by control flow (if/else, match/case, transition patterns).

**Unified error handling via `await`**: The `await` keyword unifies sync and async error handling under `try/recover`. A developer switching a function from sync to background only needs to add `await` — the `try/recover` wrapper stays the same. The `route`/`transition` pattern remains for multi-channel select scenarios (listening on multiple async sources simultaneously), where errors are delivered as typed records on channels. Unhandled errors always propagate upward regardless of the handling mechanism.

### Memory and Learning Model

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| Agent Store | The mutable namespace scoped to a single agent instance. Two sub-scopes: `store.run.*` (volatile, per-run) and `store.agent.*` (persistent across runs, SQLite-backed). Agents share nothing; data between agents flows via records over channels |
| Memory Scopes | Two scopes: `store.run.*` (in-memory, volatile, per agent instance) and `store.agent.*` (persistent, SQLite-backed, per agent type). No shared memory between agents |
| Knowledge Base (KB) | (North star) Vector database for semantic retrieval via named KB stores. Declared at project level with semantic schemas and passed to agents as parameters with explicit access annotations |
| Trace Analytics | Post-run data analysis that detects statistical patterns across completed runs. Does not require LLM calls |

Dagent's memory system provides three storage layers and a learning model: `store.run.*` for per-instance volatile working state, `store.agent.*` for persistent state across runs, named KB stores for semantic retrieval (north star), and trace analytics for run pattern detection. Learning from past runs is a deliberate human activity: developers review traces and modify agent code between runs.

#### 1. Agent Store (Share-Nothing Model)

Dagent uses a **share-nothing** storage model. Each agent owns its data exclusively; data between agents flows via records over channels. Records are mutable within a single state's execution and copied at all boundaries (state transitions, channel sends, spawn parameters). The store is the mechanism for carrying mutable data across state boundaries within an agent.

**Store fields are mutable** and persist across state transitions within their scope. `store.run.history.append(msg)` mutates the store field directly. Store fields are the primary way to maintain mutable state across states.

**Store values crossing agent boundaries**: When a `store.run.*` or `store.agent.*` value is passed to a sub-agent via `spawn` parameters or sent through a channel, the runtime deep-copies the value. The sub-agent receives a logically independent instance — mutations by either side do not affect the other.

**Two scopes**:

| Scope | Lifetime | Visibility | Backed by | Purpose |
|-------|----------|-----------|-----------|---------|
| `store.run.*` | Single agent instance (one run) | Only the owning agent | In-memory (volatile) | Working state across states within a run |
| `store.agent.*` | Across runs of the same agent type | Only the owning agent | SQLite (persistent) | State that persists between top-level agent runs |

**`store.run.*`** is volatile in-memory storage scoped to a single agent instance. It is cleared when the agent terminates. All existing examples use `store.run.*`.

**`store.agent.*`** is persistent storage backed by SQLite. It survives across top-level agent runs. **Constraint**: `store.agent.*` cannot store run-specific references — refs, channels, `PromptContext`, and `AgentSpec` values are ephemeral to a run and cannot be persisted. Only serializable values (records, primitives, lists, dicts) can be stored in `store.agent.*`.

**Store declaration syntax**:

```dagent
agent main() -> Result:
  store:
    run:
      iteration: int = 0
      pending: int = 0
    agent:
      total_runs: int = 0
      last_result_summary: str = ""
```

**CLI**:

```bash
dagent store list                    # List all persistent stores with schema hashes
dagent store clear [agent-name]      # Erase persistent store.agent data
dagent store export [agent-name]     # Export store data as JSON
dagent store import <file.json>      # Import store data from JSON
dagent store delete <agent-name>     # Delete a specific agent's persistent store
```

**Schema integrity**: The runtime computes a hash of the `store.agent` block's field signatures (names + types + defaults). This hash is stored alongside the persistent data. On agent startup, the runtime compares the current schema hash against the stored hash. If they differ, the agent refuses to start with a clear error message listing the schema changes. The developer must `dagent store export` (to preserve data), `dagent store clear`, and optionally `dagent store import` after manual migration of the exported JSON.

**`store:` block with only `run:` fields**: When an agent has no persistent state, the `agent:` sub-scope can be omitted entirely:

```dagent
  store:
    run:
      accumulated: list[Result] = []
```

**Transactions for persistent store**:

`store.agent.*` access requires transactions when concurrent access is possible (multiple `dagent run` processes using the same agent type).

```dagent
transaction(store.agent.ledger, store.agent.stats):
  store.agent.ledger.total += amount
  store.agent.stats.count += 1
```

Transaction rules:
- Transactions **declare all prefix paths** they need exclusive access to (e.g., `store.agent.ledger`).
- Transactions are **queued in arrival order** and executed sequentially.
- Inside a transaction: only variables, arithmetic, control flow, and store access. **No `@python def` calls, no `prompt`, no `spawn`, no channel operations.**
- Transactions **cannot be nested**.
- Single-process access uses in-process locking. Cross-process access uses SQLite's WAL mode with advisory locks on the declared prefixes.

#### 2. Knowledge Base (North Star)

The knowledge base is a vector database for semantic retrieval, designed as a north-star feature. KB stores are **explicitly named**, declared at project level (`[tool.dagent.kb]` in `pyproject.toml`) with **semantic schemas**, and passed to agents as instantiation parameters with explicit access annotations (`read`, `write`, `readwrite`). Annotations can be narrowed when passing to sub-agents, never widened. Detailed KB store design (API, CLI, concurrency model, ephemeral stores) is deferred to the Phase 6 feature design.

#### 3. Trace Analytics (Run Pattern Detection)

The trace analytics system detects patterns across completed runs. It is a data analysis tool — no LLM calls required.

**What it detects**: Loop saturation, state failure hotspots, prompt quality signals, cost anomalies, latency outliers.

```bash
dagent analytics list
dagent analytics list --agent research_team
dagent analytics show <pattern-id>
dagent analytics clear
```

**Model selection**: Each prompt block can specify its model using an **abstract alias** defined in `[tool.dagent.llm]` in `pyproject.toml`. Prompt blocks never reference provider-specific model names.

```toml
[tool.dagent.llm]
default_model = "default"
default_thinking = 0

[tool.dagent.llm.models]
fast = "anthropic/claude-haiku-4-5"
default = "anthropic/claude-sonnet-4-5"
deep = "anthropic/claude-opus-4-5"
```

```dagent
# Prompt with an explicit model alias
prompt(model="fast"):
  user: Summarize this text.
  output: str
  route {
    str as result -> llm_reply,
    PromptError as e -> llm_reply
  }
```

**Reasoning models and thinking budget**: Optional `thinking` parameter on prompt blocks sets the thinking token budget. Thinking tokens are not included in prompt context history but are recorded in the trace.

**Structured output enforcement**: When a prompt declares `output: SomeRecord`, the runtime uses the strongest mechanism available from the provider (native structured output if supported, schema-in-prompt with post-hoc parsing otherwise). The `output:` declaration is the same regardless of provider.

#### 4. Tool Use Model

**Terms introduced in this section:**

| Term | Definition |
|------|-----------|
| `@python tool` | A function declaration that defines a tool — callable by agent code and describable to the LLM via `tools:` blocks in prompts. Distinct from `@python def` (which is a pure data transformation not exposed to the LLM) |
| TaskPlan | A structured record produced by the LLM that references available tools by name. The LLM proposes a plan of tool invocations; it cannot execute tools directly |
| TaskStep | A single step within a `TaskPlan`, referencing a tool name and its arguments |

**Core principle**: The LLM never invokes tools directly. It produces structured data (`TaskPlan`) that *references* tools. Agent code receives the plan, inspects/approves steps, and executes them deterministically. Each tool execution round is a visible state transition.

**Tool declaration with `@python tool`**:

```dagent
@python tool web_search(query: str, max_results: int = 10) -> list[SearchResult]:
  # Tool description (included in LLM prompt):
  # Search the web for information. Returns a list of search results.
  import httpx
  # ... implementation
```

`@python tool` is syntactically identical to `@python def` but semantically distinct:
- **`@python def`**: A pure data transformation. Not exposed to the LLM. Cannot be listed in `tools:` blocks.
- **`@python tool`**: An action with potential side effects. Exposed to the LLM via `tools:` blocks. The tool's docstring/comments are included in the LLM prompt as tool descriptions.

`dtools.*` is the standard library of `@python tool` definitions that ship with the runtime.

**Tool use in prompts — the `tools:` block**:

The `tools:` block in a prompt lists tools available to the LLM. This is metadata — tool descriptions and signatures are included in the prompt context so the LLM can plan, but the LLM cannot invoke tools directly.

```dagent
record TaskStep:
  tool: str            # Tool name (e.g., "web_search", "file_read")
  arguments: dict      # Arguments to pass to the tool
  reason: str          # Why this step is needed

record TaskPlan:
  steps: list[TaskStep]  # Ordered list of proposed tool invocations
  reasoning: str         # Overall reasoning for the plan
```

```dagent
state planning(task: Task):
  prompt(name="create_plan"):
    system: You are a planning assistant.
    user: Create a plan to accomplish: {task.description}
    tools: [web_search, file_read, file_write]
    output: TaskPlan
    transition {
      TaskPlan as plan -> reviewing(task, plan),
      PromptError as e -> failed(e)
    }
```

**Agent-code approval loop**:

The agent receives a `TaskPlan` as structured output and decides which steps to execute:

```dagent
state reviewing(task: Task, plan: TaskPlan):
  approved = [step for step in plan.steps if is_allowed(step)]
  if not approved:
    -> failed("No steps approved")
  -> executing(task, approved, 0, [])

state executing(task: Task, steps: list[TaskStep], idx: int, results: list[ToolResult]):
  if idx >= len(steps):
    -> replanning(task, results)
  step = steps[idx]
  result = execute_tool(step)
  results.append(result)
  -> executing(task, steps, idx + 1, results)

state replanning(task: Task, results: list[ToolResult]):
  prompt(name="next_step"):
    system: You are a planning assistant.
    user:
      Task: {task.description}
      Tool results so far: {results}
      What should we do next? If done, provide the final answer.
    tools: [web_search, file_read, file_write]
    output: TaskPlanOrResult
    transition {
      TaskPlanOrResult{plan: TaskPlan as plan} -> reviewing(task, plan),
      TaskPlanOrResult{result: FinalResult as result} -> done(result),
      PromptError as e -> failed(e)
    }
```

**Key design decisions**:
- **Visible state transitions**: Each tool execution round is a state transition — the agent's control flow is inspectable in the trace.
- **No implicit tool loops**: The LLM cannot loop on tool calls transparently. Each round goes through agent code, which decides whether to continue.
- **`tools:` is metadata**: The `tools:` block provides tool descriptions to the LLM's context. It does not create an execution mechanism.
- **Security preserved**: The LLM only produces `TaskPlan` records (structured data). All side effects are triggered by deterministic agent code.

**Multi-modal prompt input**: Prompt blocks can embed non-text artifacts using the same `{artifact}` interpolation syntax. The runtime handles format conversion per provider.

**Streaming prompt output**

Prompt blocks support incremental delivery via a `stream_parser` — a pure `fn` that runs in the agent's execution context to produce semantic chunks from raw LLM output. The gateway delivers raw chunks; the agent-side `stream_parser` transforms them.

```dagent
record PromptChunk:
  content: str
  prompt_id: str

record PromptCancelled:
  prompt_id: str
  partial: str
```

**`stream_parser` semantics:**

- A pure `fn` value — runs in the agent's execution context as an async task. The gateway delivers raw chunks; the `stream_parser` transforms them into semantic chunks before routing.
- Only available on prompt blocks with `route` handlers (not terminal `transition`).
- `stream_parser` and `chunk` handler are mandatory companions — parse-time error if one is missing.
- Only supported for `output: str`.

**Prompt cancellation**:

Inline prompts return a `prompt_ref` — an opaque handle to the in-flight prompt request. The agent can cancel a prompt with `cancel(prompt_ref)`, which causes the gateway to abort the request and deliver a `PromptCancelled` record on the prompt's reply channel.

```dagent
state cross_checking(data: Data):
  ref_a = prompt(name="analysis_a"):
    system: Analyze from perspective A.
    user: {data.content}
    output: AnalysisA
    route {
      AnalysisA as a -> results,
      PromptCancelled -> results,
      PromptError as e -> results
    }

  ref_b = prompt(name="analysis_b"):
    system: Analyze from perspective B.
    user: {data.content}
    output: AnalysisB
    route {
      AnalysisB as b -> results,
      PromptCancelled -> results,
      PromptError as e -> results
    }

  transition {
    results {
      AnalysisA as a -> got_first(a, ref_b),   # cancel the other
      AnalysisB as b -> got_first(b, ref_a),
    }
  }

state got_first(result: any, other: prompt_ref):
  cancel(other)   # cancel the still-running prompt
  -> done(result)
```

Prompts using `await` or terminal `transition` do not expose a `prompt_ref` — there is no handle to cancel. If cancellation is needed, use a prompt with a `route` block to obtain the `prompt_ref`.

#### 5. Prompt Context Management

Prompt context is an **explicit value** — an opaque data structure representing the accumulated conversation history. The agent creates, passes, stores, and manages context explicitly.

**Primitives**:

| Primitive | Signature | Description |
|-----------|-----------|-------------|
| `prompt_context_new` | `(system_prompt: str) -> PromptContext` | Create a new empty context with a system prompt |
| `prompt(ctx=...)` | Prompt with context | Pass context to a prompt call. Updated context returned as part of the response |
| `prompt_context_trim` | `(ctx: PromptContext, keep_recent: int) -> PromptContext` | Keep only the N most recent turns |
| `prompt_context_compact` | `(ctx: PromptContext, instructions: str)` with `route` block or terminal `transition` | Asynchronous LLM call for compaction |
| `prompt_context_tokens` | `(ctx: PromptContext) -> int` | Returns the current token count |

**Key design decisions**:
- **No implicit accumulation**: The agent explicitly stores updated context after each prompt call.
- **No automatic compaction**: The agent decides when and how to compact.
- **Context is stored in `store.run.*`**: Naturally survives state changes within a run.
- **Prompts without context**: A prompt without `ctx=` is a stateless single-turn call.

### Interfaces

CLI only for the initial release:

```bash
dagent init [project-name]
dagent run <agent.dg>
dagent test [<file.test.dg>]
dagent studio [<agent.dg>]
dagent store clear [agent-name]
dagent kb <subcommand>
dagent analytics <subcommand>
dagent trace <subcommand>
```

**`dagent init`**: Creates a minimal project directory with `pyproject.toml` (including `[tool.dagent]` section) and a skeleton `.dg` file.

**Getting Started flow**:

```bash
uv tool install dagent
dagent init my-agent
cd my-agent
dagent run my_agent.dg
```

The installed `dagent` CLI is a thin wrapper -- it reads `pyproject.toml`, resolves the pinned runtime via `uv`, and delegates.

### Data Model

Deferred to individual feature designs.

#### Data Versioning Policy

| Data format | Versioning mechanism | Compatibility rule |
|---|---|---|
| **Trace format** | `version` field in the trace header | Old traces remain readable by newer runtimes |
| **KB schemas** | Version pinned in `[tool.dagent.kb]` per KB store | Breaking schema changes require purge and re-index |
| **IR node classes** | Additive-only evolution | New node types do not break older programs |

## System Architecture

### Architecture Overview

The Dagent runtime is a single-process Python application built on **asyncio**. Each agent runs as an async task; the asyncio event loop multiplexes concurrent agents. `transition{}` blocks are the natural yield points.

Component structure:

```
┌──────────────────────────────────────────────────────────────────┐
│  CLI (dagent run / test / studio / ...)                          │
├──────────────────────────────────────────────────────────────────┤
│  Bootstrapper                                                    │
│  Reads pyproject.toml, resolves dagent version + deps via uv,    │
│  launches the correct runtime.                                   │
├───────────────────────────┬──────────────────────────────────────┤
│  .dg Parser (Phase 1)     │  Python IR Instantiation             │
│  .dg files -> Dagent IR   │  Python code -> Dagent IR            │
│  Parse-time validation,   │  Direct construction of IR node      │
│  reference resolution     │  classes (dagent.ir module)          │
│  Primary authoring path   │  For programmatic generation/testing │
├───────────────────────────┴──────────────────────────────────────┤
│  Dagent IR (shared target)                                       │
│  Graph of Python class instances, source location backlinks      │
├──────────────────────────────────────────────────────────────────┤
│  Runtime Engine                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ Agent Executor                                             │  │
│  │ State machines, defs, control flow, transition{}           │  │
│  ├──────────────────────────┬─────────────────────────────────┤  │
│  │ Channel System           │ Python Interop Layer            │  │
│  │ Point-to-point,          │ @python def dispatch,           │  │
│  │ bind/unbind,             │ async/sync (to_thread),         │  │
│  │ stdin/stdout/children,   │ optional microVM                │  │
│  │ on_child_error           │                                 │  │
│  ├──────────────────────────┴─────────────────────────────────┤  │
│  │ LLM Gateway (channel-based service)                        │  │
│  │ FIFO queue per provider, configurable concurrency,         │  │
│  │ priority lanes (fast/default/deep), throttling,            │  │
│  │ transparent retry, reply-to-channel                        │  │
│  ├────────────────────────────────────────────────────────────┤  │
│  │ Memory Layer                                               │  │
│  │ ┌──────────────┐  ┌───────────────┐  ┌─────────────────┐  │  │
│  │ │ store.run.*  │  │ Named KB      │  │ Trace           │  │  │
│  │ │ (in-memory)  │  │ Stores        │  │ Analytics       │  │  │
│  │ │ store.agent.*│  │ (LanceDB)     │  │ Pattern detect, │  │  │
│  │ │ (SQLite)     │  │               │  │ cost & quality  │  │  │
│  │ └──────────────┘  └───────────────┘  └─────────────────┘  │  │
│  └────────────────────────────────────────────────────────────┘  │
├──────────────────────────────────────────────────────────────────┤
│  Trace / Observability                                           │
│  Structured trace files: state transitions, prompt I/O,          │
│  LLM costs, channel events, errors                               │
├──────────────────────────────────────────────────────────────────┤
│  Studio (aspirational) — see Studio-HLD.md                       │
├──────────────────────────────────────────────────────────────────┤
│  Agent Designer (aspirational) — see Studio-HLD.md               │
└──────────────────────────────────────────────────────────────────┘
```

All runtime instrumentation uses OpenTelemetry from the start.

**Bootstrapper**: The globally installed `dagent` CLI is a thin wrapper. On every invocation: locate `pyproject.toml`, read the dagent version pin, resolve via `uv`, delegate to the resolved runtime.

**Data flow for a single agent run**:

1. CLI invokes the bootstrapper
2. IR is produced via parser (primary, from Phase 1) or Python instantiation (for programmatic use)
3. Runtime walks the IR graph with execution pointers
4. Prompt blocks send `PromptRequest` records to the LLM Gateway asynchronously
5. LLM Gateway dispatches, validates output, delivers `PromptResult` on reply channel
6. Store reads/writes are in-memory; KB store operations go to LanceDB
7. Channel sends/receives coordinate between concurrent agents
8. All activity is recorded in the trace file
9. Trace Analytics analyzes patterns across runs

### Architecture Decision Records (ADRs)

#### ADR-001: Channel-based concurrency with message-driven state machines

**Context**: Dagent needs a concurrency model that supports simple patterns with low cognitive overhead while also enabling complex coordination.

**Decision**: Use channels as the foundational concurrency primitive with message-driven state transitions. Every agent communicates through channels, including built-in channels (stdin, stdout, children). The language provides one orchestration primitive (`spawn`); all higher-level patterns are standard library agents. There is no blocking `spawn_and_wait` — all results arrive on channels. This uniformity extends to LLM calls: prompt blocks are asynchronous.

**Alternatives considered**:
- **(A) Explicit spawn with mailboxes (Erlang/actor model)**: Too verbose for simple patterns.
- **(B) Declarative patterns as language constructs**: Rejected — expressible as regular agents.
- **(C) Hybrid without shared foundation**: Two mental models without a unifying primitive.
- **(D) Channels with `await` and imperative transitions**: `await` on a single channel doesn't support multi-channel select with pattern matching.

**Consequences**:
- The runtime only needs to implement channels and spawn — dramatically simpler.
- All orchestration patterns are expressible as agents, making the system fully extensible.
- Error handling is unified: `ChildError` records on stdout, collected on `children`, governed by `on_child_error`.
- The `transition{}` block makes agents reactive and inspectable.

#### ADR-002: Grammar-first implementation strategy

**Context**: Building a custom DSL compiler and a novel agent runtime simultaneously creates high-risk coupling. However, deferring the DSL parser to a late phase (the original "IR-first" strategy) prevents developers from feeling the DSL's ergonomics early — and risks accumulating expensive tech debt if the IR design needs to change after many agents have been written in Python IR.

**Decision**: Define the formal grammar in Phase 0 and build the parser alongside the runtime in Phase 1. The `.dg` DSL is the primary authoring interface from Phase 1 onward. Writing agents in the DSL from the start ensures ergonomic feedback early and validates parser unambiguity continuously. Python IR instantiation remains available for programmatic agent generation and testing.

**Development sequence**:

```
Phase 0:  Define IR node classes + draft formal grammar
          ↓
Phase 1:  Build parser + runtime together; agents authored in .dg DSL
          Iterate on DSL ergonomics as runtime features land
          ↓
Phase 2:  Stateful agents — DSL is the primary interface
          ↓
Phase 3:  Multi-agent orchestration (channels, spawn, orchestration agents)
          ↓
Phase 3+: Python IR remains for programmatic generation
```

**Consequences**:
- **Early ergonomic feedback**: DSL design issues surface while the language surface is small and changes are cheap.
- **Parser unambiguity validated continuously**: Every new language feature is parsed immediately, catching grammar ambiguities early.
- **Two supported input paths** from Phase 1 onward: `.dg` files (primary) and Python IR (programmatic/testing).
- **Testing infrastructure**: Agents can be tested with pytest via Python IR, and with `dagent test` via `.dg` files.
- **IR rewrite cost is bounded**: Major IR changes driven by DSL ergonomics happen early (Phase 1-2) when the example corpus is small, not late when many agents exist.

#### ADR-003: Compiler-managed prompt channels

**Decision**: Prompts and background `@python def` (Mode B) are only invocable through compiler-managed constructs: prompt blocks with terminal `transition` (blocking, single-source), `await` (inline blocking), and prompt/def blocks with `route` (non-blocking, multi-channel). Manual `reply_to:` wiring is not supported.

**Rationale**:
- The compiler generates anonymous reply channels with correct type lists, eliminating the type-consistency gap.
- Unhandled errors propagate via the normal error system, enabling happy-path-only code.
- Consistent with the "parse-time where possible, runtime everywhere else" philosophy.

## Quality Attributes

### Security

In Dagent, **the LLM only produces structured data (records)**. All actions are triggered by deterministic code. The LLM cannot escape the `prompt:` block. The attack surface is "what did the agent author wire up?" — explicit, auditable, and visible in the source.

**Tool use preserves this model.** The `TaskPlan` is data, not execution. The agent's code decides which steps to approve before executing them. The LLM cannot invoke tools directly — it proposes plans via structured output, and agent code executes approved steps as visible state transitions.

#### Standard Tool Library (`dtools.*`)

`dtools` is a **standard library**, not a language primitive. `dtools.*` functions follow the same Mode A/Mode B distinction as user-written `@python def`: by default (Mode A), dtools are synchronous — they block and return their value directly. I/O-bound dtools are internally auto-wrapped in `asyncio.to_thread()` so the event loop stays free. The Mode B pattern (background, with `route` block) is available but not the default. This matches all examples in this document, where dtools are called synchronously (e.g., `diff = dtools.git_diff(branch)`, `results = dtools.web_search(...)`).

**Incremental implementation**: The dtools listed below represent the target standard library. They are implemented incrementally as example agents require them — not all at once. Each phase implements the dtools needed by that phase's example agents.

**File operations**:

| Tool | Signature | Description |
|------|-----------|-------------|
| `dtools.file_read` | `(path: str) -> str` | Read file contents |
| `dtools.file_write` | `(path: str, content: str)` | Create or overwrite file |
| `dtools.file_edit` | `(path: str, old: str, new: str)` | Targeted exact-string replacement |
| `dtools.file_patch` | `(path: str, patch: str)` | Apply a unified diff patch |
| `dtools.file_delete` | `(path: str)` | Delete a file |
| `dtools.file_search` | `(pattern: str, path?: str) -> list[str]` | Glob pattern matching |
| `dtools.file_grep` | `(pattern: str, path?: str, type?: str) -> list[Match]` | Regex content search |
| `dtools.dir_list` | `(path: str) -> list[Entry]` | List directory contents |

**Web operations**:

| Tool | Signature | Description |
|------|-----------|-------------|
| `dtools.web_search` | `(query: str, max_results?: int) -> list[SearchResult]` | Web search |
| `dtools.web_fetch` | `(url: str) -> str` | Fetch URL content |
| `dtools.http_request` | `(method: str, url: str, body?: str, headers?: dict) -> Response` | HTTP API calls |

**Git operations**:

| Tool | Signature | Description |
|------|-----------|-------------|
| `dtools.git_status` | `() -> GitStatus` | Working tree status |
| `dtools.git_diff` | `(ref?: str) -> str` | Show changes |
| `dtools.git_log` | `(n?: int) -> list[Commit]` | Recent commit history |
| `dtools.git_add` | `(files: list[str])` | Stage files |
| `dtools.git_commit` | `(message: str) -> Commit` | Create commit |
| `dtools.git_push` | `(remote?: str, branch?: str)` | Push to remote |
| `dtools.git_branch` | `(name: str, checkout?: bool)` | Create and optionally switch branch |

**User interaction operations**:

| Tool | Signature | Description |
|------|-----------|-------------|
| `dtools.user_print` | `(content: str)` | Print text to the user |
| `dtools.user_prompt` | `(question: str)` | Ask the user a question (background operation with `route`/`transition`) |

**Tool Security Scoping (`[tool.dagent.security]` in `pyproject.toml`)**:

```toml
[tool.dagent.security.tools.file]
read   = { allow = ["./workspace/**", "./docs/**"], deny = ["/etc/**", "~/.ssh/**"] }
write  = { allow = ["./workspace/**"], deny = ["**/*.dg", "**/.env"] }

[tool.dagent.security.tools.web]
search = { enabled = true }
fetch  = { allow_domains = ["docs.python.org", "*.github.com"] }

[tool.dagent.security.tools.git]
allow = ["status", "diff", "log", "add", "commit", "push", "branch"]
deny  = ["force-push", "reset --hard"]
```

#### Isolation via MicroVMs

For high-risk `@python def` operations, individual blocks can run in isolated microVMs:

```dagent
@python(isolation = "sandboxed")
def analyze_untrusted_code(code: str) -> AnalysisResult:
  import ast
  return analyze(ast.parse(code))
```

Default is no isolation. The serializable boundary on `@python def` makes isolation possible without interface changes.

#### Security Auditing

- **`dagent audit`**: Static analysis CLI reporting all `@python def` blocks, `dtools.*` calls, third-party tool usage, and KB store access graph.
- **Third-party agent review**: Auto-runs on `dagent install`.

### Reliability

#### Centralized LLM Call Management

All LLM calls flow through the LLM Gateway. The gateway runs **in-process** — it is a Python module within the runtime, not a separate service. This means no request deduplication across concurrent `dagent run` processes, no shared rate limiting, and no queue persistence across crashes. These are acceptable tradeoffs for the single-process architecture. If cross-process gateway capabilities are needed in the future, this would be a significant architectural change.

Phase 1 Feature 4 includes a minimal LLM Gateway (single-provider FIFO queue with configurable concurrency). The gateway is responsible for:

- **Request queuing and concurrency**: Per-provider FIFO queue.
- **Priority lanes**: `fast`/`default`/`deep` lanes based on model aliases.
- **Throttling**: Rate-limits per provider/model.
- **Transparent retry**: 429, 5xx, and network timeouts retried automatically.
- **Result delivery**: Via `route` handlers or compiler-managed anonymous channels.
- **Streaming**: Raw chunks delivered to agent; `stream_parser` applied in agent context.

```toml
[tool.dagent.llm]
default_model = "default"
max_concurrent_requests = 10
llm_unavailable_timeout = 120
default_thinking = 0
priority_lanes = true

[tool.dagent.llm.models]
fast = "anthropic/claude-haiku-4-5"
default = "anthropic/claude-sonnet-4-5"
deep = "anthropic/claude-opus-4-5"
domain = "private/legal-review-v3"

[tool.dagent.llm.providers.anthropic]
auth = "api_key"
api_key_env = "ANTHROPIC_API_KEY"

[tool.dagent.llm.providers.private]
type = "openai_compatible"
base_url_env = "PRIVATE_LLM_BASE_URL"
auth = "api_key"
api_key_env = "PRIVATE_LLM_API_KEY"
```

**Modular provider architecture**: Ships with an Anthropic provider. Additional providers are added behind the same interface. The model alias system (`fast`, `default`, `domain`, etc.) decouples agent code from provider details — a prompt block that says `model="domain"` works identically whether that alias points to a cloud API or a privately hosted model.

**Private and fine-tuned model support**: Because LLM tool-use competence is narrow (see Background, problem 6), domain-specific agents often benefit from fine-tuned models trained on their particular tools and output schemas. The provider configuration supports OpenAI-compatible endpoints out of the box, covering most private hosting platforms (vLLM, TGI, Ollama, etc.). This is a first-class concern, not an afterthought — the abstract model alias system means an agent can mix cloud models for general reasoning with private fine-tuned models for domain-specific tasks within the same program.

**Authentication**: Supports `api_key` (default) and `oauth` (Claude Pro/Max subscription). Private providers use whatever auth their endpoint requires, configured via environment variables.

#### Failure Mode Analysis

**Scenario 1: Many agents waiting on a single channel (backpressure cascade)**

When a channel's buffer fills, senders are suspended (backpressure). If 50 agents send to the same channel and the receiver is slow, all 50 senders block. The backpressure cascades: each blocked sender stops processing its own incoming channels, potentially blocking its own senders.

*Runtime behavior*: `StallWarning` records are emitted when agents exceed `stall_warning_threshold` (configurable in `[tool.dagent]`). The `channel_backpressure` trace event records sender ID, channel name, and wait duration. The overflow mechanism (`value -> channel, overflow: overflow_ch`) allows non-blocking sends with explicit notification.

**Deadlock cycle analysis**: When a `StallWarning` fires, the runtime performs wait-for graph analysis across all blocked agents. If a cycle is detected (Agent A waiting on channel X held by Agent B, which is waiting on channel Y held by Agent A), a `DeadlockDetected` record is emitted with the full cycle path. Post-mortem cycle analysis is also available via trace files using `dagent analytics deadlocks`.

*Mitigation*: Design with bounded fan-in. Use orchestration agents (`fan_out`, `work_distributor`) that aggregate results internally before forwarding. Monitor `channels_at_capacity` in `RuntimeMetrics`.

**Scenario 2: LLM gateway queue backup**

All prompt requests queue in the LLM Gateway's per-provider FIFO. If the provider rate-limits or goes down, the queue grows. Agents waiting for prompt results are blocked at their `transition{}` blocks.

*Runtime behavior*: `PromptOverflow` record is delivered on the overflow channel when the gateway queue is full. `prompt_queue_depth` in `RuntimeMetrics` tracks queue size. The `llm_unavailable_timeout` setting (default: 120s) causes queued requests to fail with `PromptError` if the provider is unreachable for too long.

*Mitigation*: Set `max_concurrent_requests` conservatively. Use `timeout()` clauses in `transition{}` blocks so agents don't wait indefinitely. Use priority lanes to ensure critical prompts are processed first.

**Scenario 3: `@python def` blocking the event loop**

A synchronous `@python def` is wrapped in `asyncio.to_thread()`, so it runs in a thread pool and doesn't block the event loop. However, if the thread pool is exhausted (too many concurrent `@python def` calls), new calls wait for a thread.

*Runtime behavior*: The asyncio thread pool has a default size. When exhausted, `@python def` calls queue silently. `agents_waiting` in `RuntimeMetrics` increases. No explicit error — just increased latency.

*Mitigation*: Use `@python async def` for I/O-bound operations (runs directly on the event loop). Limit concurrent `@python def` calls via the thread pool size. Background mode (`@python def(background)`) with `route` blocks prevents blocking the calling state.

**Scenario 4: Agent store growing very large**

`store.run.*` is in-memory with no implicit size limit. An agent that accumulates data (e.g., appending to a list indefinitely) can consume all available memory.

*Runtime behavior*: `max_store_size_mb` (configurable in `[tool.dagent]`) sets a per-agent limit. When `warn_at_percentage` is reached, a warning is logged. When the limit is exceeded, the agent is terminated with an error. The `store_write` trace event records writes for post-mortem analysis.

*Mitigation*: Set `max_store_size_mb` appropriately. Design agents to process and discard data rather than accumulate indefinitely. Use KB stores for large datasets.

**Scenario 5: Channel buffer exhaustion**

`max_channel_buffer_total_mb` limits total memory across all channel buffers. When a single channel buffer fills, senders block (backpressure). When the global limit is reached, new channel creation fails.

*Runtime behavior*: `channels_at_capacity` in `RuntimeMetrics` tracks how many channels are at their buffer limit. Configurable per-channel buffer size (default: 16 messages). The global limit prevents runaway memory usage from many channels.

*Mitigation*: Set buffer sizes appropriate to the workload. Use backpressure-aware sends with overflow channels. Monitor `RuntimeMetrics` for early warning.

### Privacy

Not a framework concern. All agent state is stored locally. What data is sent to LLM providers is determined by the agent's prompt blocks.

### Scalability

Not in scope for the initial release. Single-process, single-machine. The channel-based concurrency model is designed to be transport-agnostic for future multi-process/multi-machine execution.

### Error Messages

Three categories with source locations from IR backlinks:

**Compile errors**:

```
error: Unknown record type 'Findings' in output declaration
  --> agents/researcher.dg:24:14
   |
24 |     output: Findings
   |             ^^^^^^^^ did you mean 'Finding'?
```

**Runtime type errors**:

```
error: LLM output validation failed for prompt at agents/researcher.dg:31
  expected: Finding { subtopic: str, claims: list[Claim], confidence: float }
  received: { "subtopic": "quantum", "claims": "none found" }
                                      ^^^^^^ expected list[Claim], got str
```

**`@python def` errors**: Python tracebacks point directly at `.dg` source.

**Channel/concurrency errors**: Stall detection via `StallWarning`, deadlock cycle detection via `DeadlockDetected`, and `ChannelClosed` errors.

### Observability, Debugging, and Development Environment

#### Running Agents (CLI)

```bash
$ dagent run research_team.dg --input '{"topic": "quantum logistics", "depth": "moderate"}'

[research_team] started
[research_team] state: planning
[research_team] state: researching (3 sub-agents)
[research_team] state: done
[research_team] completed (1m46s, 14 prompts, ~$0.34)
```

#### Trace Format

Traces are structured event logs (JSON Lines). Core event types:

| Event Type | Payload |
|------------|---------|
| `state_transition` | from_state, to_state, context snapshot |
| `prompt_request` | prompt name, model, system text, user text, tools list, output schema |
| `prompt_response` | raw LLM output, parsed record, token counts, cost, latency |
| `channel_emit` | channel name, event type, payload, buffer_depth, buffer_capacity |
| `channel_receive` | channel name, event type, payload, buffer_depth, buffer_capacity |
| `channel_backpressure` | channel name, sender agent ID, buffer_depth, wait_duration_ms |
| `store_write` | agent ID, field path, value |
| `kb_store_write` | KB store name, key, value summary |
| `kb_store_search` | KB store name, query, result count, latency |
| `tool_call` | tool name, arguments, result, duration |
| `agent_spawn` | child agent ref, agent type, parameters |
| `agent_complete` | agent ID, result or error, duration |
| `record_copy` | source agent ID, destination, record type, size_bytes, duration_us |
| `error` | error category, message, stack trace |

#### Dagent Studio

Studio is an aspirational development environment — a browser-based application. See `Studio-HLD.md` for the north-star design covering Studio v0 (static graph + trace viewer), Studio v1 (live observation), and Studio v2 (full IDE).

#### Testing Framework

Dagent provides a built-in testing framework with three levels:

##### Level 1: Deterministic Tests (no LLM)

All prompts replaced with mock responses keyed by **prompt name**:

```dagent
test "escalation after 3 failed attempts":
  mock prompts:
    "greet_customer" -> AgentResponse(text: "Hello!", actions: [none])
    "diagnose_issue" -> AgentResponse(text: "Not sure.", actions: [none])

  mock kb_store support_kb -> ["No results found"]

  mock channel customer_input:
    - CustomerMessage(text: "Still broken")
    - CustomerMessage(text: "Tried that, didn't work")
    - CustomerMessage(text: "This is frustrating")

  ticket = Ticket(id: "T-100", customer_name: "Alice", issue: "login fails", priority: medium)
  result = run main(ticket)

  assert result == null
  assert_state_visited "escalating"
  assert_emitted escalations, count=1
```

##### Level 2: Prompt Unit Tests

Test individual prompts in isolation:

```dagent
test "researcher prompt includes existing findings":
  subtopic = Subtopic(name: "quantum algorithms", specialist: technical, questions: ["What algorithms exist?"])
  mock web_search -> ["Paper 1: Grover's algorithm", "Paper 2: QAOA"]
  captured = capture_prompt researcher(subtopic)
  assert captured.output_type == Finding
```

##### Level 3: Evaluation Tests (real LLM)

```dagent
eval "research produces coherent report" (runs=5):
  query = ResearchQuery(topic: "renewable energy storage", depth: shallow, constraints: ["focus on battery technology"])
  result = run research_team(query)
  assert result.confidence > 0.3
  assert len(result.sections) >= 2
```

##### Chaos / Fault Injection Testing

```bash
dagent test --chaos
dagent test --chaos --seed 42 --fault-rate 0.3
```

Supported fault types: agent death, channel timeout, channel close, LLM malformed output, slow agent.

#### In-Code Debug Hooks

```dagent
debug "Received: {msg.text}, attempts: {store.run.failed_attempts}"
assert store.run.failed_attempts < 10, "Too many failed attempts"
```

#### Configuration

```toml
[tool.dagent.traces]
enabled = true
dir = ".dagent/traces"
retention = "30d"
include_prompt_payloads = true
include_channel_buffer_depth = true

[tool.dagent.cost_tracking]
enabled = true

[tool.dagent.testing]
eval_parallel = false
eval_cost_limit = 5.00
```

## Open Questions

- **KB store schema migration**: Persistent KB stores declared in `[tool.dagent.kb]` outlive agent versions, but v1 uses strict validation + purge on mismatch. The proper solution -- monotonically versioned semantic schemas with developer-provided migration functions -- is deferred. Key sub-problems: migration chain ordering, rollback semantics, multi-store coordination, and KB re-embedding after schema changes.

- **Channel priority and fairness**: The current `transition{}` block semantics use first-match-in-declaration-order when messages are available on multiple channels. This creates starvation risk for lower-priority channels. A `(channel, message_type)` priority model is needed for production workloads but introduces fairness, ordering, and starvation concerns. Deferred to a dedicated design pass.

- **~~Inline prompt boilerplate~~** *(Resolved)*: Prompt blocks support a terminal `transition` block when they are the sole async source for the state's transition. Additionally, the `await` keyword provides the simplest path for single-source async operations. When the transition also listens on other channels or multiple async sources feed into it, `route` blocks are still required, but state locals persist through async boundaries — so direct forwarding (`Pattern -> channel`) suffices without wrapper records in most cases.

- **~~Tool use model~~** *(Resolved)*: `@python tool` declares tools (distinct from `@python def`). `dtools.*` is the standard library of tools. The LLM sees tool descriptions via `tools:` blocks in prompts but cannot invoke tools directly — it produces `TaskPlan` records. Agent code approves and executes steps as visible state transitions.

### Feature Roadmap

The HLD is designed to be sliced into smaller feature designs. Each phase produces a usable system and each feature design can reference the HLD as its north star.

**Phase 0 — IR Foundation & Language Specification** (goal: prove the IR design and establish the language specification)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 0a | **Dagent IR Node Classes** — Python class definitions for every DSL construct. The `Prompt` node supports terminal `transition` (blocking, single-source) and `route` blocks (non-blocking, multi-channel). Each node validates children at construction time. Every node carries source location metadata. The IR module (`dagent.ir`) is the canonical API for programmatic agent construction | — | Everything |
| 0b | **Formal Grammar (Draft)** — PEG or EBNF grammar covering the Phase 1 `.dg` language surface. Grows incrementally as features land in later phases. The grammar is provisional until Phase 2 validates it against real stateful agents — implementation experience wins over grammar formalism until then. Where HLD examples disagree with the grammar, resolve by updating whichever is less consistent with implementation experience | 0a | Draft `.dg` syntax spec |
| 0c | **Grammar Validation Corpus** — parse HLD examples plus 10+ edge-case programs (including adversarial cases) through a throwaway parser to validate unambiguity | 0b | Grammar confidence |
| 0d | **VS Code TextMate Grammar** — syntax highlighting for `.dg` files | 0b | Usable developer experience |
| 0e | **DSL vs. Python Comparison** — implement the Research Team example (Example 2) in both the `.dg` DSL (on paper) and plain Python (asyncio + dataclasses, runnable). Compare line count, cognitive load, correctness-by-construction, and error handling clarity side-by-side. If the DSL version is not clearly better in readability and correctness-by-construction, the DSL design needs another iteration before proceeding to Phase 1. This comparison document is a **Phase 1 entry gate** | 0b | Confidence that the DSL justifies its existence |

*Milestone: IR node classes exist and can represent all HLD examples. A draft formal grammar exists (finalized after Phase 2 validates it against stateful agents). VS Code highlights `.dg` files correctly. A side-by-side DSL vs. Python comparison demonstrates clear DSL advantages.*

**Phase 1 — Minimum Viable Runtime** (goal: Example 1 works end-to-end via `.dg` DSL)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 1 | **`.dg` Parser** — lexer + parser from Phase 0 grammar. Produces Dagent IR from `.dg` source files. Validated against grammar corpus. Covers Phase 1 grammar subset; grows incrementally with each new language feature in later phases | 0a, 0b, 0c | `.dg` files as the authoring interface from day one |
| 2 | **Runtime Engine** — IR graph walker with execution pointers, expressions, variables, control flow, `def` execution, `await` keyword | 0a, 1 | Everything |
| 3 | **Record & Type System** — runtime support for records, enums, `fn` type, `AgentSpec`, lambda expressions, partial application, runtime validation | 0a, 2 | Typed data throughout |
| 4 | **Prompt Blocks & LLM Integration** — runtime execution of prompt IR nodes via terminal `transition` and `route` blocks. Minimal LLM Gateway (single-provider FIFO queue with configurable concurrency). Anthropic Python SDK, modular provider interface | 2, 3 | Agents can call LLMs |
| 5 | **Python Interop** — execution of `@python def` blocks from IR, type marshaling | 2, 3 | Real-world side effects |
| 6 | **Error Handling** — `try/recover` IR node execution with retries and fallback values | 2 | Robustness |
| 7 | **CLI Runner v1** — `dagent run` accepting `.dg` files, progress logging, `pyproject.toml` bootstrapping | 1-6 | You can actually run agents |
| 8 | **Testing v1 (Level 1)** — test infrastructure using pytest, mock system (prompts keyed by prompt name), basic assertions. Deterministic tests only | 6 | Confidence in runtime correctness |

*Milestone: A single-file agent like the Code Reviewer (Example 1) runs via `.dg` DSL and produces a typed result.*

**Phase 2 — Stateful Agents** (goal: single complex agents with multi-turn conversations via `.dg` DSL)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 9 | **State Machines** — states, transitions, store block (with `store.run` and `store.agent` scopes) | Phase 1 | Multi-step agent behavior |
| 10 | **Import System** — cross-file records, enums, agents; dependency resolution | 2, 3 | Multi-file projects |
| 11 | **Prompt Context** — `prompt_context_new()`, `prompt_context_trim()`, `prompt_context_compact()`, `prompt_context_tokens()` | 4, 9 | Multi-turn conversational agents |
| 12 | **Tracing v1** — structured trace files (state transitions, prompt I/O, costs) | Phase 1, 9 | Post-mortem debugging |
| 13 | **Testing v1 Extensions** — state-machine assertions, channel mocking, `assert_emitted` | 8, 9 | Full state machine test coverage |

*Milestone: Support Bot (Example 3 minus channels) works — a stateful agent maintaining conversation context across states.*

**MVP Checkpoint — Go/No-Go Gate** (between Phase 2 and Phase 3)

Before investing in multi-agent orchestration, validate that the single-agent product is compelling. This is an explicit **go/no-go decision point** for the rest of the project:

- Is the DSL ergonomic? Do developers find it easier to read and write than framework equivalents?
- Are developers adopting it for real use cases?
- Do the testing primitives work in practice?
- Does it outperform the alternatives (LangGraph, CrewAI, etc.) for single-agent workflows?
- **DSL vs. Python comparison (updated)**: Re-run the Phase 0 Feature 0e comparison with a stateful agent (Example 3). The DSL must demonstrate clear advantages in readability, correctness-by-construction, and debuggability over the plain Python equivalent. If it doesn't, iterate on the DSL design before proceeding.

**If the answer to any of these is "no," iterate on Phases 1-2 before proceeding.** Phase 3+ is only justified if the single-agent experience is demonstrably better than existing alternatives. Do not proceed on momentum alone.

**Phase 3 — Multi-Agent Orchestration** (goal: Examples 2, 3, 4 work fully)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 14 | **Channel System** — typed point-to-point channels, `->` sends, `bind`/`unbind`, `transition{}` blocks with evaluation algorithm and `first` keyword, backpressure | Phase 1, 2 | Inter-agent communication |
| 15 | **Agent Spawning & Lifecycle** — `spawn` with result channel binding (`spawn spec, result -> channel`), built-in channels (stdout for lifecycle signals, children multiplexer), `wrap_up` for cooperative termination, `on_child_error`, cascade shutdown, per-agent timeouts | 9, 10, 14 | Multi-agent programs |
| 15a | **Generic Type Parameters & AgentSpec Interfaces** — generic types on agents, `AgentSpec` interface declarations with typed channel contracts | 14, 15 | Reusable orchestration agents |
| 16 | **Standard Library Orchestration Agents** — `map_reduce`, `pipeline`, `fan_out` as library agents using generic types | 14, 15, 15a | Common orchestration patterns |

*Milestone: Research Team (Example 2) and full Support Bot (Example 3) work.*

**Phase 4 — Reliability & Robustness** (goal: agents survive real-world failures)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 17 | **LLM Gateway v2** — priority lanes, multi-provider support, throttling, transparent retry, full streaming support. Upgrades the minimal gateway from Phase 1 Feature 4 | 4 | Reliable LLM calls at scale |
| 17a | **Persistent Store Transactions** — transaction system for `store.agent.*` with declared prefix locks, sequential execution, SQLite WAL for cross-process access | 9 | Safe concurrent persistent state |
| 18 | **Security v1** — tool library allow/deny scoping, outbound content validation, `@python def` isolation profiles | 5 | Safe deployment |
| 19 | **Security Auditing** — `dagent audit` CLI for static analysis. Auto-runs on `dagent install` | 2, 5, 18 | Trust decisions |

*Milestone: Agents handle real-world LLM failures gracefully. Operators can constrain tool access.*

**Phase 5 — Testing Maturity & Minimal Studio** (goal: prompt-level testing, basic visual inspection)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 20 | **Studio v0** (aspirational) — static agent graph, trace viewer, project navigator. See `Studio-HLD.md` | 12 | Visual post-run inspection |
| 21 | **Testing v2 (Levels 2 & 3)** — `eval` keyword, `capture_prompt`, evaluation tests with real LLM | 8, 13 | Prompt correctness and output quality verification |

*Milestone: All three test levels work. Studio v0 provides visual inspection.*

**Phase 6 — Knowledge & Analytics** (goal: agents improve over time)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 22 | **Named KB Stores with Semantic Schemas** — LanceDB integration, `dagent kb` CLI, incremental re-indexing | Phase 1 | Semantic retrieval |
| 23 | **Trace Analytics** — post-run pattern detection, `dagent analytics` CLI, Studio dashboard | 12, 22 | Run pattern visibility |

*Milestone: Run patterns are detected. Research agents index and search large documents.*

**Phase 7 — Advanced Security** (goal: untrusted code execution)

| # | Feature | Depends On | What it Unlocks |
|---|---------|-----------|-----------------|
| 24 | **MicroVM Isolation** — Firecracker/Docker isolation for `@python def` | 4, 18 | Untrusted code execution |

*Milestone: High-risk Python code runs in isolated sandboxes.*

---

**Follow-up Projects (North Star Goals)**

The following features are described in detail as north star goals. They inform feature designs for earlier phases — if a short-term gain does not outweigh a long-term goal, that is a signal that the technical debt is not worth incurring.

**Agent Designer** (goal: domain experts can create agents conversationally)

The **audience inflection point**. See `Studio-HLD.md` for full details.

| Feature | Depends On | What it Unlocks |
|---------|-----------|-----------------|
| **Agent Designer v1** — CLI-first conversational agent creation (`dagent design`). See `Studio-HLD.md` | Phase 3 | Domain experts can create agents |
| **Agent Designer: Test Generation** — generates Level 1 and Level 2 tests alongside agent code. See `Studio-HLD.md` | Agent Designer v1 | Tests for free |
| **Agent Designer v2** — modify existing agents, diff view, Trace Analytics integration. See `Studio-HLD.md` | Agent Designer v1, Trace Analytics | Iterative evolution |

**Studio Maturity** (goal: full IDE for power users)

| Feature | Depends On | What it Unlocks |
|---------|-----------|-----------------|
| **Studio v1** — live agent graph, prompt inspector, timeline, trace replay. See `Studio-HLD.md` | Studio v0 | Real-time debugging |
| **Studio v2** — code editor, visual state machine editor, breakpoints, Agent Designer integration. See `Studio-HLD.md` | Studio v1 | Full visual IDE |

*These north star goals inform but do not constrain the core implementation phases.*
