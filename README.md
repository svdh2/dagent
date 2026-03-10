# Dagent

**Stop letting your LLM fumble through control flow it doesn't need to figure out.**

Dagent is a domain-specific language for building AI agents where the control flow is deterministic and inspectable, and LLM calls are reserved for what they're actually good at: planning, generating, and analyzing.

## The Problem

Today's agent frameworks hand the LLM the steering wheel for *everything* -- including orchestration logic the developer already knows. The result:

- **Wasted tokens and latency** on the LLM "figuring out" what to do next, when the workflow is already defined in your head
- **Opaque debugging** -- when a model-driven agent does something unexpected, there's nothing to read; the LLM just *decided*
- **Fragile multi-agent coordination** -- anything beyond simple map-reduce is painful to write and unreliable to run
- **Tool-use fumbling** -- LLMs perform well with their built-in tools but stumble with unfamiliar ones, producing invalid calls and needing retries

## The Dagent Approach

Dagent inverts the model: **you** write the control flow, state machines, and inter-agent communication in a purpose-built language. The LLM only gets called where it genuinely adds value -- generating structured output from unstructured data.

```dagent
agent code_reviewer(repo: str, branch: str) -> Review:
  state start(repo: str, branch: str):
    diff = dtools.git_diff(branch)
    -> analyze(diff)

  state analyze(diff: Diff):
    prompt(name="analyze_diff"):
      system: You are an expert code reviewer.
      user:
        Review this code diff. Identify concerns,
        suggest improvements, and provide a verdict.

        {diff}
      output: Review
      transition {
        Review as review -> done(review),
        PromptError as e -> done(fallback_review(e))
      }

  state done(review: Review):
    return review
```

Every state, transition, and branching decision is explicit in the `.dg` file. When something goes wrong, you can point to the exact state, the exact prompt, and the exact transition that fired.

## Why Dagent

- **Deterministic control flow** -- branching, looping, sequencing, and error handling are expressed in code, not in natural language prompts
- **State machines as a first-class concept** -- agents move through named states with typed data, making multi-step behaviors inspectable and debuggable
- **Typed inter-agent communication** -- agents communicate through typed channels with pattern-matched transitions, enabling coordination patterns far beyond map-reduce
- **Dynamic orchestration** -- spawn sub-agents at runtime, pass agent specs through channels, and adapt coordination topology on the fly
- **Python when you need it** -- `@python def` blocks let you drop into Python for anything the DSL doesn't cover, with full type checking at the boundary
- **Lower cognitive overhead** -- the DSL reads like structured pseudocode, not a framework wrapped in a general-purpose language

## What It Looks Like

A Dagent project is a set of `.dg` files with a standard `pyproject.toml`:

```
my_agent_project/
  pyproject.toml          # Dagent version + Python dependencies
  research_team.dg        # Top-level agent
  agents/
    researcher.dg
    debater.dg
    synthesizer.dg
  shared/
    types.dg              # Shared records and enums
```

Agents are state machines. They spawn sub-agents, communicate through typed channels, and coordinate using pattern-matched transitions. Standard library agents provide reusable orchestration patterns (`map_reduce`, `pipeline`, `fan_out`) -- composed from the same primitives you use directly.

## Status

Dagent is in early development (Phase 0 -- IR and grammar definition). The language design is documented in the [High-Level Design](architecture/hld/dagent/HLD.md).

## Getting Started

```bash
# Install (once published)
uv tool install dagent

# Run an agent
dagent run my_agent.dg
```

## Development

All commands run inside the dev container via the `./ci` script:

```bash
./ci check    # Lint + type check
./ci test     # Run tests
./ci fmt      # Auto-format code
./ci shell    # Interactive shell
```
