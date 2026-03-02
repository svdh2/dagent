# MicroVM Isolation (Advanced Security) - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Enable individual `@python def` blocks to run in isolated microVMs (Firecracker or Docker) with configurable network, filesystem, and timeout restrictions, allowing agents to safely execute untrusted code.

**Problem**: Security v1 (Phase 4) provides allow/deny lists for tools, but all Python code runs in the host process. Agents that process untrusted input, run untrusted code, or have broad tool access cannot be safely deployed without stronger isolation. A malicious or buggy `@python def` can access anything the host process can.

**Solution**: Deliver per-function microVM isolation using Firecracker or Docker backends. Each `@python def` can declare an isolation profile (sandboxed, restricted, open) that determines its network access, filesystem access, and timeout. Isolation is opt-in per function, off by default for local development.

**Success Metric**: A `@python def` marked with `isolation = "sandboxed"` runs in a microVM with no network access and a read-only filesystem. The function produces correct results, and attempts to access the network or write files are blocked.

## Context & Motivation

### Background
Security v1 (Phase 4) provides coarse-grained tool restrictions via allow/deny lists in `dagent.toml`. This is sufficient for local development and trusted deployment. But for production environments processing untrusted input -- analyzing user-submitted code, fetching arbitrary URLs, running LLM-generated Python -- stronger isolation is needed. A `@python def` that analyzes untrusted code should not be able to access the network or modify files.

### User Needs
- Operators need to run untrusted code safely in production environments
- Agent authors need fine-grained control over what individual Python functions can access
- Security teams need verifiable isolation boundaries for compliance
- Developers need isolation that does not complicate the development workflow

### Business Goals
- Enable production deployment of agents that process untrusted input
- Provide defense-in-depth beyond allow/deny lists
- Support compliance requirements for code isolation
- Keep local development frictionless (isolation is opt-in)

### Parent HLD Context
This feature implements Phase 9 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Quality Attributes (Security -- Isolation via MicroVMs)
- **Architecture Components**: Python Interop Layer (isolation support)
- **Technical Constraints**: Firecracker or Docker backends; per-function isolation profiles; opt-in per function; off by default; configurable in `dagent.toml`

## Objectives & Success Criteria

### Primary Objectives
1. Individual `@python def` blocks can declare an isolation profile
2. Isolation profiles control network, filesystem, and timeout restrictions
3. Firecracker and Docker backends are both supported
4. Isolation is opt-in per function, off by default
5. Isolated functions produce correct results with the same interface as non-isolated ones

### Success Metrics
- Sandboxed function: no network access, read-only filesystem, 30-second timeout -- all enforced
- Restricted function: allow-listed network, workspace-only filesystem, 120-second timeout -- all enforced
- Open function: full network, full filesystem, 600-second timeout
- Function results are identical whether run isolated or in-process (for the same inputs)
- Isolation adds < 2 seconds of startup overhead per invocation

### Out of Scope
- Isolating the entire Dagent runtime (only `@python def` blocks)
- GPU passthrough for isolated functions
- Custom microVM images (use standard Python images)
- Persistent state across isolated invocations

## Target Users

### Primary Users
- **Operator (Security-Focused)**: Deploys agents with isolation profiles configured for the deployment environment. Needs verifiable isolation boundaries.
- **Agent Author**: Declares `@python(isolation = "sandboxed")` on functions that process untrusted input. Needs the same function interface regardless of isolation.

### User Scale
Production deployments with security requirements. Isolation overhead is per-function-call.

## User Stories & Use Cases

### User Story 1: Run Untrusted Code Safely
**As an** agent author
**I want to** analyze untrusted code in a sandboxed environment
**So that** malicious code cannot access the network or filesystem

**Acceptance Criteria**:
- [ ] `@python(isolation = "sandboxed") def analyze(code: str) -> Result:` runs in a microVM
- [ ] The microVM has no network access and read-only filesystem
- [ ] The function's return value is available in the Dagent runtime as a normal value
- [ ] Attempts to access the network or write files produce clear errors

### User Story 2: Fetch External Data with Restrictions
**As an** agent author
**I want to** fetch data from specific URLs in a restricted environment
**So that** the function can only access approved external services

**Acceptance Criteria**:
- [ ] `@python(isolation = "restricted") def fetch(url: str) -> str:` runs in a microVM
- [ ] Network access is limited to the allow-list defined in the isolation profile
- [ ] Filesystem access is limited to the workspace directory
- [ ] Timeout is enforced

### User Story 3: Configure Isolation per Deployment
**As an** operator
**I want to** configure isolation profiles in `dagent.toml` without modifying agent code
**So that** the same agent can run with or without isolation depending on the environment

**Acceptance Criteria**:
- [ ] `[security.isolation]` in `dagent.toml` configures: `enabled`, `backend` (firecracker/docker/none), profiles
- [ ] Profiles define: `network`, `filesystem`, `timeout`
- [ ] When `enabled = false`, all functions run in-process (local dev default)
- [ ] When `enabled = true`, functions with isolation declarations use the configured backend

### Use Case 1: Code Analysis Pipeline
**Primary Actor**: Agent author
**Preconditions**: Agent receives user-submitted code for analysis
**Main Flow**:
1. Agent receives code string from user input
2. Calls `analyze_code(code)` with `isolation = "sandboxed"`
3. Runtime spins up a microVM with no network and read-only filesystem
4. Python function executes in the microVM
5. Result is serialized and returned to the Dagent runtime
6. Agent uses the result in its next prompt

**Postconditions**: Analysis result available; untrusted code never had network or filesystem access

## Functional Requirements

### Must Have (P0)
- FR1: **Per-Function Isolation Declaration** -- `@python(isolation = "profile_name") def func(...):` syntax in `.dg` files.
- FR2: **Isolation Profiles** -- Named profiles in `dagent.toml` with `network` (none/allow-list/full), `filesystem` (read-only/workspace-only/full), `timeout` settings.
- FR3: **Default Profiles** -- Three built-in profiles: `sandboxed` (no network, read-only, 30s), `restricted` (allow-list network, workspace-only, 120s), `open` (full, full, 600s).
- FR4: **Firecracker Backend** -- Launch microVMs via Firecracker for strong isolation.
- FR5: **Docker Backend** -- Launch containers via Docker as an alternative with weaker but more accessible isolation.
- FR6: **Backend Configuration** -- `[security.isolation] backend = "firecracker" | "docker" | "none"` in `dagent.toml`.
- FR7: **Opt-In Isolation** -- `[security.isolation] enabled = false` by default. Functions without isolation declarations always run in-process.
- FR8: **Value Serialization** -- Function arguments and return values serialized/deserialized across the isolation boundary. Dagent values (records, enums, lists, primitives) must round-trip correctly.
- FR9: **Error Propagation** -- Exceptions in isolated functions propagate to the Dagent runtime as normal errors (catchable via `try/recover`).

### Should Have (P1)
- FR10: **Dependency Installation** -- Isolated environments install Python dependencies from the project's `pyproject.toml`.
- FR11: **Image Caching** -- MicroVM/container images cached to reduce startup overhead on repeated invocations.
- FR12: **Logging** -- Stdout/stderr from isolated functions available in the trace.

### Nice to Have (P2)
- FR13: **Warm Pool** -- Pre-warmed microVMs/containers to reduce startup latency.
- FR14: **Resource Limits** -- CPU and memory limits per isolation profile.

## Non-Functional Requirements

### Performance
- Isolation startup overhead: < 2 seconds (with caching), < 10 seconds (cold start)
- Value serialization overhead: negligible for typical payloads (< 1MB)
- Warm pool (if implemented) reduces startup to < 500ms

### Security
- Sandboxed profile: verified no network access, no filesystem writes
- Network allow-lists: DNS resolution restricted to allowed domains
- Filesystem restrictions: bind mounts with appropriate permissions
- Timeout enforcement: hard kill after timeout

### Usability
- Same function interface whether isolated or not
- Clear error messages when isolation blocks an operation
- Local development works without isolation (enabled = false)

### Reliability
- Isolated function crash does not crash the Dagent runtime
- Timeout enforcement is reliable (hard kill, not cooperative)
- Serialization failures produce clear errors

## User Interface & Experience

### Key Screens/Views
1. **dagent.toml**: Isolation configuration section
2. **Trace**: Isolated function calls marked with profile and overhead in trace events
3. **Studio Prompt Inspector**: Shows isolation metadata for `@python def` calls (if Studio available)

### User Flows
1. **Development**: Write `@python def` without isolation -> Test locally -> Add `isolation = "sandboxed"` for production
2. **Deployment**: Set `[security.isolation] enabled = true` and `backend = "docker"` in production `dagent.toml`
3. **Debugging**: Check trace for isolation-related errors -> Adjust profile or function

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Core Language](../core-language-single-agent/PRD.md) (Python interop layer), [Reliability & Crash Recovery](../reliability-crash-recovery/PRD.md) (Security v1 allow/deny lists)
- **Enables**: Safe production deployment for untrusted code scenarios
- **Integrations**: Firecracker (microVM runtime), Docker (container runtime)

### Business Dependencies
- **Stakeholders**: Security teams, operators, framework creator
- **Data**: None required
- **Legal/Compliance**: May help meet compliance requirements for code isolation

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Sandboxed function cannot access the network (verified by attempting HTTP request)
- [ ] Sandboxed function cannot write to the filesystem (verified by attempting file write)
- [ ] Restricted function can only access allow-listed URLs
- [ ] Timeout enforcement kills the function after the configured duration
- [ ] Function return values round-trip correctly across the isolation boundary
- [ ] Errors in isolated functions are catchable via `try/recover`
- [ ] `enabled = false` runs all functions in-process without overhead
- [ ] Docker and Firecracker backends both pass all tests

### Test Scenarios
1. Sandboxed function: attempt network access, verify blocked
2. Sandboxed function: attempt file write, verify blocked
3. Restricted function: access allowed URL, verify success; access denied URL, verify blocked
4. Timeout: function runs for 60 seconds in sandboxed profile (30s timeout), verify killed
5. Value round-trip: pass a record with nested lists and enums, verify correct return
6. Error propagation: function raises ValueError, verify catchable in Dagent
7. Disabled isolation: function with isolation declaration runs in-process when `enabled = false`

### Launch Criteria
- Both Docker and Firecracker backends functional
- Sandboxed profile verifiably blocks network and filesystem
- Value serialization handles all Dagent types
- Startup overhead < 2 seconds with caching

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: Docker backend (more accessible), all three profiles, value serialization
- **Phase 2 (Enhancement)**: Firecracker backend (stronger isolation), warm pool, resource limits

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Operators deploying agents that process untrusted input

### Launch Blockers
- Docker backend must enforce all profile restrictions
- Value serialization must handle all Dagent types
- Timeout enforcement must be reliable

## Open Questions

- [ ] Whether to support custom isolation profiles beyond the three defaults
- [ ] How to handle Python libraries that require network access during import (e.g., model downloads)
- [ ] Whether isolated functions should have access to the agent's memory/KB
- [ ] Exact serialization format for cross-boundary value passing (JSON? pickle? custom?)

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Firecracker requires root/KVM access, limiting deployment environments | Medium | High | Docker as the primary backend; Firecracker as optional for stronger isolation |
| Value serialization breaks for complex nested types | Medium | Medium | Thorough testing; restrict to JSON-serializable types; clear error messages |
| Startup overhead makes isolation impractical for frequently-called functions | Medium | Medium | Image caching; warm pool; document when to use isolation vs. allow/deny lists |
| Docker isolation is weaker than expected (container escapes) | Medium | Low | Document as defense-in-depth, not absolute isolation; Firecracker for high-security needs |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Core Language](../core-language-single-agent/PRD.md) (Python interop), [Reliability & Crash Recovery](../reliability-crash-recovery/PRD.md) (Security v1)
- **HLD Sections**: Quality Attributes (Security -- Isolation via MicroVMs)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/microvm-isolation/PRD.md`
3. Place the design at: `architecture/in_development/dagent/microvm-isolation/DESIGN.md`
4. The design will detail the Docker/Firecracker integration, value serialization protocol, profile enforcement mechanics, and image caching strategy
