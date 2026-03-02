# Testing Framework - Product Requirements Document

_Part of the [Dagent](../../HLD.md) system._

## Executive Summary

**One-sentence description**: Deliver a built-in testing framework that enables users to verify agent behavior at three levels -- deterministic tests (no LLM), prompt unit tests (mock LLM), and evaluation tests (real LLM with quality assertions) -- with full mock support for prompts, channels, and memory.

**Problem**: Agent behavior is inherently nondeterministic because LLM responses vary. Without a testing framework, there is no way to verify that an agent's control flow logic is correct, that prompts are constructed properly, or that output quality meets standards. Teams cannot gate CI merges on agent quality.

**Solution**: Deliver `.test.dg` files with three test levels: Level 1 (deterministic, mocked prompts), Level 2 (prompt unit tests with `capture_prompt`), and Level 3 (evaluation tests with real LLM and LLM-as-judge). Provide mock infrastructure for prompts, channels, and memory. Integrate with Studio's Testing Panel and the Agent Designer's test generation.

**Success Metric**: All three test levels work. A CI pipeline can gate merges on `dagent test` results. The Agent Designer generates Level 1 and Level 2 tests alongside agent code.

## Context & Motivation

### Background
Dagent's deterministic control flow is one of its key value propositions. But without testing, there is no way to verify that determinism works correctly. The testing framework validates that state machines transition correctly, that prompts are constructed with the right data, and that LLM output quality meets expectations. The three-level approach addresses the fundamental challenge: LLM nondeterminism.

### User Needs
- Agent authors need to verify that control flow logic (state transitions, branching, loops) works correctly
- Agent authors need to verify that prompts contain the right interpolated data and output schemas
- Teams need CI-gatable quality checks for agent behavior
- Domain experts (via Agent Designer) need tests generated automatically alongside their agents

### Business Goals
- Confidence in agent correctness before deployment
- CI integration for quality gating
- Agent Designer produces tested agents, increasing trust
- Testing infrastructure supports the reflection system's evaluation of improvement

### Parent HLD Context
This feature implements Phase 6 of the [Dagent](../../HLD.md) architecture:
- **HLD Sections**: Testing Framework (full section under Observability, Debugging, and Development Environment)
- **Architecture Components**: Testing Framework (test runner, mock system, assertions), Agent Designer Test Generation, Studio Testing Panel
- **Technical Constraints**: `.test.dg` files alongside agent files; `dagent test` CLI; three test levels; mock system for prompts, channels, memory; `capture_prompt` for prompt inspection

## Objectives & Success Criteria

### Primary Objectives
1. Users can write Level 1 deterministic tests that verify control flow without any LLM calls
2. Users can write Level 2 prompt unit tests that inspect prompt construction and output parsing
3. Users can write Level 3 evaluation tests that use real LLM calls with quality assertions
4. The Agent Designer generates Level 1 and Level 2 tests alongside agent code
5. Studio provides a Testing Panel with visual results and coverage view

### Success Metrics
- Level 1 tests execute in < 1 second (no LLM calls)
- Level 2 tests with `capture_prompt` verify prompt contents without LLM calls
- Level 3 eval tests use LLM-as-judge pattern with configurable cost limits
- `dagent test` exits with appropriate status codes for CI integration
- Agent Designer generates at least happy-path and key edge-case tests
- Coverage view shows which states, transitions, and prompts are tested

### Out of Scope
- Performance testing / load testing
- Distributed test execution
- Visual test editor (part of Studio Maturity)

## Target Users

### Primary Users
- **Agent Author**: Writes tests alongside agent code. Uses all three levels based on confidence needs.
- **Domain Expert (via Designer)**: Receives auto-generated tests. Reviews test descriptions in plain language.
- **CI/CD Pipeline**: Runs `dagent test` as a gate check.

### User Scale
Individual developers and small teams. CI integration for automated checks.

## User Stories & Use Cases

### User Story 1: Verify Control Flow Logic
**As an** agent author
**I want to** write deterministic tests with mocked LLM responses
**So that** I can verify my agent's state transitions, branching, and looping are correct

**Acceptance Criteria**:
- [ ] `test "name":` blocks define deterministic tests
- [ ] `mock prompts:` replaces LLM calls with controlled responses
- [ ] `mock channel name:` provides predetermined channel inputs
- [ ] `mock function_name -> value` replaces `@python def` calls
- [ ] `assert_state_visited`, `assert_state_sequence`, `assert_emitted`, `assert_memory_stored` work
- [ ] Tests run without any LLM calls (complete isolation)

### User Story 2: Verify Prompt Construction
**As an** agent author
**I want to** inspect the exact prompt sent to the LLM
**So that** I can verify interpolation, schema injection, and context are correct

**Acceptance Criteria**:
- [ ] `capture_prompt agent(args)` captures the prompt without calling the LLM
- [ ] Captured prompt includes: instructions text, output type, reflection injections count
- [ ] I can assert on captured prompt contents (e.g., `assert "text" in captured.instructions`)
- [ ] I can then provide a controlled response and verify the full agent flow

### User Story 3: Evaluate Output Quality
**As an** agent author
**I want to** run evaluation tests with real LLM calls and quality assertions
**So that** I can verify output quality meets standards

**Acceptance Criteria**:
- [ ] `eval "name":` blocks define evaluation tests
- [ ] Eval tests invoke real LLM calls (expensive, run less frequently)
- [ ] LLM-as-judge pattern: use a prompt to evaluate output quality
- [ ] `runs=N` parameter runs the same test N times for consistency checking
- [ ] Cost limits abort the eval suite if cumulative cost exceeds a threshold

### User Story 4: Get Tests with My Generated Agent
**As a** domain expert using the Agent Designer
**I want to** receive tests alongside my generated agent
**So that** I can have confidence the agent works correctly

**Acceptance Criteria**:
- [ ] Agent Designer generates Level 1 tests for happy path and key edge cases
- [ ] Agent Designer generates Level 2 tests for prompt construction
- [ ] Test descriptions are in plain language (e.g., "Test: escalation happens after 3 failed diagnosis attempts")
- [ ] Tests compile and pass for the generated agent

### User Story 5: View Test Results in Studio
**As a** developer
**I want to** see test results visually in Studio
**So that** I can quickly identify failures and understand coverage

**Acceptance Criteria**:
- [ ] Test explorer lists all test files and test cases
- [ ] Run individual tests, files, or full suite from Studio
- [ ] Green/red indicators per test with failure details
- [ ] Click a failed test to see the trace
- [ ] Coverage view shows which states, transitions, and prompts are tested

### Use Case 1: CI Gating for Agent Quality
**Primary Actor**: CI pipeline
**Preconditions**: Agent project with `.test.dg` files
**Main Flow**:
1. CI runs `dagent test` (Level 1 and Level 2 by default)
2. All deterministic tests execute with mocked LLM
3. All prompt unit tests verify prompt construction
4. `dagent test` exits with 0 (all pass) or 1 (failures)
5. CI gates merge based on exit code

**Postconditions**: Merge is allowed only if all tests pass
**Alternative Flows**:
- Level 3 eval tests run separately with `dagent test --eval` (cost-controlled)

## Functional Requirements

### Must Have (P0)
- FR1: **Test File Convention** -- `.test.dg` files alongside agent files. `dagent test` discovers and runs all tests. `dagent test file.test.dg` runs specific file. `dagent test --filter "name"` filters by test name.
- FR2: **Level 1: Deterministic Tests** -- `test "name":` blocks. `mock prompts:` for controlled LLM responses (keyed by prompt name/label). `mock channel name:` for predetermined channel inputs. `mock function_name -> value` for `@python def` stubs. `run agent(args)` executes with mocks.
- FR3: **Level 2: Prompt Unit Tests** -- `capture_prompt agent(args)` captures prompt without LLM call. Returns object with `instructions`, `output_type`, `reflection_injections`. Can be combined with mocked execution.
- FR4: **Level 3: Evaluation Tests** -- `eval "name":` blocks. Real LLM calls. LLM-as-judge via `prompt:` within the test. `runs=N` for multi-run evaluation. Cost limit via `eval_cost_limit` in `dagent.toml`.
- FR5: **Assertions** -- `assert expression`, `assert expression, "message"`. State: `assert_state_visited`, `assert_state_not_visited`, `assert_state_sequence`. Channel: `assert_emitted channel_name`, `assert_emitted channel_name, count=N`. Memory: `assert_memory_stored "scope.path"`. Prompt: assertions on captured prompt fields.
- FR6: **Mock Memory** -- `mock shared.load_run.path = value` for providing controlled memory contents to agents under test.
- FR7: **CLI Test Runner** -- `dagent test` runs all Level 1 and Level 2 tests. Returns appropriate exit codes. Output shows pass/fail per test with failure details.
- FR8: **Agent Designer Test Generation** -- Designer generates Level 1 tests for happy path and edge cases alongside generated agents. Includes mock definitions for `@python def` stubs.

### Should Have (P1)
- FR9: **Studio Testing Panel** -- Test explorer, run controls, visual results, click-to-trace for failures, coverage view.
- FR10: **Eval Test Controls** -- `dagent test --eval` runs evaluation tests separately. `eval_parallel = false` by default. `eval_cost_limit` in `dagent.toml` aborts if cost exceeded.
- FR11: **Coverage View** -- Which states, transitions, and prompts are exercised by the test suite. Which are untested. Visible in Studio.

### Nice to Have (P2)
- FR12: **Level 2 Test Generation by Designer** -- Designer generates prompt unit tests with `capture_prompt` assertions.
- FR13: **Test Watching** -- `dagent test --watch` re-runs tests on file changes.

## Non-Functional Requirements

### Performance
- Level 1 tests execute in < 1 second per test (no LLM calls)
- Level 2 tests with `capture_prompt` execute in < 2 seconds per test
- Test discovery for a project with 50 test files completes in < 5 seconds

### Security & Privacy
- Eval tests call real LLMs -- cost limits prevent runaway spending
- Mock infrastructure does not affect production agent execution

### Usability
- Test descriptions in plain language for domain expert review
- Failure messages show expected vs. actual with source context
- Coverage view makes untested code immediately visible

### Reliability
- Test runner handles test failures gracefully (one test failure does not abort the suite)
- Cost limit enforcement is strict (abort immediately when exceeded)

## User Interface & Experience

### Key Screens/Views
1. **CLI Test Output**: Pass/fail per test, failure details, summary
2. **Studio Test Explorer**: Tree of test files and cases, run controls
3. **Studio Test Results**: Green/red indicators, failure details, click-to-trace
4. **Studio Coverage View**: States, transitions, and prompts colored by test coverage

### User Flows
1. **Write and run tests**: Write `.test.dg` -> `dagent test` -> Review results
2. **CI integration**: Push code -> CI runs `dagent test` -> Gate merge
3. **Designer tests**: Create agent with Designer -> Tests generated -> Run from Studio
4. **Debug failure**: Studio test explorer -> Run test -> See failure -> Click to view trace

## Dependencies

### Technical Dependencies (from HLD)
- **Depends on**: [Core Language](../core-language-single-agent/PRD.md), [Stateful Agents](../stateful-agents/PRD.md), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (for channel and memory mocking)
- **Enables**: Confidence in agent correctness for all users
- **Integrations**: [Agent Designer v1](../agent-designer-v1/PRD.md) (generates tests), [Studio v1](../studio-v1/PRD.md) (Testing Panel)

### Business Dependencies
- **Stakeholders**: Framework creator/architect, agent authors, CI/CD pipelines
- **Data**: None required
- **Legal/Compliance**: None

## Success Criteria & Testing

### Acceptance Criteria
- [ ] Level 1 test: Support Bot escalation test (HLD example) passes with mocked prompts
- [ ] Level 1 test: Support Bot resolution test passes
- [ ] Level 2 test: Researcher prompt test verifies interpolation
- [ ] Level 3 test: Research team eval test runs with real LLM and quality assertions
- [ ] `dagent test` returns correct exit codes for CI
- [ ] Agent Designer generates compiling, passing tests alongside generated agents
- [ ] Studio Testing Panel shows results with green/red indicators
- [ ] Coverage view correctly identifies untested states

### Test Scenarios
1. Run Level 1 test with 3 mocked prompts and 3 channel inputs -- verify state sequence
2. Run Level 2 test with `capture_prompt` -- verify prompt contains expected interpolations
3. Run Level 3 eval with `runs=2` -- verify both runs complete within cost limit
4. Run a test suite with 1 passing and 1 failing test -- verify correct exit code and output
5. Generate tests with Agent Designer -- verify they compile and pass

### Launch Criteria
- All three test levels functional
- CI integration works (exit codes, output format)
- Agent Designer generates passing tests

## Rollout Plan

### Phasing
- **Phase 1 (This PRD)**: All three test levels, mock system, assertions, CLI runner, Designer test generation, Studio Testing Panel
- **Phase 2 (Later)**: Advanced coverage analysis, test watching, visual test editing

### Target Audience
- **Alpha**: Framework creator/team
- **Beta**: Agent authors and teams with CI pipelines

### Launch Blockers
- Mock system must correctly isolate tests from real LLM/channel/memory
- CLI test runner must return correct exit codes
- Designer must generate compiling tests

## Open Questions

- [ ] How to mock `@python def` calls that have complex return types
- [ ] Whether Level 3 tests should have a built-in retry mechanism for flaky LLM output
- [ ] How to handle test ordering when tests have side effects on memory

## Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Mock system does not cover all interaction patterns | Medium | Medium | Start with documented patterns (prompts, channels, memory); expand based on feedback |
| Level 3 eval tests are too flaky due to LLM nondeterminism | Medium | High | Use statistical assertions; run multiple times; focus on structural not content quality |
| Test generation by Designer produces low-quality tests | Medium | Medium | Focus on structural tests (state sequences); improve with feedback |
| Coverage calculation is inaccurate for dynamic agents | Low | Medium | Start with static analysis of states/transitions; refine later |

## References

- **Parent HLD**: [Dagent HLD](../../HLD.md)
- **Related PRDs**: [Agent Designer v1](../agent-designer-v1/PRD.md) (generates tests), [Studio v1](../studio-v1/PRD.md) (Testing Panel), [Multi-Agent Orchestration](../multi-agent-orchestration/PRD.md) (channel/memory mocking)
- **HLD Sections**: Testing Framework (full section)

## Revision History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-02 | HLD Splitter Agent | Initial PRD created from HLD split |

---

## Next Steps

Once this PRD is approved:
1. Create detailed feature design using `/design` skill
2. Reference this PRD as input: `architecture/hld/dagent/feature-prd/testing-framework/PRD.md`
3. Place the design at: `architecture/in_development/dagent/testing-framework/DESIGN.md`
4. The design will detail the mock system architecture, test runner implementation, assertion library, coverage calculation, and Studio Testing Panel integration
