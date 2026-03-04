# HLD Revision Plan: Synthesized Changes

## Context

Following a principal engineer review of the Dagent HLD and the author's feedback, we need to update the HLD to reflect agreed-upon simplifications, a redesigned prompt execution model, and several clarifications. The changes range from fundamental (async prompt model, tool use within prompts) to scoping adjustments (KB scopes, AgentSpec simplification) to minor fixes.

---

## Changes

### 1. Always-Async Prompt Execution Model (MAJOR)

**What changes:** All prompt calls become asynchronous. A prompt call sends the request to the LLM Gateway and delivers the result to a channel. The agent handles the response via a `transition{}` block, never blocking inline.

**Impact on HLD sections:**
- **Prompt Blocks & LLM Integration** (rewrite): Remove synchronous `result = prompt(...)` syntax. Replace with `prompt(..., reply_to: channel)` pattern where the result arrives as a typed record on the specified channel.
- **All DSL examples** (rewrite): Every example that uses `result = prompt(...)` must be converted to the async pattern with a reply channel and transition block.
- **Prompt Context Management** (update): The `(result, PromptContext)` tuple return is replaced by the response record arriving on a channel. Need to define how updated PromptContext flows back (likely as part of the response record on the channel).
- **LLM Gateway** (update): The gateway becomes a channel-based service — it receives prompt requests from agents' channels and delivers results back to reply channels. FIFO queue with configurable concurrency per provider. Priority lanes (matching fast/default/deep model aliases) can be added later.
- **State machine structure** (update): Simple single-prompt agents now require at least two states (send prompt, receive result) or a single state with a transition block after the prompt call.
- **ADR-001** (update): Strengthens the "uniform execution model" argument — now even LLM calls use the channel/transition pattern.

**New async prompt pattern with reply_to record template:**

The `reply_to` parameter specifies both the target channel *and* a record template that maps prompt outputs into the record's fields. This gives the agent full control over the shape of the message arriving on the channel. The prompt can also emit errors.

```dagent
state diagnosing(msg: CustomerMessage):
  channel(llm_reply, "LLM diagnosis response")
  bind receive llm_reply

  prompt(name="diagnose", reply_to: llm_reply(
    DiagnosisResult{
      response: prompt.result,
      ctx: prompt.context,
      original_msg: msg
    }
  )):
    system: You are a diagnostic assistant.
    user: The customer said: {msg.text}
    output: AgentResponse

  transition {
    llm_reply {
      DiagnosisResult as r -> acting(r.response, r.ctx),
      PromptError as e -> handle_error(e)
    }
  }
```

**`reply_to` record template semantics:**
- `prompt.result` — the parsed output record (typed per `output:`)
- `prompt.context` — the updated `PromptContext` (if `ctx=` was provided)
- The template can include additional fields from the enclosing scope (e.g., `original_msg: msg`) to carry context through the async boundary
- On LLM failure (after gateway retries exhausted), a `PromptError` record is emitted on the same channel instead. The agent handles it via pattern matching in the `transition{}` block.

This avoids the need for a built-in `PromptResult` wrapper — the agent defines exactly what record arrives on the channel, and errors are first-class channel messages.

---

### 2. Prompt Block Redesign: system/user Split + Tool Use (MAJOR)

**What changes:**
- Prompt blocks get explicit `system:` and `user:` sections instead of `instructions:`.
- A new `tools:` parameter declares which dtools/python defs the LLM can request.
- The LLM returns a `TaskPlan` — a list of `Task(tool, params)` — that the agent can inspect, filter, and execute.

**Impact on HLD sections:**
- **Prompt block syntax** (rewrite): Replace `instructions:` with `system:` and `user:` sections. Add `tools:` parameter.
- **"LLM Output Is Data, Not Execution" security section** (update): LLM output is *still* data — the TaskPlan is a structured record. The agent decides whether to execute it. The security model is preserved because execution is still deterministic code, not LLM-driven.
- **All DSL examples** (update): Convert `instructions:` to `system:`/`user:`.
- **Record definitions** (add): Define `Task`, `TaskPlan`, `TaskResult` built-in records.
- **DSL Syntax Observations** (update): Update point 1 about prompt block syntax.

**Tool use model:**
```dagent
state fixing(bug: Bug):
  channel(llm_reply, "LLM fix plan")
  bind receive llm_reply

  prompt(name="fix_bug", reply_to: llm_reply(
    FixPlanResult{plan: prompt.result, ctx: prompt.context}
  )):
    system: You are an expert debugger.
    user: Fix this bug: {bug.description}
    tools: [dtools.file_read, dtools.file_edit, dtools.file_grep]
    output: TaskPlan

  transition {
    llm_reply {
      FixPlanResult as r -> executing(bug, r.plan, r.ctx),
      PromptError as e -> failed(bug, e)
    }
  }

state executing(bug: Bug, plan: TaskPlan, ctx: PromptContext):
  # Agent can inspect and filter tasks before running
  approved = [t for t in plan.tasks if is_safe(t)]

  try:
    results = plan.run(approved)  # Dagent executes the approved tools
    -> verifying(bug, results)
  recover:
    -> failed(bug, "Tool execution failed")
```

**TaskPlan structure:** Currently a list of `Task(tool, params)` entries. The control flow within a TaskPlan is sequential (list). Future evolution could introduce richer control flow primitives within the plan (conditionals, parallel branches) to let the LLM express more sophisticated tool use patterns — but this is deferred post-v1.

**Multi-round tool use:** If the LLM needs to see tool results before deciding next steps, the agent re-prompts with the tool results added to the context. This is an explicit loop in the state machine — not an implicit agent loop inside the prompt block. This keeps the deterministic control flow principle intact.

---

### 3. Multi-Modal Prompt Input

**What changes:** Add support for embedding non-text artifacts (images, PDFs, audio) in prompts via `{artifact}` references. The runtime uploads the artifact to the LLM provider and replaces the reference with the provider-specific identifier.

**Impact on HLD sections:**
- **Prompt block semantics** (add new subsection): Describe how artifacts are referenced, uploaded, and handled across providers.
- **Note provider compatibility caveat:** Not all providers/SDKs support the same artifact types. The runtime should validate artifact types against provider capabilities and raise a clear error if unsupported.

---

### 4. Structured Output Enforcement

**What changes:** Add explicit policy: use the LLM provider's native structured output mechanism (Anthropic tool use, OpenAI JSON mode) when available. Fall back to schema-in-prompt + post-hoc parsing when not.

**Impact on HLD sections:**
- **Prompt Blocks & LLM Integration** (add paragraph): Describe the structured output enforcement strategy.
- **LLM Gateway / Provider interface** (update): The provider interface must expose whether it supports native structured output.

---

### 5. KB Redesign: Named Stores with Semantic Schemas

**What changes:** Replace the scope-based KB model (run/agent/user scopes) with **explicitly named KB stores** that respect agent encapsulation. Named KB stores are declared at project level with semantic schemas. Agents receive access via instantiation parameters, like channels.

**Core principles:**
- An agent receives KB store access via its instantiation parameters — just like channels. No global binding, no implicit access.
- An agent can also create its own **ephemeral KB store** during its run (for its own working knowledge) and pass it to sub-agents via spawn parameters — same pattern as channels.
- Each KB store has a **semantic schema** — a natural language description of what knowledge it holds (e.g., "financial state of companies", "code review patterns for Python projects").
- The runtime can optionally validate (via LLM) that stored knowledge fragments comply with the store's semantic schema.

**Persistent KB stores declared at project level (dagent.toml):**
```toml
[kb.stores]
product_docs = { schema = "Product documentation, API references, user guides" }
code_patterns = { schema = "Code review patterns, common bugs, refactoring strategies" }
```

Persistent stores survive across runs. They are passed to the top-level agent by the runtime at startup (based on the MainAgent's parameter list), then threaded through the agent tree via spawn parameters.

**Agent receives KB stores as parameters:**
```dagent
# KB stores received as parameters — same as channels
agent researcher(topic: str, docs: read kb_store, findings: readwrite kb_store) -> Finding:
  state start(topic: str):
    relevant = docs.search(topic, limit=5)
    # ... research ...
    findings.store[topic] = finding   # write to the shared findings store
```

**Ephemeral KB stores created by agents (like channels):**
```dagent
agent research_team(query: ResearchQuery, docs: read kb_store) -> FinalReport:
  state start(query: ResearchQuery):
    # Create an ephemeral KB store for this research run
    kb_store(run_findings, "Research findings from all sub-agents")

    # Pass both the persistent docs store and the ephemeral findings store to children
    spawn researcher(sub, docs=docs, findings=run_findings) for sub in plan.subtopics

    # run_findings is discarded when research_team terminates
```

**Semantic validation (opt-in):**
```toml
[kb]
validate_on_store = false           # opt-in: LLM checks compliance on write
validation_model = "fast"           # cheap model for validation
```

When enabled, the runtime sends the knowledge fragment + the store's semantic schema to a small LLM and rejects the write if it doesn't comply. This catches agents accidentally writing irrelevant data to a shared store.

**KB store access annotations** (like channel annotations: `read`, `write`, `readwrite`):
- `read kb_store` — agent can search but not write
- `write kb_store` — agent can store but not search (rare, for ingestion agents)
- `readwrite kb_store` — agent can both search and store
- Annotations can be narrowed when passing to sub-agents (just like channels). A `readwrite` store can be passed as `read` to a sub-agent that should only search.

**Impact on HLD sections:**
- **Knowledge Base section** (rewrite): Replace scope-based model with named stores + parameter passing + semantic schemas.
- **KB syntax examples** (rewrite): All examples use named stores received as parameters.
- **KB CLI** (update): `dagent kb index ./docs --store product_docs`, `dagent kb search --store product_docs "query"`.
- **Security section** (update): KB access is part of the auditable surface — `dagent audit` reports which agents receive which KB stores.
- **Phase 6 roadmap** (update): Simplify to "Named KB stores with semantic schemas". Remove extended scopes feature.
- **Memory and Learning Model overview** (update): KB stores are explicitly named and passed as parameters, not implicitly scoped.

---

### 6. AgentSpec Simplification + Runtime Channel Type Checking

**What changes:** Start with `AgentSpec` as an opaque value with runtime-only checking. At `spawn` time, the runtime verifies all required parameters are bound. Defer the `AgentSpec[unbound params]` type annotation syntax and compile-time checking.

**Channel type safety without compile-time AgentSpec types:** When AgentSpec is opaque, an orchestration agent that creates channels and passes them to spawned sub-agents cannot know at compile time what record types the sub-agent will send/receive. The solution is **runtime type checking at bind time**: when an agent binds to a channel, it declares the set of record types it expects to send or receive on that channel. The runtime validates message types against these declared types at send time.

This must be at bind time (not inferred from `transition{}` blocks) because:
- A state's `transition{}` block may only match a subset of the channel's message types, leaving other types buffered for a future state to consume
- The full set of allowed types on a channel is the union across all states that might handle messages from it — this is a property of the binding, not any individual state

```dagent
# Binding declares allowed types
bind receive results: [Finding, PartialResult, ErrorReport]
```

If a sender emits a type not declared by the receiver's binding, it's a runtime error with a clear message identifying sender, receiver, channel, expected types, and actual type.

**Impact on HLD sections:**
- **AgentSpec typing and partial application** (simplify): Remove the `AgentSpec[task: Task, results: write channel]` syntax. Keep partial application semantics but make unbound parameter checking runtime-only.
- **DSL examples using typed AgentSpec** (simplify): Replace with untyped `AgentSpec` parameters.
- **Channel binding** (update): `bind` declarations include the set of allowed record types. Runtime validates on send.
- **Phase 1 roadmap Feature 2** (update): Simplify the type system scope.

---

### 7. Defer Parser to Phase 3, Prove Thesis with Python IR

**What changes:** Move the `.dg` parser from Phase 1 to Phase 3. Phases 1-2 use Python IR exclusively. This lets us validate the runtime and execution model before investing in parser development.

**Impact on HLD sections:**
- **Phase 1 roadmap** (update): Remove Feature 8 (parser) from Phase 1.
- **Phase 0 roadmap** (update): Keep formal grammar (0c) and grammar validation (0d) but note they are reference specifications, not immediate implementation targets. Consider moving 0c/0d to Phase 2 or 3.
- **Phase 3 roadmap** (update): Add parser as a Phase 3 deliverable, after multi-agent orchestration proves the model.
- **Milestone descriptions** (update): Phase 1-2 milestones reference Python IR only.
- **ADR-002** (strengthen): Lean harder into the "Python IR first" strategy. The parser is a UX investment, not a correctness requirement.

**Staged grammar:** The formal grammar covers only implemented features at each phase. It grows incrementally as features land, avoiding designing grammar for unproven semantics.

---

### 8. Bootstrapping & CLI Wrapper

**What changes:**
- Add `dagent init` command that creates a minimal `pyproject.toml` with dagent version pin and Python version requirement.
- Clarify that the installed `dagent` CLI is a thin wrapper (like bazelisk for Bazel): it reads the project's `pyproject.toml`, resolves the pinned dagent version via `uv`, and delegates to it.
- Add brief "Getting Started" flow in the Interfaces section.

**Impact on HLD sections:**
- **Interfaces / CLI** (add): `dagent init [project-name]` command. Getting Started flow: install → init → write → run.
- **Bootstrapper** (clarify): Explain the thin wrapper model explicitly. First run auto-installs via `uv`.

---

### 9. Chaos/Fault Injection Testing

**What changes:** Add a testing level or mode for resilience testing of multi-agent systems.

**Impact on HLD sections:**
- **Testing Framework** (add new subsection): Describe fault injection capabilities: agent death mid-execution, channel timeout/close, LLM malformed output, slow agents causing cascade timeouts. Can be a separate test mode (`dagent test --chaos`) or integrated into Level 1 tests via mock directives (`mock fault agent_death on "researcher" after_state "researching"`).

---

### 10. Data Versioning Policy

**What changes:** Define an explicit versioning policy for durable data formats.

**Impact on HLD sections:**
- **Add new subsection under Quality Attributes or Data Model**: Versioning policy for: trace format (version field in trace header, old traces remain readable), KB schemas (version pinning, breaking changes require `dagent kb purge`), IR node classes (additive changes only, new node types don't break old programs).
- Initial policy: "breaking changes require manual migration" — formal migration tooling deferred.

---

### 11. Immutable Records for Zero-Copy Sharing (Share-Nothing)

**What changes:** Records become immutable after being "sealed" (constructed). Immutable records can be shared by reference across agents without violating share-nothing concurrency guarantees — there are no concurrent mutation concerns if no one can mutate.

**Impact on HLD sections:**
- **Record / Type System** (add): Records are immutable after construction. Fields cannot be reassigned after the record is created. This is enforced by the runtime (frozen dataclass or equivalent). To "modify" a record, create a new one with updated fields (copy-with-changes pattern, e.g., `record.with(field=new_value)` or similar syntax).
- **Agent Store (Share-Nothing Model)** (update): The share-nothing model is preserved for `store.*` (each agent's mutable working state is private). But records passed via channels or spawn parameters are immutable and can be shared by reference — no copying overhead. This means passing a large `Finding` record to 10 agents doesn't create 10 copies; they all hold references to the same immutable object.
- **Channel semantics** (update): Records sent through channels are immutable references. No defensive copying needed.
- **KB clarification**: The KB is for **knowledge building** — semantic search, pattern detection, building understanding over time. It is not a general-purpose fact store or shared memory substitute. Immutable record sharing handles the data-passing use case; KB handles the "find relevant information by meaning" use case.

---

### 12. LLM Gateway Queue & Scheduling

**What changes:** Clarify the gateway's internal scheduling model.

**Impact on HLD sections:**
- **LLM Gateway** (expand): The gateway maintains a FIFO queue per provider. Configurable max concurrent requests per provider. Agents' prompt calls enqueue requests; results are delivered to reply channels. Priority lanes (matching fast/default/deep aliases) can be added if needed — fast/classification prompts shouldn't be blocked behind expensive deep analysis calls. Since prompts are now async (Change #1), the gateway is a natural channel-based service: it receives PromptRequest records and emits PromptResult records.

---

### 13. Minor Fixes

**File: HLD.md**

- **Feature numbering gap**: Features jump from 16 to 18. Add feature 17 or renumber. (Appears to be the missing "Operational Memory" feature based on Phase 6 dependencies referencing Feature 17.)
- **MainAgent channel bootstrapping (Example 3, ~line 1377)**: Clarify how the runtime creates and passes channels to the top-level MainAgent. Add a note that the runtime (or CLI) creates the channels declared in the MainAgent's parameter list and wires them before starting the agent.
- **`emit stdout <- alert` (Example 4, ~line 1649)**: Clarify how raw string emits on stdout interact with the parent's `children` channel pattern matching. (The string is wrapped in `Complete(str)` by the runtime, consistent with `return` semantics.)
- **Store snapshot immutability (~line 500-574)**: Note that the `ChildError.store` snapshot is a deep copy frozen at crash time. The runtime enforces immutability by making it a read-only copy (frozen dataclass or similar). The parent cannot mutate it.
- **Duplicate code in Example 4 (lines ~1578-1627)**: The publish + monitor spawn code is duplicated across match cases. This should be refactored in the example (extract to a helper state) to demonstrate better DSL practices, or explicitly noted as a known ergonomic issue that "state templates" (mentioned as future work) would solve.

---

## Execution Strategy

Changes will be applied sequentially, one agent per change point. Each agent reads the current HLD, applies its specific change, and verifies internal consistency of the sections it touched.

## Files to Modify

| File | Nature of Change |
|------|-----------------|
| `architecture/hld/dagent/HLD.md` | All changes above applied to the single HLD document |

## Verification

- Read through the updated HLD end-to-end for internal consistency
- Verify all DSL examples compile conceptually with the new async prompt model
- Verify the roadmap phases are internally consistent (no forward references to deferred features)
- Verify the feature numbering is sequential with no gaps
- Verify KB sections use named stores with parameter passing, not scope-based access
- Verify no `AgentSpec[...]` typed syntax remains
- Verify parser is placed in Phase 3, not Phase 1
