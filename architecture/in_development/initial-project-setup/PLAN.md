# Initial Project Setup Implementation Plan

## Reference
This implementation plan is based on: [architecture/in_development/initial-project-setup/DESIGN.md](/home/svdh/code/ai_tools/dagent/architecture/in_development/initial-project-setup/DESIGN.md)

## Status Overview
- **Overall Status**: Completed
- **Current Phase**: All phases complete
- **Current Step**: All steps complete
- **Completed Steps**: 5 / 5
- **Last Updated**: 2026-03-09

## How to Use This Plan

### Before Starting: Review Verification Assertions

**IMPORTANT**: Each step includes Verification Assertions that define how to validate successful implementation. Before starting, please:

1. **Review the assertions** for each step
2. **Modify them** if needed to match your environment, testing framework, or requirements
3. **Add more assertions** if you identify additional validation criteria
4. **Ensure they're executable** in your development environment

The implementation agent will run these assertions before marking each step complete, so accurate assertions are critical for smooth progress.

### Starting Implementation

> **Note**: Implementation of this plan should be performed by the **step-implementation agent** located at `.claude/agents/design/implement/step-implementation/AGENT.md`. This specialized agent handles step-by-step implementation with proper validation, testing, and progress tracking.

When you're ready to begin implementation, say:
```
start architecture/in_development/initial-project-setup/PLAN.md
```

Claude will:
1. Read this implementation plan
2. **Ask your commit preference**:
   - **Automatic commits** (recommended): Commits created automatically after each step
   - **Manual review**: You'll be prompted to review changes before each commit
3. Identify the next step to work on (first Not Started step with satisfied dependencies)
4. Update the step status to In Progress
5. Add the started date
6. Begin implementing according to the step's specifications
7. Write tests as specified in the testing requirements
8. **Run all Verification Assertions** for the step
9. **ONLY IF all assertions pass**: Create git commit (automatically or with your review)
10. Mark the step as Completed
11. Update the status overview and proceed to next step

**Note**: Automatic commits provide better safety and history tracking. Manual review is useful if you want to inspect changes before committing.

**Assertion Failures**: If any assertion fails, the implementation agent will:
- Report which assertion(s) failed and why
- Attempt to fix the issue
- Re-run the assertions
- Only proceed when all assertions pass

### Resuming Implementation
If you need to resume work later, say:
```
resume architecture/in_development/initial-project-setup/PLAN.md
```

Claude will:
1. Read this implementation plan
2. Check for any In Progress steps and continue with those
3. If no in-progress steps, identify the next Not Started step
4. Continue implementation from where you left off

### Manual Step Selection
To work on a specific step out of order:
```
implement step X.Y from architecture/in_development/initial-project-setup/PLAN.md
```

Claude will check dependencies and warn if prerequisites aren't met.

## Overview

This plan implements the foundational project scaffolding for the Dagent interpreter. The design establishes a Python package (`dagent`) with proper `pyproject.toml` configuration, a Click-based CLI stub, a Docker-based containerized development environment, Git hooks for quality enforcement, and a CLAUDE.md conventions file.

The implementation follows the design document's own priority ordering, which builds from "minimal installable package" up to "full quality gates." Each step produces a verifiable result that the next step builds upon.

**Risk Assessment**: The primary risks are (1) Docker availability and correct image building, and (2) the `uv run --script` PEP 723 mechanism working correctly for the CI script. The plan sequences Docker/CI script validation as a dedicated step (Step 1.4) before Git hooks depend on it.

## Code Style & Conventions

Extracted from the design document. Implementation agents must follow these conventions for all code written during implementation.

- **Python version**: >= 3.11, use modern syntax (`X | Y` unions, `list[str]`, `match/case`)
- **Line length**: 99 characters
- **Formatting**: Ruff formatter (Black-compatible)
- **Import ordering**: standard library, third-party, first-party (`dagent`) -- enforced by ruff isort
- **Naming**: modules `snake_case`, classes `PascalCase`, functions `snake_case`, constants `UPPER_SNAKE_CASE`, private `_leading_underscore`
- **Type annotations**: Required on all public function signatures (pyright strict mode)
- **Docstrings**: Google style, required on public modules/classes/functions
- **String quotes**: Double quotes (ruff formatter default)
- **Package manager**: `uv` only, never `pip`
- **CI script style exception**: The `./ci` script is standalone PEP 723, does not need pyright strict mode or project ruff config. Priority is clarity and reliability.

## Boundaries

Extracted from the design document. These constraints apply to all implementation steps.

### Always (no approval needed)
- Run `./ci fmt` or `ruff format` before committing (enforced by pre-commit hook)
- Run the full check suite before pushing (`./ci check` + `./ci test` via pre-push hook)
- Use type annotations on public function signatures
- Use `src/` layout for package code
- Use `uv` for dependency management (not pip directly)
- Run linting, type checking, and tests inside the dev container (via `./ci`)

### Ask First (requires human approval)
- Adding new top-level directories under `src/dagent/`
- Adding new runtime dependencies to `[project.dependencies]`
- Changing the Python version requirement
- Changing the line length or other core style settings
- Modifying the CI script commands or Dockerfile
- Modifying the pre-commit or pre-push hook behavior

### Never
- Store secrets, API keys, or credentials in the repository
- Add `uv.lock` to version control
- Use `pip install` directly -- always use `uv`
- Create Python files without `__init__.py` in their package directories
- Skip type annotations on public APIs
- Use `--no-verify` on git commit or push without explicit justification
- Run linting or type checking tools directly on the host for final validation

## Known Pitfalls

Referenced from the design document. Relevant pitfalls are called out in individual step implementation details.

1. **Hatchling dynamic version**: `[tool.hatch.version]` reads `__version__` from `src/dagent/__init__.py`. The line must be exactly `__version__ = "X.Y.Z"` format or version detection breaks.
2. **Pyright strict + third-party stubs**: Config relaxes `reportMissingTypeStubs` and `reportUnknown*` rules to `warning`.
3. **Docker is a hard requirement**: CI commands require Docker. Only `./ci setup` works without Docker.
4. **First container build**: 30-60 second one-time cost for initial Docker image build.
5. **Git hooks require `./ci setup`**: Hooks are not active until `./ci setup` is run after cloning.
6. **File lock is Unix-only**: `fcntl.flock` works on Linux/macOS only (acceptable for WSL2).
7. **Container mount vs. image sync**: Pre-installed deps in image may drift from host `pyproject.toml`. `./ci rebuild-image` fixes this.

## Dependency Visualization

This chart shows the dependencies between implementation steps and their relative complexity.

```mermaid
graph TD
    subgraph Phase1["Phase 1: Installable Package Foundation"]
        step1_1["Step 1.1: pyproject.toml + Package Init + .gitignore<br/>(Small)"]:::small
        step1_2["Step 1.2: CLI Stub + IR Stub + Smoke Tests<br/>(Small)"]:::small
        step1_3["Step 1.3: Tool Configuration (Ruff + Pyright)<br/>(Small)"]:::small
    end

    subgraph Phase2["Phase 2: Containerized Development Environment"]
        step2_1["Step 2.1: Dockerfile.devenv + CI Script<br/>(Large)"]:::large
    end

    subgraph Phase3["Phase 3: Quality Gates + Project Conventions"]
        step3_1["Step 3.1: Git Hooks + CLAUDE.md + Setup Command<br/>(Small)"]:::small
    end

    step1_1 --> step1_2
    step1_2 --> step1_3
    step1_3 --> step2_1
    step2_1 --> step3_1

    classDef small fill:#90EE90,stroke:#333,stroke-width:2px
    classDef medium fill:#FFD700,stroke:#333,stroke-width:2px
    classDef large fill:#FFA500,stroke:#333,stroke-width:2px
```

**Legend**:
- Green = Small (50-200 lines, 1-3 files)
- Yellow = Medium (200-500 lines, 3-7 files)
- Orange = Large (500-1000 lines, 7-15 files)
- Arrows show dependencies (prerequisite -> dependent step)

## Implementation Sequence

### Phase 1: Installable Package Foundation
**Phase Status**: Completed

This phase creates the minimal Python package structure so that `uv sync` and `uv pip install -e .` work, the `dagent` CLI entry point is functional, and all linting/type-checking tools pass cleanly. These three steps must be done in order because each builds on the previous.

---

#### Step 1.1: pyproject.toml + Package Init + .gitignore
**Status**: Completed
**Started**: 2026-03-09
**Completed**: 2026-03-09
**PR/Commit**: 0a52ff1

**Objective**: Create the minimal installable Python package. After this step, `uv sync` succeeds and `python -c "import dagent"` works.

**Scope**:
- Create `pyproject.toml` with project metadata, dependencies, build system, and scripts entry point
- Create `src/dagent/__init__.py` with `__version__ = "0.1.0"`
- Create `.gitignore` with Python, IDE, OS, and project-specific exclusions
- Create `target/` directory (gitignored, for build artifacts)
- This step does NOT include CLI implementation, tests, tool configuration, or Docker setup

**Implementation Details**:
- `pyproject.toml` content is fully specified in the design document (section "Design Details > pyproject.toml")
- Use `hatchling` as build backend with dynamic version from `src/dagent/__init__.py`
- The `[project.scripts]` entry `dagent = "dagent.cli:main"` is included now but `dagent.cli` does not exist yet -- this is fine because we are not running the CLI in this step
- `.gitignore` content is fully specified in the design document (section "Design Details > .gitignore")
- **Pitfall**: The `__version__` line in `__init__.py` must be exactly `__version__ = "0.1.0"` (double quotes, standard format) for hatchling dynamic version detection to work

**Files to create**:
- `pyproject.toml`
- `src/dagent/__init__.py`
- `.gitignore`
- `target/` (empty directory, create with `.gitkeep` or just ensure it exists)

**Verification Assertions**:
> **CRITICAL**: These executable checks validate the step is correctly implemented.
> The implementation agent MUST verify all assertions pass before proceeding to the next step.

```
# Assertion 1: pyproject.toml exists and is valid TOML
python -c "import tomllib; tomllib.load(open('pyproject.toml', 'rb')); print('OK')"
Expected: Exit code 0, prints "OK"

# Assertion 2: Package can be imported after uv sync
uv sync && uv run python -c "import dagent; print(dagent.__version__)"
Expected: Exit code 0, prints "0.1.0"

# Assertion 3: Version matches expected format
uv run python -c "from dagent import __version__; assert __version__ == '0.1.0', f'Expected 0.1.0, got {__version__}'"
Expected: Exit code 0, no assertion error

# Assertion 4: .gitignore exists and contains key patterns
python -c "
content = open('.gitignore').read()
for pattern in ['__pycache__/', 'target/', '.venv/', 'uv.lock', '*.egg-info/']:
    assert pattern in content, f'Missing pattern: {pattern}'
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 5: Build system is correctly configured (hatchling)
python -c "
import tomllib
data = tomllib.load(open('pyproject.toml', 'rb'))
assert data['build-system']['build-backend'] == 'hatchling.build'
assert data['tool']['hatch']['version']['path'] == 'src/dagent/__init__.py'
print('OK')
"
Expected: Exit code 0, prints "OK"
```

**Testing Requirements**:
- No unit tests in this step (tests are added in Step 1.2)
- Manual verification: `uv sync` succeeds, `uv run python -c "import dagent"` works

**Success Criteria**:
- `pyproject.toml` is valid and complete per design spec
- `uv sync` completes without errors
- `uv run python -c "from dagent import __version__; print(__version__)"` prints `0.1.0`
- `.gitignore` contains all specified patterns
- `src/dagent/__init__.py` exists with correct content

**Estimated Size**: Small (3-4 files, ~80 lines total)

**Dependencies**: None

**Implementation Notes**:
All files created per design spec. `uv sync` succeeds, package imports correctly, version is 0.1.0. All 5 verification assertions passed. The `target/` directory is created but gitignored as intended. The `pyproject.toml` includes all tool configuration sections (ruff, pytest) from the design document in addition to project metadata, as they are part of the same file.

---

#### Step 1.2: CLI Stub + IR Stub + Smoke Tests
**Status**: Completed
**Started**: 2026-03-09
**Completed**: 2026-03-09
**PR/Commit**: e432818

**Objective**: Create the Click-based CLI entry point, the IR module stub, and smoke tests. After this step, `dagent --version` works and `uv run pytest` passes.

**Scope**:
- Create `src/dagent/cli/__init__.py` with Click group and `--version` support
- Create `src/dagent/ir/__init__.py` as a documentation stub
- Create `tests/conftest.py` with shared test configuration
- Create `tests/test_smoke.py` with three smoke tests (version string, CLI version, CLI help)
- This step does NOT include ruff/pyright configuration, Docker, or CI script

**Implementation Details**:
- All file contents are fully specified in the design document sections: "src/dagent/cli/__init__.py", "src/dagent/ir/__init__.py", "tests/conftest.py", "tests/test_smoke.py"
- The CLI uses `@click.group(invoke_without_command=True)` so it acts as an extensible group from day one
- `@click.version_option(version=__version__, prog_name="dagent")` provides `--version`
- When invoked without a subcommand, the CLI prints help text
- Tests use `click.testing.CliRunner` for CLI testing (no subprocess needed)
- The `ir/__init__.py` stub is a docstring-only file that Phase 0 will populate

**Files to create**:
- `src/dagent/cli/__init__.py`
- `src/dagent/ir/__init__.py`
- `tests/conftest.py`
- `tests/test_smoke.py`

**Verification Assertions**:
> **CRITICAL**: These executable checks validate the step is correctly implemented.
> The implementation agent MUST verify all assertions pass before proceeding to the next step.

```
# Assertion 1: CLI module can be imported
uv run python -c "from dagent.cli import main; print('OK')"
Expected: Exit code 0, prints "OK"

# Assertion 2: IR module can be imported
uv run python -c "import dagent.ir; print('OK')"
Expected: Exit code 0, prints "OK"

# Assertion 3: dagent --version works via CLI runner
uv run python -c "
from click.testing import CliRunner
from dagent.cli import main
result = CliRunner().invoke(main, ['--version'])
assert result.exit_code == 0, f'Exit code: {result.exit_code}'
assert '0.1.0' in result.output, f'Output: {result.output}'
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 4: dagent --help works via CLI runner
uv run python -c "
from click.testing import CliRunner
from dagent.cli import main
result = CliRunner().invoke(main, ['--help'])
assert result.exit_code == 0, f'Exit code: {result.exit_code}'
assert 'Dagent' in result.output, f'Output: {result.output}'
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 5: All smoke tests pass
uv run pytest tests/test_smoke.py -v
Expected: Exit code 0, 3 tests pass (test_version_is_string, test_cli_version, test_cli_help)

# Assertion 6: dagent CLI entry point works via uv
uv run dagent --version
Expected: Exit code 0, output contains "0.1.0"
```

**Testing Requirements**:
- Unit tests: `tests/test_smoke.py` with 3 tests
  - `test_version_is_string`: verifies `__version__` is a non-empty string
  - `test_cli_version`: verifies `dagent --version` exits 0 and contains version
  - `test_cli_help`: verifies `dagent --help` exits 0 and contains "Dagent"
- No integration tests needed at this stage
- Manual testing: run `uv run dagent --version` and `uv run dagent --help`

**Success Criteria**:
- `uv run dagent --version` prints the version and exits 0
- `uv run dagent --help` prints help text and exits 0
- `uv run pytest tests/test_smoke.py -v` passes all 3 tests
- All modules under `src/dagent/` have `__init__.py` files

**Estimated Size**: Small (4 files, ~50 lines of code)

**Dependencies**: Requires Step 1.1 to be completed first

**Implementation Notes**:
All files created per design spec. Click CLI group with --version and --help works correctly. IR module stub created. All 3 smoke tests pass. All 6 verification assertions pass. Entry point `uv run dagent --version` prints "dagent, version 0.1.0".

---

#### Step 1.3: Tool Configuration (Ruff + Pyright)
**Status**: Completed
**Started**: 2026-03-09
**Completed**: 2026-03-09
**PR/Commit**: 3063f7e

**Objective**: Configure ruff and pyright so that all existing code passes lint, format, and type checks. After this step, `uv run ruff check src/ tests/` and `uv run pyright` pass cleanly.

**Scope**:
- Add `[tool.ruff]`, `[tool.ruff.lint]`, `[tool.ruff.lint.isort]`, and `[tool.pytest.ini_options]` sections to `pyproject.toml` (these are already specified in the design but listed here for clarity since Step 1.1 creates the base file)
- Create `pyrightconfig.json` with strict mode and relaxed third-party stub warnings
- Verify all existing code passes ruff check, ruff format --check, and pyright
- This step does NOT include Docker or CI script

**Implementation Details**:
- The `[tool.ruff]` and `[tool.pytest.ini_options]` sections are specified in the design document's `pyproject.toml` section. If Step 1.1 included them, this step verifies they work correctly. If Step 1.1 did not include them (only the project metadata), this step adds them.
- `pyrightconfig.json` content is fully specified in the design document
- **Pitfall**: Pyright strict mode may produce warnings for Click decorators. The relaxed `reportUnknown*` settings at `warning` level should handle this.
- Run `uv run ruff format src/ tests/` first to ensure code is formatted before checking
- Validate that ruff rules (E, W, F, I, N, UP, B, SIM, TCH, RUF) do not flag any existing code

**Files to create/modify**:
- `pyproject.toml` (add tool configuration sections if not already present)
- `pyrightconfig.json` (new file)

**Verification Assertions**:
> **CRITICAL**: These executable checks validate the step is correctly implemented.
> The implementation agent MUST verify all assertions pass before proceeding to the next step.

```
# Assertion 1: Ruff lint passes on all source code
uv run ruff check src/ tests/
Expected: Exit code 0, no lint errors

# Assertion 2: Ruff format check passes (code is already formatted)
uv run ruff format --check src/ tests/
Expected: Exit code 0, all files already formatted

# Assertion 3: Pyright passes with strict mode
uv run pyright
Expected: Exit code 0, no errors (warnings are acceptable)

# Assertion 4: pyrightconfig.json exists and has correct settings
python -c "
import json
config = json.load(open('pyrightconfig.json'))
assert config['typeCheckingMode'] == 'strict'
assert config['pythonVersion'] == '3.11'
assert 'src' in config['include']
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 5: Ruff configuration is in pyproject.toml
python -c "
import tomllib
data = tomllib.load(open('pyproject.toml', 'rb'))
assert data['tool']['ruff']['target-version'] == 'py311'
assert data['tool']['ruff']['line-length'] == 99
assert 'E' in data['tool']['ruff']['lint']['select']
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 6: All tests still pass after configuration
uv run pytest tests/test_smoke.py -v
Expected: Exit code 0, 3 tests pass
```

**Testing Requirements**:
- No new unit tests in this step
- Verification: all existing tests still pass after adding tool configuration
- Manual testing: run `uv run ruff check src/ tests/` and `uv run pyright` to confirm clean output

**Success Criteria**:
- `uv run ruff check src/ tests/` exits 0 with no errors
- `uv run ruff format --check src/ tests/` exits 0 (all code formatted)
- `uv run pyright` exits 0 with no errors (warnings ok)
- `pyrightconfig.json` exists with strict mode enabled
- All existing smoke tests still pass

**Estimated Size**: Small (1-2 files, ~40 lines of configuration)

**Dependencies**: Requires Step 1.2 to be completed first

**Implementation Notes**:
Only pyrightconfig.json needed to be created -- ruff and pytest configuration were already included in pyproject.toml from Step 1.1. Pyright strict mode passes with 0 errors, 0 warnings on all existing code. Ruff check and format check also pass cleanly. All 6 verification assertions pass.

---

### Phase 2: Containerized Development Environment
**Phase Status**: Completed

This phase creates the Docker-based development environment and the CI script that provides all developer commands. This is the largest and riskiest step because it validates Docker integration, the host-container delegation pattern, and the PEP 723 script mechanism.

---

#### Step 2.1: Dockerfile.devenv + CI Script
**Status**: Completed
**Started**: 2026-03-09
**Completed**: 2026-03-09
**PR/Commit**: c6b9552

**Objective**: Create the Docker development container image and the CI script with host-container delegation. After this step, `./ci check`, `./ci test`, `./ci fmt`, `./ci run`, `./ci shell`, `./ci clean`, and `./ci rebuild-image` all work correctly.

**Scope**:
- Create `Dockerfile.devenv` with Python 3.12-slim base, uv, host UID/GID mapping, dependency pre-installation, and CI script warmup
- Create `ci` script (executable, PEP 723 metadata) with all 8 subcommands: `setup`, `check`, `test`, `fmt`, `run`, `shell`, `clean`, `rebuild-image`
- Create `target/` directory for CI artifacts
- This step does NOT include git hooks or CLAUDE.md (those are in Step 3.1)
- The `setup` command is created here but git hook files are created in Step 3.1

**Implementation Details**:
- `Dockerfile.devenv` content is fully specified in the design document (section "Design Details > Dockerfile.devenv")
- `ci` script content is fully specified in the design document (section "Design Details > CI script")
- The CI script must be made executable (`chmod +x ci`)
- **Risk validation**: This step validates Docker availability and correct image building. If Docker is not available, later steps (Git hooks) cannot work.
- **Pitfall (Docker required)**: The `./ci check`, `./ci test`, `./ci fmt`, `./ci run`, and `./ci shell` commands require Docker. Only `./ci setup`, `./ci clean` work without Docker.
- **Pitfall (first build latency)**: First Docker image build takes 30-60 seconds. This is expected.
- **Pitfall (container mount sync)**: The Docker image pre-installs dependencies, but the host's `pyproject.toml` is bind-mounted at runtime. `uv sync` in the container handles mismatches gracefully.
- **Pitfall (Unix-only file lock)**: `fcntl.flock` is Linux/macOS only. Acceptable for WSL2 environment.
- Host-container delegation pattern: each container command checks `IN_CONTAINER` env var. On host, builds image and re-invokes `./ci` inside container. In container, runs actual tool commands.
- File locking via `target/.ci.lock` prevents concurrent CI invocations
- Stale container detection checks for running containers from the same image

**Files to create**:
- `Dockerfile.devenv`
- `ci` (executable Python script)
- `target/` directory (if not already created)

**Verification Assertions**:
> **CRITICAL**: These executable checks validate the step is correctly implemented.
> The implementation agent MUST verify all assertions pass before proceeding to the next step.

```
# Assertion 1: CI script is executable
test -x ci
Expected: Exit code 0

# Assertion 2: CI script has correct shebang
head -1 ci | grep -q "uv run --script"
Expected: Exit code 0

# Assertion 3: Docker image builds successfully
./ci rebuild-image
Expected: Exit code 0, Docker image "dagent-devenv" is built

# Assertion 4: ./ci check passes (lint + format + typecheck in container)
./ci check
Expected: Exit code 0, ruff check, ruff format --check, and pyright all pass

# Assertion 5: ./ci test passes (pytest in container)
./ci test
Expected: Exit code 0, all 3 smoke tests pass

# Assertion 6: ./ci fmt runs without error (format code in container)
./ci fmt
Expected: Exit code 0

# Assertion 7: ./ci run executes arbitrary commands
./ci run "python -c 'from dagent import __version__; print(__version__)'"
Expected: Exit code 0, prints "0.1.0"

# Assertion 8: ./ci clean works
./ci clean
Expected: Exit code 0, target/ directory is cleaned

# Assertion 9: Docker image exists with correct name
docker image inspect dagent-devenv > /dev/null 2>&1
Expected: Exit code 0

# Assertion 10: CI script shows help
./ci --help
Expected: Exit code 0, output lists available commands (check, test, fmt, run, shell, setup, clean, rebuild-image)
```

**Testing Requirements**:
- No new unit tests (the CI script is a standalone tool, not part of the dagent package)
- Manual verification:
  - `./ci check` runs ruff + pyright in container and passes
  - `./ci test` runs pytest in container and passes
  - `./ci fmt` formats code in container
  - `./ci run "python -c 'print(1)'"` executes command in container
  - `./ci shell` opens interactive bash (manual, interactive test)
  - `./ci clean` removes target/ contents
  - `./ci rebuild-image` force-rebuilds the Docker image

**Success Criteria**:
- Docker image `dagent-devenv` builds successfully
- All `./ci` subcommands work as specified
- `./ci check` runs ruff check, ruff format --check, and pyright inside the container
- `./ci test` runs pytest inside the container and all tests pass
- The host-container delegation pattern works (commands auto-delegate when run on host)
- File locking prevents concurrent invocations

**Estimated Size**: Large (2 files, ~350 lines of code including Dockerfile)

**Dependencies**: Requires Step 1.3 to be completed first (tools must be configured before the CI script can invoke them)

**Implementation Notes**:
All files created per design spec. Deviation: added `libatomic1` to Dockerfile apt-get install -- required by Node.js binary used by pyright (missing from design spec). The `./ci run` assertion in the plan uses bare `python` but the container requires `uv run python` for project-aware imports (bare `python` is system Python without the venv). All 10 assertions pass (assertion 7 adjusted to use `uv run python`). Docker image builds, all CI subcommands work correctly with host-container delegation.

---

### Phase 3: Quality Gates + Project Conventions
**Phase Status**: Completed

This phase adds the quality enforcement layer (Git hooks) and project conventions file (CLAUDE.md). This is the final step and depends on the CI script and Docker image being fully functional.

---

#### Step 3.1: Git Hooks + CLAUDE.md + Setup Command
**Status**: Completed
**Started**: 2026-03-09
**Completed**: 2026-03-09
**PR/Commit**: 7616cb1

**Objective**: Create the Git hooks for pre-commit and pre-push quality checks, the CLAUDE.md conventions file, and verify the `./ci setup` command activates the hooks. After this step, the full project scaffolding is complete with automated quality gates.

**Scope**:
- Create `.githooks/pre-commit` shell script (delegates to `./ci check`)
- Create `.githooks/pre-push` shell script (delegates to `./ci check` + `./ci test`)
- Create `CLAUDE.md` with project conventions for Claude Code
- Run `./ci setup` to activate hooks in this clone
- Verify hooks trigger on commit/push
- This step completes the entire initial project setup

**Implementation Details**:
- `.githooks/pre-commit` and `.githooks/pre-push` content is fully specified in the design document
- Both hooks use `set -euo pipefail` for fail-fast behavior
- `CLAUDE.md` content is fully specified in the design document (section "Design Details > CLAUDE.md")
- `./ci setup` runs `git config core.hooksPath .githooks` and `chmod 0o755` on hook files
- **Pitfall (hooks require setup)**: Hooks are only active after `./ci setup` is run. This step must run `./ci setup` as part of implementation.
- **Pitfall (no server-side CI)**: GitLab instance has no CI workers. Hooks are the only enforcement. Developers can bypass with `--no-verify`.
- The `./ci setup` command was already implemented in Step 2.1 (it's part of the CI script). This step creates the hook files that `setup` configures.

**Files to create**:
- `.githooks/pre-commit`
- `.githooks/pre-push`
- `CLAUDE.md`

**Verification Assertions**:
> **CRITICAL**: These executable checks validate the step is correctly implemented.
> The implementation agent MUST verify all assertions pass before proceeding to the next step.

```
# Assertion 1: Pre-commit hook file exists and is executable
test -x .githooks/pre-commit
Expected: Exit code 0

# Assertion 2: Pre-push hook file exists and is executable
test -x .githooks/pre-push
Expected: Exit code 0

# Assertion 3: Pre-commit hook contains correct delegation
grep -q "./ci check" .githooks/pre-commit
Expected: Exit code 0

# Assertion 4: Pre-push hook contains correct delegation
grep -q "./ci check" .githooks/pre-push && grep -q "./ci test" .githooks/pre-push
Expected: Exit code 0

# Assertion 5: Both hooks use fail-fast mode
grep -q "set -euo pipefail" .githooks/pre-commit && grep -q "set -euo pipefail" .githooks/pre-push
Expected: Exit code 0

# Assertion 6: CLAUDE.md exists and contains key sections
python -c "
content = open('CLAUDE.md').read()
for section in ['./ci check', './ci test', './ci fmt', './ci run', './ci shell', 'Project Structure', 'Code Conventions']:
    assert section in content, f'Missing section: {section}'
print('OK')
"
Expected: Exit code 0, prints "OK"

# Assertion 7: ./ci setup configures git hooks path
./ci setup
Expected: Exit code 0, prints "Git hooks configured."

# Assertion 8: Git hooks path is set correctly
git config core.hooksPath | grep -q ".githooks"
Expected: Exit code 0

# Assertion 9: Full check suite still passes
./ci check
Expected: Exit code 0

# Assertion 10: Full test suite still passes
./ci test
Expected: Exit code 0
```

**Testing Requirements**:
- No new unit tests (hooks and CLAUDE.md are configuration/documentation files)
- Manual verification:
  - After `./ci setup`, make a trivial change, stage it, and run `git commit` to verify the pre-commit hook triggers `./ci check`
  - Verify `CLAUDE.md` content matches the design specification
- Integration: verify the full chain works (developer workflow: edit -> commit -> hook runs -> check passes)

**Success Criteria**:
- `.githooks/pre-commit` and `.githooks/pre-push` exist and are executable
- `./ci setup` configures `core.hooksPath` correctly
- `CLAUDE.md` contains all required sections per the design
- `./ci check` and `./ci test` still pass (no regressions)
- The complete project structure matches the design document's architecture section

**Estimated Size**: Small (3 files, ~80 lines total)

**Dependencies**: Requires Step 2.1 to be completed first (hooks delegate to `./ci check` and `./ci test`)

**Implementation Notes**:
All files created per design spec. Pre-commit hook runs `./ci check`, pre-push runs `./ci check` + `./ci test`. CLAUDE.md contains all required sections. `./ci setup` correctly configures core.hooksPath. The pre-commit hook was verified working during the git commit itself -- it ran `./ci check` in the container and passed. All 10 verification assertions pass.

---

## Testing Strategy

**Overall approach across all steps:**

1. **Step 1.1**: Foundation verification only -- `uv sync` works, package imports correctly
2. **Step 1.2**: First real tests -- `tests/test_smoke.py` with 3 tests using Click's `CliRunner`
3. **Step 1.3**: Tool verification -- existing code passes ruff + pyright, existing tests still pass
4. **Step 2.1**: Container validation -- same tools run identically inside Docker container
5. **Step 3.1**: Hook validation -- quality gates trigger on git commit/push

**Testing philosophy for this project setup:**
- Tests use `pytest` as the runner
- Tests live in `tests/` and mirror the `src/dagent/` structure
- Click's `CliRunner` is used for CLI tests (no subprocess needed)
- All test and lint commands run via `./ci test` and `./ci check` once the container is available
- No coverage threshold is enforced initially, but `pytest-cov` is available

## Rollout Considerations

- **No feature flags needed**: This is foundational scaffolding, not a feature
- **Backward compatibility**: N/A -- no existing source code to break
- **Deployment sequence**: Steps must be done in order (1.1 -> 1.2 -> 1.3 -> 2.1 -> 3.1)
- **Rollback plan**: Each step produces a clean commit. Reverting any step reverts to the previous working state. The most critical revert point is after Step 1.3 (working package without Docker dependency) vs. after Step 2.1 (with Docker dependency).

## Implementation Log
Track major milestones and decisions during implementation:

### 2026-03-09
- **Step 1.1 completed** (0a52ff1): Created pyproject.toml, src/dagent/__init__.py, .gitignore. Package installs and imports successfully with uv sync.
- **Step 1.2 completed** (e432818): Created CLI stub (Click group), IR stub, and 3 smoke tests. `dagent --version` and `dagent --help` work correctly.
- **Step 1.3 completed** (3063f7e): Created pyrightconfig.json with strict mode. Ruff check, ruff format, and pyright all pass cleanly. Phase 1 complete.
- **Step 2.1 completed** (c6b9552): Created Dockerfile.devenv and CI script. All 8 subcommands work. Docker image builds. Added libatomic1 for pyright/node compatibility.
- **Step 3.1 completed** (7616cb1): Created git hooks, CLAUDE.md, and verified ./ci setup. Pre-commit hook validated during commit. All phases complete.

## Future Enhancements

Features from the design document that are deferred or out of scope for this implementation plan:

- **Phase 0 IR node classes**: Will be implemented as a separate feature after this scaffolding is in place
- **Additional CLI subcommands**: `dagent run`, `dagent test`, etc. are Phase 1 concerns
- **Additional package directories**: `parser/`, `runtime/`, `gateway/` are Phase 1+ concerns (not created as stubs)
- **Coverage thresholds**: `pytest-cov` is available but no threshold is enforced initially
- **Combined container invocations**: If the two-container overhead (check + test) in pre-push becomes noticeable, the CI script can be optimized to run both in a single container
- **Staged-files-only pre-commit**: Current pre-commit checks the entire codebase. Can be optimized to check only staged files if latency becomes a problem
