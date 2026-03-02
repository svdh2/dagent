# Knowledge Base & Semantic Retrieval - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable agents to store and semantically search documents, findings, and patterns using a vector database with scoped access, incremental re-indexing, and CLI management tools.

**Problem**: Agents working with large artifacts (design documents, research, codebases) need to find relevant information by meaning, not exact path lookup. Stuffing entire documents into prompt context is wasteful and hits token limits. Operational memory provides exact-key retrieval but cannot answer "what do I know about authentication patterns?"

**Solution**: Deliver a vector database knowledge base (LanceDB) with three initial scopes (run, agent, user), `kb.store_*` / `kb.search_*` DSL syntax, `dagent kb` CLI for indexing and management, and incremental re-indexing for changing data. Deferred scopes (`prompt_run`, `prompt`) for ephemeral and per-prompt knowledge come in a subsequent phase.

**Success Metric**: A research agent can index findings into the KB, and other agents can semantically search those findings to discover relevant information. A user can pre-index documentation via CLI and agents can search it at runtime.

## Context & Motivation

### Background
Operational memory (Phase 3) provides exact-path lookup for structured data. But many agent workflows need semantic retrieval: "find claims related to authentication patterns" or "what did the support bot learn about error 503?" The knowledge base adds this capability, enabling RAG (Retrieval-Augmented Generation) patterns within the Dagent framework.

### User Needs
- Agents need to find relevant information by meaning, not just by exact key
- Research agents need to index and cross-reference findings across sub-agents
- Users need to pre-index documentation and reference material for their agents
- Agents working with large documents need to index content and search for relevant sections rather than stuffing everything into prompts

### Business Goals
- Enable RAG patterns natively in Dagent
- Support cross-run knowledge accumulation (agent and user scopes)
- Provide the storage infrastructure needed by the Reflection System
- Make agents more effective by giving them access to relevant past knowledge

### Parent HLD Context
This feature implements Features 22 and 24 of the [Dagent](../../HLD.md) architecture (Phase 7):
- **HLD Sections**: Memory and Learning Model (Knowledge Base)
- **Architecture Components**: Knowledge Base (LanceDB), Memory Layer
- **Technical Constraints**: LanceDB backend; three initial scopes (run, agent, user); `prompt_run` and `prompt` scopes deferred; incremental re-indexing; configurable chunking

## Objectives & Success Criteria

### Primary Objectives
1. Agents can store text content in the KB with scope-appropriate lifetimes
2. Agents can search the KB semantically and receive relevant results
3. Users can pre-index documents and directories via CLI
4. Changed data can be re-indexed incrementally without duplication
5. Deferred scopes (`prompt_run`, `prompt`) are delivered for ephemeral indexing

### Success Metrics
- Semantic search returns relevant results within top-5 for well-defined queries
- Indexing 1000 document chunks completes in under 30 seconds
- Re-indexing modified files only processes changed content
- `dagent kb` CLI supports index, reindex, watch, and search commands
- Three scopes (run, agent, user) persist and clean up correctly

### Out of Scope
- Custom embedding model training
- Distributed vector database deployment
- Full-text search (KB is semantic/vector search only)

## Target Users

### Primary Users
- **Agent Author**: Uses `kb.store_*` / `kb.search_*` in `.dg` files for semantic retrieval patterns
- **Operator/Developer**: Uses `dagent kb` CLI to pre-index documentation and manage collections
- **Domain Expert (via Agent Designer)**: Benefits from KB-powered agents without direct KB interaction

### User Scale
Single-user, local vector database. Collections sized by project needs (hundreds to tens of thousands of chunks).

## User Stories & Use Cases

### User Story 1: Semantic Search Across Agent Findings
**As an** agent author
**I want to** have sub-agents store findings in the KB and search them semantically
**So that** agents can discover relevant information from other agents' work

**Acceptance Criteria**:
- [ ] `kb.store_run.collection[key] = content` indexes content into the run-scoped KB
- [ ] `kb.search_run.collection("query", limit=N)` returns semantically relevant results
- [ ] Results include the original content and metadata (key, score)
- [ ] Run-scoped KB is discarded on run completion

### User Story 2: Pre-Index Documentation
**As an** operator
**I want to** index a directory of documentation into the user-scoped KB
**So that** all agents can search this documentation at runtime

**Acceptance Criteria**:
- [ ] `dagent kb index ./docs --scope user --collection "product_docs"` indexes all documents
- [ ] Agents can search with `kb.search_user.product_docs("query", limit=N)`
- [ ] User-scoped KB persists across runs
- [ ] Re-indexing updates changed files without duplicating unchanged content

### User Story 3: Index Large Documents for a Single Prompt
**As an** agent author
**I want to** index a large document and search it for relevant sections
**So that** only relevant content enters the prompt context instead of the entire document

**Acceptance Criteria**:
- [ ] `kb.store_prompt_run.collection = content` indexes for a single prompt call
- [ ] `kb.search_prompt_run.collection("query", limit=N)` returns relevant sections
- [ ] `prompt_run` KB entries are discarded after the prompt completes

### User Story 4: Accumulate Patterns Across Runs
**As an** agent author
**I want to** store patterns in agent-scoped KB that persist across runs
**So that** the agent can learn from past experience

**Acceptance Criteria**:
- [ ] `kb.store_agent.collection[key] = content` persists across runs
- [ ] `kb.search_agent.collection("query", limit=N)` retrieves past patterns
- [ ] Agent-scoped KB is specific to the agent type

### User Story 5: Manage KB via CLI
**As an** operator
**I want to** manage the knowledge base from the command line
**So that** I can index, reindex, watch, and search without running an agent

**Acceptance Criteria**:
- [ ] `dagent kb index <path> --scope <scope> --collection <name>` indexes files
- [ ] `dagent kb reindex --scope <scope> --collection <name>` re-indexes changed files
- [ ] `dagent kb watch <path> --scope <scope> --collection <name>` auto re-indexes on changes
- [ ] Chunking options are available: `--chunking=function` for code, default for text

### Use Case 1: Research Agent with KB-Powered Cross-Search
**Primary Actor**: Agent author
**Preconditions**: Research team agent with multiple sub-agents
**Main Flow**:
1. Researcher sub-agents index their findings: `kb.store_run.claims[subtopic] = claim`
2. Other researchers search for related findings: `kb.search_run.claims("authentication patterns", limit=10)`
3. Synthesizer searches all claims to build a comprehensive report
4. Agent stores high-quality patterns in agent scope: `kb.store_agent.review_patterns[file_path] = analysis`

**Postconditions**: Run-scoped KB discarded; agent-scoped patterns persist for future runs

## Functional Requirements

### Must Have (P0)
- FR1: **LanceDB Integration** -- Local vector database backend. Configurable in `dagent.toml` (`[knowledge_base]` section).
- FR2: **Three Initial Scopes** -- `run` (single run, discarded on completion), `agent` (permanent, per agent type), `user` (permanent, per user).
- FR3: **Store API** -- `kb.store_<scope>.collection[key] = content` in `.dg` files. Content is chunked, embedded, and indexed.
- FR4: **Search API** -- `kb.search_<scope>.collection("query", limit=N)` returns a list of relevant results with content and scores.
- FR5: **Incremental Re-Indexing** -- Storing with the same key replaces existing chunks for that key. No duplication.
- FR6: **CLI: dagent kb index** -- Index a file or directory into a collection with scope and chunking options.
- FR7: **CLI: dagent kb reindex** -- Re-index only modified files in a collection.
- FR8: **Configurable Chunking** -- Default text chunking (configurable `chunk_size` and `chunk_overlap`). Code chunking (`--chunking=function`).
- FR9: **Embedding Model** -- Configurable embedding model in `dagent.toml`. Default model provided.

### Should Have (P1)
- FR10: **Deferred Scopes** -- `prompt_run` (ephemeral, single prompt call) and `prompt` (persistent across invocations of the same prompt). These are the KB Extended Scopes from HLD Phase 7.
- FR11: **CLI: dagent kb watch** -- Auto re-index on file changes in a directory.
- FR12: **CLI: dagent kb search** -- Search a collection from the command line for testing and debugging.
- FR13: **Scope Lifecycle** -- `run` scope auto-discarded. `agent` and `user` managed via TTL and `dagent kb prune`.
- FR14: **Studio KB Browser** -- Browse collections, run semantic searches, inspect chunks in Studio's Data Store Browser.

### Nice to Have (P2)
- FR15: **Multiple Vector DB Backends** -- Support for alternative backends beyond LanceDB.
- FR16: **Custom Embedding Functions** -- Allow users to provide custom embedding functions.

## Non-Functional Requirements

### Performance
- Indexing 1000 chunks: < 30 seconds
- Semantic search: < 500ms for collections up to 100,000 chunks
- Embedding generation: bounded by the embedding model speed

### Security & Privacy
- KB data is stored locally
- User-scoped KB may contain indexed documentation -- access is local only

### Usability
- KB syntax in `.dg` files reads naturally: `kb.search_user.product_docs("issue tracker API", limit=5)`
- CLI commands mirror the DSL syntax for consistency
- Results include content and relevance scores

### Reliability
- Re-indexing is idempotent -- running it twice produces the same result
- Scope cleanup (run, prompt_run) is automatic and reliable

## User Interface & Experience

### Key Screens/Views
1. **CLI**: `dagent kb` commands with progress output
2. **Studio Data Store Browser**: KB collections, search interface, chunk inspector

### User Flows
1. **Pre-index**: `dagent kb index ./docs --scope user --collection "docs"` -> Agents search at runtime
2. **Agent use**: Write `kb.store/search` in `.dg` file -> Run agent -> KB populated and queried
3. **Browse**: Studio Data Store Browser -> Select KB collection -> Run search -> View chunks

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Core Language](../core-language-single-agent/PRD.md) (DSL integration), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (operational memory infrastructure, run scope semantics)
- **Enables**: [Reflection System](../reflection-system/PRD.md) (stores reflections with embedding vectors for similarity search)
- **Integrations**: LanceDB (vector database), embedding model (configurable)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, agent authors
- **Data**: None required (agents and CLI provide data)
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] `kb.store_run` and `kb.search_run` work within a multi-agent run
- [ ] `kb.store_agent` persists across multiple runs of the same agent
- [ ] `kb.store_user` is accessible by all agents for the same user
- [ ] `dagent kb index` indexes a directory of markdown files
- [ ] `dagent kb reindex` only processes changed files
- [ ] Search returns relevant results (validated with known-answer queries)
- [ ] Re-indexing with same key replaces, not duplicates
- [ ] Run-scoped KB is discarded after run completion

### Test Scenarios
1. Index 10 markdown files, search for a known concept, verify it appears in results
2. Store 5 claims from different sub-agents, search semantically, verify cross-agent discovery
3. Re-index a modified file, verify old chunks are replaced
4. Verify run-scoped KB is empty after run completion
5. Verify agent-scoped KB persists across two separate runs
6. Index a large file, search with `prompt_run` scope, verify relevant sections returned

### Launch Criteria
- Semantic search returns relevant results for well-defined queries
- Incremental re-indexing works correctly
- All three initial scopes have correct lifetimes

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: LanceDB integration, 3 initial scopes, store/search API, CLI, incremental re-indexing
- **Phase 2 (This PRD)**: Deferred scopes (`prompt_run`, `prompt`)

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Agent authors building RAG-pattern agents

### Launch Blockers
- LanceDB must work reliably for local storage
- Semantic search must return reasonable results
- Scope lifecycle must be correct

## Open Questions

- [ ] Default embedding model choice (local vs. API-based)
- [ ] Optimal default chunk size and overlap for agent use cases
- [ ] Whether KB should support metadata filtering in addition to semantic search
- [ ] Storage format versioning for LanceDB data

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Semantic search quality is poor for domain-specific content | High | Medium | Allow configurable embedding models; provide chunking guidance |
| LanceDB has stability issues or API changes | Medium | Low | Abstract behind an interface; keep backend swappable |
| Embedding model latency makes indexing slow | Medium | Medium | Use local embedding models by default; allow API-based for quality |
| KB storage grows large for user scope with many indexed documents | Medium | Medium | TTL, pruning, and storage limits via configuration |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (operational memory), [Reflection System](../reflection-system/PRD.md) (uses KB for storage)
- **HLD Sections**: Memory and Learning Model (Knowledge Base)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/knowledge-base/PRD.md`
3. Place the design at: `architecture/in_development/dagent/knowledge-base/DESIGN.md`
4. The design will detail LanceDB integration, embedding model selection, chunking strategies, scope implementation, and CLI command architecture
