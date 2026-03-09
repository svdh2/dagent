# Initial Project Setup Design Document

## Glossary

| Term | Definition |
|------|-----------|
| Dagent | A framework/language for making AI agent behavior more deterministic by separating control flow from LLM reasoning |
| Dagent IR | The intermediate representation -- a graph of Python class instances (IR nodes) that mirrors the DSL syntax. The `dagent.ir` module is the canonical API for programmatic agent construction |
| uv | The Python package manager and project tool used for dependency management, virtual environments, and CLI tool installation |
| pyproject.toml | The PEP 621 project metadata file that defines package configuration, dependencies, build system, and tool settings |
| CI script | The `./ci` Python script at the repo root that serves as the single entry point for all development commands (check, test, fmt, shell, etc.). Uses PEP 723 inline script metadata and the host-container delegation pattern |
| Dockerfile.devenv | The Dockerfile that defines the development environment container image. Contains all build tools (ruff, pytest, pyright, uv) pre-installed. All CI script commands that run tools execute inside a container built from this image |
| host-container delegation | A pattern where the CI script detects whether it is running on the host or inside a container (via `IN_CONTAINER` env var). On the host, it builds the Docker image and re-invokes itself inside a container. Inside the container, it runs the actual tool commands |
| pre-commit hook | A Git hook that runs fast checks (lint, format via `./ci check`) locally before allowing a commit. Catches style issues at commit time for fast feedback |
| pre-push hook | A Git hook that runs the full check suite (lint, format, typecheck, tests via `./ci check` + `./ci test`) locally before allowing a push to the remote repository |
| CLAUDE.md | A project conventions file read by Claude Code at the start of every conversation. Instructs Claude Code to use `./ci` commands instead of running tools directly on the host |

## Design Summary

> This summary provides a quick reference for implementation agents. See full sections for details.

- **Purpose**: Establish the foundational Python project scaffolding (package structure, CLI stub, containerized development tooling, Git hooks) so that Phase 0 implementation can begin on a clean, well-structured project.
- **Key Components**:
  - `pyproject.toml` -- package metadata, dependencies, tool configuration (hatchling build backend)
  - `src/dagent/` -- Python package with `cli/` (Click-based CLI stub) and `ir/` (empty stub for Phase 0)
  - `tests/` -- pytest test directory with smoke tests
  - `./ci` -- PEP 723 Python script (click + rich) providing all dev commands with host-container delegation
  - `Dockerfile.devenv` -- development container image with all build tools pre-installed
  - `.githooks/` -- pre-commit hook (lint + format) and pre-push hook (lint + format + typecheck + tests)
  - `CLAUDE.md` -- project conventions file for Claude Code (CI commands, project structure, style)
- **Critical Interfaces**:
  - `dagent --version` -- prints version string (Click CLI group, extensible with subcommands)
  - `./ci setup` -- one-time setup: configures Git hooks (runs on host only)
  - `./ci check` -- runs ruff + pyright in container
  - `./ci test` -- runs pytest in container
  - `./ci run <command>` -- runs an arbitrary command in container
  - `./ci shell` -- opens interactive bash in container for debugging
- **Data Flow**: Not applicable (scaffolding only, no runtime data flows)
- **Key Decisions**:
  - `src/` layout over flat layout (prevents accidental dev imports)
  - Click over argparse (subcommand-ready from day one)
  - Ruff for both linting and formatting (single tool, fast)
  - Pyright strict mode from the start (greenfield advantage)
  - Docker-based CI script over Makefile (reproducible environment, tool isolation)
  - Git hooks over GitLab CI (no CI workers available)
  - MIT license
- **Boundaries**:
  - Always: use `uv`, use type annotations on public APIs, run `ruff format` before committing
  - Ask first: new runtime dependencies, new top-level `src/dagent/` directories, Python version changes
  - Never: store secrets in repo, use `pip` directly, commit `uv.lock`
- **Known Risks**:
  - Git hooks require `./ci setup` after cloning; no enforcement if developer skips it
  - No server-side CI enforcement (hooks can be bypassed with `--no-verify`)
  - Docker must be installed and running on developer machines
  - First `./ci check` or `./ci test` invocation builds the Docker image (one-time cost)
  - Pyright strict mode may produce warnings for third-party libs without type stubs
- **Implementation Priority**:
  1. `pyproject.toml` + `src/dagent/__init__.py` + `.gitignore` (installable package)
  2. CLI stub + smoke tests (verifiable functionality)
  3. `Dockerfile.devenv` + `./ci` script + Git hooks + `CLAUDE.md` (containerized quality gates active)

## Overview

This design covers the foundational project scaffolding for the Dagent interpreter -- everything needed so that Phase 0 (IR Foundation & Language Specification) implementation can begin on a clean, well-structured Python project.

The Dagent repository currently contains only architecture documents (HLD, research literature reviews) and a default GitLab README. No source code, no `pyproject.toml`, no development tooling exists yet. This feature establishes:

1. A Python package (`dagent`) with proper `pyproject.toml` configuration
2. The package directory structure aligned with the HLD's architectural layers
3. A `dagent` CLI entry point using Click (initially a stub with `--version` only)
4. A Docker-based development environment (`Dockerfile.devenv`) with all build tools pre-installed
5. A CI script (`./ci`) that provides all development commands and runs tools inside containers
6. Git hooks: a pre-commit hook for fast lint/format checks and a pre-push hook for the full suite (the GitLab instance has no CI workers)
7. A `CLAUDE.md` file that instructs Claude Code to use `./ci` commands and follow project conventions
8. A `.gitignore` and other repository hygiene files

## Motivation

Phase 0 features (IR Node Classes, Formal Grammar, Grammar Validation Corpus, VS Code TextMate Grammar, DSL vs. Python Comparison) require a working Python project to build upon. Without consistent project scaffolding, Phase 0 work would begin with ad-hoc structure that would need to be retrofitted later.

By establishing the project structure, development tooling, and quality gates upfront:

- Phase 0 contributors start with consistent conventions from day one
- Linting, formatting, and type checking catch issues early
- The test runner is ready for the first IR node class tests
- The package is installable locally from the start, matching the HLD's distribution model (`uv tool install dagent`)
- The containerized CI environment ensures all developers run identical tool versions
- The pre-commit hook catches style issues immediately; the pre-push hook prevents regressions from reaching the remote repository

## Requirements

### Functional Requirements

1. **FR-01: Python package structure** -- The project must be a valid Python package named `dagent` with a `pyproject.toml` that supports `uv pip install -e .` for local development and `uv tool install dagent` for CLI installation.

2. **FR-02: CLI entry point** -- The package must expose a `dagent` CLI command via `[project.scripts]` in `pyproject.toml`, implemented using the Click framework. For this phase, the CLI supports `dagent --version` (prints version and exits) and `dagent --help` (prints help and exits). No subcommands yet. The CLI module is placed at `src/dagent/cli/__init__.py` to allow subcommand growth via Click groups.

3. **FR-03: Package directory layout** -- The source tree under `src/dagent/` must have stub `__init__.py` files for the top-level subpackages that Phase 0 will populate: `ir/`, `cli/`. Additional subpackages (`parser/`, `runtime/`, `gateway/`) are NOT created yet -- they are Phase 1 concerns. Only create what Phase 0 needs.

4. **FR-04: Test directory structure** -- A `tests/` directory at the project root with a `conftest.py` and a structure mirroring the source layout. A single passing smoke test that imports `dagent` and verifies the version string.

5. **FR-05: Development dependency groups** -- The `pyproject.toml` must declare development dependencies in `[dependency-groups]`: testing (pytest, pytest-cov), linting/formatting (ruff), and type checking (pyright).

6. **FR-06: Linter and formatter configuration** -- Ruff must be configured in `pyproject.toml` with rules for the project. Configuration should enforce consistent style without being overly restrictive for an early-stage project.

7. **FR-07: Type checker configuration** -- Pyright must be configured via `pyrightconfig.json` for strict type checking. Since the project is greenfield, strict mode is used from the start with relaxed reporting for missing third-party type stubs.

8. **FR-08: Development container image** -- A `Dockerfile.devenv` that defines the development environment: slim Python base image, uv installed, project dependencies and dev tools (ruff, pytest, pyright) pre-installed, host UID/GID mapping for file permission alignment, `IN_CONTAINER=1` env var, working directory set to `/src/`.

9. **FR-09: CI script** -- A Python script at `./ci` using PEP 723 inline script metadata (`#!/usr/bin/env -S uv run --script` shebang, inline `dependencies = ["click>=8.1.0", "rich>=13.0.0"]`). Implements the host-container delegation pattern: detects `IN_CONTAINER` env var; on host, builds Docker image if needed and re-invokes itself inside a container; inside container, runs actual commands. Provides the following subcommands:
   - `./ci setup` -- one-time local setup (configures git hooks). Runs on HOST only.
   - `./ci check` -- runs `ruff check` + `ruff format --check` + `pyright` (in container)
   - `./ci test` -- runs `pytest` (in container)
   - `./ci fmt` -- runs `ruff format` + `ruff check --fix` (in container)
   - `./ci run <command>` -- runs an arbitrary shell command in the container (e.g., `./ci run "python -c 'print(1)'"`)
   - `./ci shell` -- opens interactive bash session in container (host only)
   - `./ci clean` -- cleans build artifacts (host only)
   - `./ci rebuild-image` -- force rebuilds Docker image with `--no-cache` (host only)

10. **FR-10: Git pre-commit hook** -- A shell script at `.githooks/pre-commit` that runs `./ci check` before allowing a commit. This provides fast feedback on style and type issues at commit time. The hook is activated via `./ci setup`.

11. **FR-11: Git pre-push hook** -- A shell script at `.githooks/pre-push` that runs `./ci check` and `./ci test` before allowing a push. The hook is activated via `./ci setup`.

12. **FR-12: .gitignore** -- A Python-appropriate `.gitignore` file covering `__pycache__`, `.venv`, `dist/`, `*.egg-info`, `.pytest_cache`, `.ruff_cache`, `.env`, IDE files, OS artifacts, and the `target/` directory used by the CI script.

13. **FR-13: Version management** -- The package version is defined in a single source of truth (`src/dagent/__init__.py` as `__version__`), referenced by `pyproject.toml` via dynamic versioning through hatchling, and exposed by the CLI's `dagent --version` command.

14. **FR-14: CLAUDE.md project conventions file** -- A `CLAUDE.md` file at the repository root that Claude Code reads at the start of every conversation. It must instruct Claude Code to use `./ci check` instead of running ruff/pyright directly, `./ci test` instead of pytest directly, `./ci fmt` to format code, `./ci run <command>` to run arbitrary commands in the dev container, and `./ci shell` for interactive debugging. It must also document the project structure, key conventions (src/ layout, type annotations, naming), and the constraint that tools must never be run directly on the host.

### Non-Functional Requirements

1. **NFR-01: Python version** -- The project requires Python >= 3.11, as specified in the HLD.

2. **NFR-02: Package manager** -- `uv` is the package manager, as specified in the HLD. All development instructions use `uv`.

3. **NFR-03: Build system** -- Use `hatchling` as the build backend. It supports dynamic versioning from `__version__`, is well-maintained, and works well with `uv`.

4. **NFR-04: Source layout** -- Use the `src/` layout (`src/dagent/`) rather than flat layout. This prevents accidental imports of the development version and is the modern Python packaging best practice.

5. **NFR-05: Minimal footprint** -- Only create directories and files that Phase 0 needs. Do not create placeholder directories for Phase 1+ features (parser, runtime, gateway, etc.). These will be created by their respective feature designs.

6. **NFR-06: Reproducible tool environment** -- All linting, type checking, and test commands run inside a Docker container built from `Dockerfile.devenv`. This ensures every developer and every CI invocation uses identical tool versions regardless of host environment.

## Architecture

### Components

```
dagent/                              # Repository root
  .githooks/
    pre-commit                       # Pre-commit hook: delegates to ./ci check
    pre-push                         # Pre-push hook: delegates to ./ci check + ./ci test
  architecture/                      # Existing -- architecture docs
    hld/dagent/HLD.md               # Existing -- High-Level Design
    in_development/                  # Design documents for features in progress
    research/                        # Existing -- research literature reviews
  src/
    dagent/                          # Python package root
      __init__.py                    # Package init with __version__
      cli/
        __init__.py                  # CLI entry point using Click
      ir/
        __init__.py                  # IR module init (stub for Phase 0)
  target/                            # Build artifacts, CI lock file (gitignored)
  tests/
    conftest.py                      # Shared test fixtures
    test_smoke.py                    # Smoke test: import + version check
  ci                                 # CI script (PEP 723, executable)
  CLAUDE.md                          # Claude Code project conventions
  Dockerfile.devenv                  # Development container image
  pyproject.toml                     # Project metadata, dependencies, tool config
  pyrightconfig.json                 # Pyright type checker configuration
  .gitignore                         # Git ignore rules
```

### Data Flow

Not applicable for project scaffolding. This feature establishes the structure; no runtime data flows exist yet.

**CI script execution flow**:

```
Developer runs ./ci check (on host)
  -> CI script detects IN_CONTAINER != "1" (host mode)
  -> Acquires file lock (target/.ci.lock)
  -> Builds Docker image from Dockerfile.devenv (layer-cached, fast if unchanged)
  -> docker run --rm -v $PROJECT_ROOT:/src:rw dagent-devenv "./ci check"
    -> CI script detects IN_CONTAINER == "1" (container mode)
    -> Runs: uv run ruff check src/ tests/
    -> Runs: uv run ruff format --check src/ tests/
    -> Runs: uv run pyright
  -> Container exits, lock released
```

### Interfaces

**CLI interface (stub)**:

```bash
dagent --version    # Prints "dagent, version X.Y.Z" and exits
dagent --help       # Prints help text and exits
```

The CLI uses the Click framework. Click is chosen because:
- Clean decorator-based API for defining commands and groups
- Built-in support for `--version`, `--help`, subcommand groups
- Type conversion and validation for parameters
- Testable via `click.testing.CliRunner`
- Well-maintained and widely used in the Python ecosystem

The `dagent` CLI is defined as a Click group from the start, so subcommands (e.g., `dagent run`, `dagent test`) can be added in Phase 1 without restructuring.

**Developer commands** (via CI script):

```bash
./ci setup                        # One-time: configure git hooks (host only)
./ci check                        # Lint + format check + type check (in container)
./ci test                         # Run pytest (in container)
./ci fmt                          # Auto-format code (in container)
./ci run "<command>"              # Run arbitrary command in container
./ci shell                        # Interactive bash in container (host only)
./ci clean                        # Clean build artifacts (host only)
./ci rebuild-image                # Force rebuild Docker image (host only)
```

## Design Details

### pyproject.toml

```toml
[project]
name = "dagent"
dynamic = ["version"]
description = "A framework/language for making AI agent behavior more deterministic"
requires-python = ">=3.11"
license = "MIT"
dependencies = [
    "click>=8.1",
]

[project.scripts]
dagent = "dagent.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.version]
path = "src/dagent/__init__.py"

[tool.hatch.build.targets.wheel]
packages = ["src/dagent"]

[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-cov>=6.0",
    "ruff>=0.9",
    "pyright>=1.1",
]

[tool.ruff]
target-version = "py311"
line-length = 99
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "W",      # pycodestyle warnings
    "F",      # pyflakes
    "I",      # isort
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "SIM",    # flake8-simplify
    "TCH",    # flake8-type-checking
    "RUF",    # ruff-specific rules
]

[tool.ruff.lint.isort]
known-first-party = ["dagent"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

### src/dagent/__init__.py

```python
"""Dagent: A framework/language for deterministic AI agent behavior."""

__version__ = "0.1.0"
```

### src/dagent/cli/__init__.py

```python
"""Dagent CLI entry point."""

import click

from dagent import __version__


@click.group(invoke_without_command=True)
@click.version_option(version=__version__, prog_name="dagent")
@click.pass_context
def main(ctx: click.Context) -> None:
    """Dagent: deterministic AI agent framework."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())
```

### src/dagent/ir/__init__.py

```python
"""Dagent Intermediate Representation (IR) node classes.

This module will contain the IR node class definitions for Phase 0.
The IR module (dagent.ir) is the canonical API for programmatic agent construction.
"""
```

### tests/conftest.py

```python
"""Shared test configuration and fixtures."""
```

### tests/test_smoke.py

```python
"""Smoke tests to verify basic package setup."""

from click.testing import CliRunner

from dagent import __version__
from dagent.cli import main


def test_version_is_string() -> None:
    assert isinstance(__version__, str)
    assert len(__version__) > 0


def test_cli_version() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_cli_help() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "Dagent" in result.output
```

### pyrightconfig.json

```json
{
    "include": ["src"],
    "pythonVersion": "3.11",
    "typeCheckingMode": "strict",
    "reportMissingTypeStubs": "warning",
    "reportUnknownMemberType": "warning",
    "reportUnknownParameterType": "warning",
    "reportUnknownVariableType": "warning",
    "reportUnknownArgumentType": "warning"
}
```

### .gitignore

```
# Python
__pycache__/
*.py[cod]
*$py.class
*.egg-info/
*.egg
dist/
build/

# Virtual environments
.venv/
venv/

# Environment variables
.env

# Testing
.pytest_cache/
.coverage
htmlcov/

# Linting
.ruff_cache/

# Type checking
.pyright/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# uv
uv.lock

# CI build artifacts
target/
```

### Dockerfile.devenv

```dockerfile
FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive

# Host user identity for file permission matching
ARG HOST_UID=1000
ARG HOST_GID=1000
ARG HOST_USER=dev
ARG HOST_GROUP=dev

# Install base dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    git \
    bash \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -fsSL https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

# Create non-root user matching host UID/GID so mounted files have correct ownership
RUN groupadd -g ${HOST_GID} -o ${HOST_GROUP} \
    && useradd -m -u ${HOST_UID} -g ${HOST_GID} -o -s /bin/bash ${HOST_USER}

# Mark /src as safe for git (mounted volume may have different ownership metadata)
RUN git config --system --add safe.directory /src

USER ${HOST_USER}

ENV HOME=/home/${HOST_USER}
ENV IN_CONTAINER=1
ENV PATH="/home/${HOST_USER}/.local/bin:${PATH}"

# Pre-install project dependencies and dev tools to warm the image.
# Copy only dependency-defining files first for better layer caching.
COPY --chown=${HOST_UID}:${HOST_GID} pyproject.toml /src/pyproject.toml
COPY --chown=${HOST_UID}:${HOST_GID} src/dagent/__init__.py /src/src/dagent/__init__.py

WORKDIR /src

# Install project in editable mode with dev dependencies.
# This pre-populates the uv cache so subsequent runs are fast.
RUN uv sync

# Pre-warm the CI script's uv environment (click, rich) so the first
# `uv run --script ./ci` inside the container is an instant cache hit.
RUN printf '%s\n' \
    '# /// script' \
    '# requires-python = ">=3.12"' \
    '# dependencies = ["click>=8.1.0", "rich>=13.0.0"]' \
    '# ///' \
    '' > /tmp/warmup.py \
    && uv run --script /tmp/warmup.py \
    && rm /tmp/warmup.py

ENTRYPOINT ["/bin/bash", "-c"]
```

**Key design decisions in the Dockerfile**:

1. **`python:3.12-slim` base**: Provides Python directly without needing to install it via uv. Slim variant keeps image size small.

2. **Host UID/GID mapping**: Build args `HOST_UID`, `HOST_GID`, `HOST_USER`, `HOST_GROUP` create a container user matching the host user. This ensures files created inside the container (e.g., `__pycache__`, `.ruff_cache`) have correct ownership on the host-mounted volume.

3. **Dependency pre-installation**: `pyproject.toml` and `src/dagent/__init__.py` are copied into the image and `uv sync` is run at build time. This creates a cached layer so that subsequent container runs skip dependency installation. The full source tree is then bind-mounted at runtime, overlaying the pre-installed stubs.

4. **CI script warmup**: The PEP 723 inline dependencies (click, rich) are pre-warmed in the image so the first `uv run --script ./ci` inside the container hits the cache immediately.

5. **`/src/` mount point**: The repo is mounted at `/src/` (matching the package's `src/` layout convention) rather than generic names like `/workspace`.

6. **`IN_CONTAINER=1`**: Set as an environment variable so the CI script can detect whether it is running on the host or inside the container.

### CI script (./ci)

```python
#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "click>=8.1.0",
#     "rich>=13.0.0",
# ]
# ///
"""Development CI tool for the Dagent project.

Container commands (check, test, fmt, run) can be run from the host
(auto-delegates into the container) or directly inside the container
(e.g. after ./ci shell).
"""

from __future__ import annotations

import fcntl
import grp
import os
import pwd
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import click
from rich.console import Console

PROJECT_ROOT = Path(__file__).parent.resolve()
TARGET_DIR = PROJECT_ROOT / "target"
IMAGE_NAME = "dagent-devenv"
DOCKERFILE = PROJECT_ROOT / "Dockerfile.devenv"
IN_CONTAINER = os.environ.get("IN_CONTAINER") == "1"

console = Console()


def run_cmd(
    cmd: list[str], check: bool = True, **kwargs
) -> subprocess.CompletedProcess:
    """Run a command with logging."""
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")
    try:
        return subprocess.run(cmd, check=check, text=True, **kwargs)
    except subprocess.CalledProcessError as e:
        console.print(f"[red]Command failed with exit code {e.returncode}[/red]")
        raise


def _docker_build_cmd(extra_args: list[str] | None = None) -> list[str]:
    """Return the base docker build command with UID/GID build args."""
    cmd = [
        "docker", "build",
        "--build-arg", f"HOST_UID={os.getuid()}",
        "--build-arg", f"HOST_GID={os.getgid()}",
        "--build-arg", f"HOST_USER={pwd.getpwuid(os.getuid()).pw_name}",
        "--build-arg", f"HOST_GROUP={grp.getgrgid(os.getgid()).gr_name}",
    ]
    if extra_args:
        cmd.extend(extra_args)
    cmd.extend(["-t", IMAGE_NAME, "-f", str(DOCKERFILE), str(PROJECT_ROOT)])
    return cmd


def _find_running_containers() -> list[str]:
    """Return container IDs running from the CI image."""
    result = subprocess.run(
        ["docker", "ps", "-q", "--filter", f"ancestor={IMAGE_NAME}"],
        capture_output=True, text=True,
    )
    return result.stdout.strip().split("\n") if result.stdout.strip() else []


def _kill_stale_containers():
    """Kill running CI containers and clear the lock file."""
    containers = _find_running_containers()
    if not containers:
        return
    console.print(f"[yellow]Killing {len(containers)} stale container(s)...[/yellow]")
    subprocess.run(["docker", "kill", *containers], capture_output=True)
    lock_path = TARGET_DIR / ".ci.lock"
    if lock_path.exists():
        lock_path.unlink()


def build_image():
    """Build Docker image, relying on Docker layer cache to skip unchanged layers."""
    if not DOCKERFILE.exists():
        console.print(
            f"[red]Dockerfile not found: {DOCKERFILE.relative_to(PROJECT_ROOT)}[/red]"
        )
        sys.exit(1)
    run_cmd(_docker_build_cmd())


def _delegate_to_container(args: list[str], force: bool = False):
    """Build image and re-invoke ./ci inside the container.

    Acquires an exclusive file lock so only one container runs at a time.
    Checks for stale containers before starting and cleans up after.
    """
    build_image()
    TARGET_DIR.mkdir(exist_ok=True)

    # Pre-flight: check for stale containers
    stale = _find_running_containers()
    if stale:
        if force:
            _kill_stale_containers()
        else:
            console.print(
                "[red]Stale container(s) detected from a previous run.[/red]\n"
                "[red]Run with --force to kill them, or manually: "
                f"docker kill {' '.join(stale)}[/red]"
            )
            sys.exit(1)

    lock_path = TARGET_DIR / ".ci.lock"
    with open(lock_path, "w") as lock_fd:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            console.print("[red]Another ./ci command is already running.[/red]")
            sys.exit(1)
        ci_cmd = "./ci " + " ".join(shlex.quote(a) for a in args)
        try:
            run_cmd([
                "docker", "run", "--rm",
                "-v", f"{PROJECT_ROOT}:/src:rw",
                "-w", "/src",
                IMAGE_NAME,
                ci_cmd,
            ])
        finally:
            leftover = _find_running_containers()
            if leftover:
                console.print(
                    f"[yellow]Warning: {len(leftover)} container(s) still running "
                    f"after command completed. Cleaning up...[/yellow]"
                )
                _kill_stale_containers()


def _require_host(cmd_name: str):
    """Exit with error if running inside the container."""
    if IN_CONTAINER:
        console.print(f"[red]'{cmd_name}' can only be run from the host.[/red]")
        sys.exit(1)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.group()
@click.option("--force", is_flag=True, help="Kill stale containers before running.")
@click.pass_context
def cli(ctx, force):
    """Development CI tool for the Dagent project."""
    ctx.ensure_object(dict)
    ctx.obj["force"] = force


# ---------------------------------------------------------------------------
# Container commands -- run directly when IN_CONTAINER, delegate otherwise
# ---------------------------------------------------------------------------

@cli.command("run")
@click.argument("command")
@click.pass_context
def run_in_container(ctx, command):
    """Run an arbitrary command in the container.

    COMMAND is a shell command string to execute.
    Examples:
        ./ci run "python -c 'print(1)'"
        ./ci run "uv run ruff check src/"
    """
    if not IN_CONTAINER:
        _delegate_to_container(["run", command], force=ctx.obj["force"])
        return
    run_cmd(["bash", "-c", command])


@cli.command()
@click.pass_context
def check(ctx):
    """Run linter, format check, and type checker."""
    if not IN_CONTAINER:
        _delegate_to_container(["check"], force=ctx.obj["force"])
        return
    run_cmd(["uv", "run", "ruff", "check", "src/", "tests/"])
    run_cmd(["uv", "run", "ruff", "format", "--check", "src/", "tests/"])
    run_cmd(["uv", "run", "pyright"])


@cli.command()
@click.pass_context
def test(ctx):
    """Run tests."""
    if not IN_CONTAINER:
        _delegate_to_container(["test"], force=ctx.obj["force"])
        return
    run_cmd(["uv", "run", "pytest", "--tb=short", "-q"])


@cli.command()
@click.pass_context
def fmt(ctx):
    """Auto-format code."""
    if not IN_CONTAINER:
        _delegate_to_container(["fmt"], force=ctx.obj["force"])
        return
    run_cmd(["uv", "run", "ruff", "format", "src/", "tests/"])
    run_cmd(["uv", "run", "ruff", "check", "--fix", "src/", "tests/"])


# ---------------------------------------------------------------------------
# Host-only commands
# ---------------------------------------------------------------------------

@cli.command()
def setup():
    """One-time local setup: configure git hooks."""
    _require_host("setup")
    run_cmd(["git", "config", "core.hooksPath", ".githooks"])
    # Ensure hook scripts are executable
    hooks_dir = PROJECT_ROOT / ".githooks"
    for hook in hooks_dir.iterdir():
        if hook.is_file():
            hook.chmod(0o755)
    console.print("[green]Git hooks configured.[/green]")
    console.print("[dim]Run ./ci check or ./ci test to build the dev container.[/dim]")


@cli.command()
def shell():
    """Launch an interactive shell in the container."""
    _require_host("shell")
    build_image()
    run_cmd([
        "docker", "run", "--rm", "-it",
        "-v", f"{PROJECT_ROOT}:/src:rw",
        "-w", "/src",
        "--entrypoint", "bash",
        IMAGE_NAME,
    ])


@cli.command()
def clean():
    """Remove build artifacts."""
    _require_host("clean")
    if TARGET_DIR.exists():
        shutil.rmtree(TARGET_DIR)
        TARGET_DIR.mkdir()
        console.print(
            f"[yellow]Cleaned {TARGET_DIR.relative_to(PROJECT_ROOT)}/[/yellow]"
        )
    else:
        TARGET_DIR.mkdir()
        console.print("[dim]Nothing to clean[/dim]")


@cli.command("rebuild-image")
def rebuild_image():
    """Force rebuild Docker image with --no-cache."""
    _require_host("rebuild-image")
    if not DOCKERFILE.exists():
        console.print(
            f"[red]Dockerfile not found: {DOCKERFILE.relative_to(PROJECT_ROOT)}[/red]"
        )
        sys.exit(1)
    console.print(f"Rebuilding [bold]{IMAGE_NAME}[/bold]...")
    run_cmd(_docker_build_cmd(["--no-cache"]))
    console.print("[green]Image rebuilt[/green]")


if __name__ == "__main__":
    cli()
```

**Key design decisions in the CI script**:

1. **PEP 723 inline metadata**: The script declares its own dependencies (`click`, `rich`) inline via the `# /// script` block. `uv run --script` resolves and caches these automatically. No virtual environment setup is needed on the host beyond having `uv` installed.

2. **Host-container delegation**: Each container command (check, test, fmt, run) follows the same pattern: if `IN_CONTAINER` is not set, build the image and re-invoke `./ci <command>` inside a container; if `IN_CONTAINER` is set, run the actual tool commands. This means `./ci check` works identically whether called from the host or from inside `./ci shell`.

3. **File locking**: An exclusive lock on `target/.ci.lock` prevents concurrent `./ci` invocations from stepping on each other. Only one container runs at a time.

4. **Stale container detection**: Before starting a new container, the script checks for running containers from the same image. If found, it either kills them (with `--force`) or aborts with instructions.

5. **`./ci setup` is host-only**: It configures git hooks and does not need Docker. This is the only command that must be run directly on the host.

6. **`./ci shell` for debugging**: Opens an interactive bash session in the container with the project mounted at `/src/`. Developers can run individual tools manually (e.g., `uv run ruff check src/`) for incremental debugging.

7. **`./ci run` for arbitrary commands**: Executes a single shell command in the container and exits. Unlike `./ci shell` (which opens an interactive session), `./ci run` is non-interactive and suitable for scripting. The command string is passed to `bash -c` inside the container.

### CLAUDE.md

````markdown
# Dagent Project Conventions

## Development Environment

All build, lint, type-check, and test commands run inside a Docker container
managed by the `./ci` script. Never run these tools directly on the host.

### Commands

| Task | Command |
|------|---------|
| Lint + type check | `./ci check` |
| Run tests | `./ci test` |
| Auto-format code | `./ci fmt` |
| Run arbitrary command in container | `./ci run "<command>"` |
| Interactive shell in container | `./ci shell` |
| One-time setup (git hooks) | `./ci setup` |

### Examples

```bash
# Run the full check suite (ruff + pyright)
./ci check

# Run tests
./ci test

# Format all code
./ci fmt

# Run a specific pytest file
./ci run "uv run pytest tests/test_smoke.py -v"

# Run a one-off Python command
./ci run "python -c 'from dagent import __version__; print(__version__)'"

# Open an interactive shell for debugging
./ci shell
```

### Important

- Do NOT run `uv run ruff`, `uv run pytest`, `uv run pyright`, or similar
  commands directly on the host. Always use `./ci check`, `./ci test`, or
  `./ci run` to ensure consistent tool versions via the dev container.
- If you need to run a command that is not covered by `check`, `test`, or
  `fmt`, use `./ci run "<command>"`.

## Project Structure

```
src/dagent/          # Package source (src/ layout)
  __init__.py        # Package init, defines __version__
  cli/               # CLI entry point (Click framework)
  ir/                # IR node classes (Phase 0)
tests/               # Test files (pytest, mirrors src/ structure)
```

## Code Conventions

- Python >= 3.11 -- use modern syntax (`X | Y` unions, `list[str]`, `match/case`)
- Type annotations required on all public function signatures (pyright strict mode)
- Line length: 99 characters
- Formatter: ruff (Black-compatible)
- Docstrings: Google style, required on public modules/classes/functions
- Naming: modules `snake_case`, classes `PascalCase`, functions `snake_case`, constants `UPPER_SNAKE_CASE`
- Import order: standard library, third-party, first-party (`dagent`) -- enforced by ruff isort
- String quotes: double quotes

## Package Management

- Use `uv` for all dependency management (never `pip`)
- Runtime dependencies in `[project.dependencies]` in `pyproject.toml`
- Dev dependencies in `[dependency-groups]` dev group
- Version defined in `src/dagent/__init__.py` as `__version__`
````

### .githooks/pre-commit

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "=== Pre-commit checks ==="
./ci check
echo "=== Pre-commit checks passed ==="
```

### .githooks/pre-push

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "=== Pre-push checks ==="
./ci check
./ci test
echo "=== All pre-push checks passed ==="
```

### Initial Version Number

The initial version is `0.1.0`. The HLD shows agent projects depending on `dagent>=0.3,<0.4`, indicating the project will reach `0.3.x` around Phase 3 (Multi-Agent Orchestration). The versioning scheme:

- `0.1.x` -- Phase 0 and Phase 1 (IR Foundation + Minimum Viable Runtime)
- `0.2.x` -- Phase 2 (Stateful Agents)
- `0.3.x` -- Phase 3 (Multi-Agent Orchestration)
- Breaking language changes bump the minor version (per HLD)

This is a rough mapping; exact version boundaries will be determined as features ship.

### Git Hook Setup

Both hooks live in `.githooks/` (tracked in version control) rather than `.git/hooks/` (not tracked). After cloning the repository, a developer runs:

```bash
./ci setup
```

This configures `git config core.hooksPath .githooks` and ensures hook scripts are executable. The first invocation of `./ci check` or `./ci test` after setup will build the Docker image (one-time cost, cached for subsequent runs).

After setup:
- **Every `git commit`** triggers the pre-commit hook, which runs `./ci check` (ruff check + ruff format --check + pyright in a container).
- **Every `git push`** triggers the pre-push hook, which runs `./ci check` followed by `./ci test` (pytest in a container).

Either hook can be bypassed in exceptional cases with `--no-verify` (e.g., `git commit --no-verify`), but this should be rare.

## Error Handling

Not directly applicable to project scaffolding. The CLI stub uses Click's built-in error handling:
- Unknown options/commands: Click prints an error message and exits with code 2
- `--version`: Click prints the version and exits with code 0
- No subcommand: Prints help text and exits with code 0

The CI script handles errors as follows:
- Tool command failures (ruff, pyright, pytest): `subprocess.CalledProcessError` is caught, the error message and exit code are printed via rich console, and the script exits with a non-zero code. This propagates through git hooks to abort the commit or push.
- Docker not running: Docker commands fail with a clear error; the developer sees the Docker error output.
- Stale containers: Detected and reported with instructions to use `--force` or manual cleanup.
- Concurrent invocations: File lock (`target/.ci.lock`) prevents races; a clear error message is shown.

Both Git hooks use `set -euo pipefail` to fail fast. If `./ci check` or `./ci test` fails, the hook aborts the commit or push.

## Testing Strategy

**For this feature specifically:**

1. **Smoke test**: `tests/test_smoke.py` verifies that the package imports correctly and the version string is accessible
2. **CLI test**: Verifies that `dagent --version` and `dagent --help` work correctly using Click's `CliRunner`
3. **Container validation**: Run `./ci check` and `./ci test` to verify that the Docker image builds correctly and tools execute successfully inside the container
4. **Hook validation**: After running `./ci setup`, manually verify that `git commit` triggers the pre-commit checks and `git push` triggers the full pre-push suite

**For the project going forward:**

- All tests use `pytest` as the runner
- Tests live in `tests/` and mirror the `src/dagent/` structure (e.g., `tests/ir/` for `src/dagent/ir/` tests)
- Test files are named `test_*.py`
- `pytest-cov` is available for coverage measurement but no coverage threshold is enforced initially
- Phase 0 will add tests under `tests/ir/` for IR node classes
- Click's `CliRunner` is used for all CLI-related tests
- All test and lint commands run via `./ci test` and `./ci check` (inside containers)

## Security Considerations

- No secrets or credentials are stored in the repository
- The `.gitignore` excludes `.env` files that might contain secrets
- The Docker container runs as a non-root user with UID/GID matching the host user
- The container has no network access requirements for the initial scaffolding (though Docker image building requires network for package downloads)
- The CI script does not publish packages or push artifacts

## Performance Considerations

The primary performance consideration is Docker image build time:

- **First build**: Downloading the base image, installing uv, and running `uv sync` inside the image takes approximately 30-60 seconds. This is a one-time cost.
- **Subsequent builds (no dependency changes)**: Docker layer caching makes image rebuilds effectively instant (sub-second) when `pyproject.toml` and `Dockerfile.devenv` have not changed.
- **Subsequent builds (dependency changes)**: Only the `uv sync` layer and later are rebuilt when `pyproject.toml` changes.
- **Container startup**: `docker run --rm` with a pre-built image adds approximately 1-2 seconds of overhead per invocation.
- **Pre-commit hook**: Runs `./ci check` which includes container startup + ruff + pyright. Expected total time: 5-10 seconds on the initial small codebase. This is slower than running ruff directly on the host, but ensures tool version consistency.
- **Pre-push hook**: Runs `./ci check` + `./ci test`. Two container invocations. Expected total time: 10-15 seconds on the initial small codebase.

As the project grows, the CI script can be optimized to combine check + test into a single container invocation if the two-container overhead becomes noticeable.

## Code Style & Conventions

### Python Style

- **Line length**: 99 characters (a pragmatic choice between 80 and 120)
- **Formatting**: Ruff formatter (compatible with Black) -- enforced by pre-commit and pre-push hooks via `./ci check`
- **Import ordering**: Ruff's isort rules -- standard library, third-party, first-party (`dagent`)
- **Naming conventions**:
  - Modules: `snake_case` (e.g., `ir_nodes.py`)
  - Classes: `PascalCase` (e.g., `PromptNode`, `AgentDef`)
  - Functions/methods: `snake_case` (e.g., `validate_children`)
  - Constants: `UPPER_SNAKE_CASE` (e.g., `DEFAULT_BUFFER_SIZE`)
  - Private: Leading underscore (`_internal_method`)
- **Type annotations**: Required on all public function signatures. Pyright strict mode enforces this.
- **Docstrings**: Google style. Required on all public modules, classes, and functions.
- **String quotes**: Double quotes (Ruff formatter default)

### Python Version Features

Since the minimum Python version is 3.11, prefer modern syntax:
- `X | Y` union types instead of `Union[X, Y]`
- `list[str]` instead of `List[str]`
- `match/case` for pattern matching where appropriate
- `ExceptionGroup` for concurrent error handling (Phase 1+)
- `tomllib` (standard library) for TOML parsing

### CI Script Style

The `./ci` script is a standalone PEP 723 script, not part of the `dagent` package. It does not need to conform to pyright strict mode or the project's ruff configuration. It uses its own inline dependencies (click, rich) and follows a pragmatic style: the priority is clarity and reliability over strict typing.

## Project Structure

```
dagent/                              # Repository root
  .claude/                           # Existing -- Claude Code settings
  .git/                              # Existing -- git repository
  .githooks/
    pre-commit                       # NEW -- Pre-commit hook (delegates to ./ci check)
    pre-push                         # NEW -- Pre-push hook (delegates to ./ci check + test)
  .gitignore                         # NEW -- Git ignore rules
  architecture/                      # Existing -- architecture documentation
    hld/dagent/HLD.md               # Existing -- High-Level Design
    in_development/                  # Design documents for features in progress
    research/                        # Existing -- research literature reviews
  ci                                 # NEW -- CI script (PEP 723 Python, executable)
  CLAUDE.md                          # NEW -- Claude Code project conventions
  Dockerfile.devenv                  # NEW -- Development container image
  pyrightconfig.json                 # NEW -- Pyright configuration
  pyproject.toml                     # NEW -- Project metadata and tool config
  README.md                          # Existing -- to be updated (not part of this design)
  scratch.md                         # Existing -- scratch notes
  src/
    dagent/
      __init__.py                    # NEW -- Package init with __version__
      cli/
        __init__.py                  # NEW -- CLI entry point using Click
      ir/
        __init__.py                  # NEW -- IR module stub
  target/                            # NEW -- Build artifacts directory (gitignored)
  tests/
    conftest.py                      # NEW -- Test configuration
    test_smoke.py                    # NEW -- Smoke tests
```

## Boundaries

### Always (no approval needed)

- Always run `./ci fmt` or `ruff format` before committing (enforced by pre-commit hook)
- Always run the full check suite before pushing (`./ci check` + `./ci test` via pre-push hook)
- Always use type annotations on public function signatures
- Always use `src/` layout for package code
- Always use `uv` for dependency management (not pip directly)
- Always run linting, type checking, and tests inside the dev container (via `./ci`)

### Ask First (requires human approval)

- Ask before adding new top-level directories under `src/dagent/` (each represents an architectural layer)
- Ask before adding new runtime dependencies to `[project.dependencies]` (dagent should be dependency-light)
- Ask before changing the Python version requirement
- Ask before changing the line length or other core style settings
- Ask before modifying the CI script commands or Dockerfile
- Ask before modifying the pre-commit or pre-push hook behavior

### Never

- Never store secrets, API keys, or credentials in the repository
- Never add `uv.lock` to version control (it is user-environment specific for library packages)
- Never use `pip install` directly -- always use `uv`
- Never create Python files without `__init__.py` in their package directories
- Never skip type annotations on public APIs
- Never use `--no-verify` on git commit or push without explicitly justifying why checks cannot pass
- Never run linting or type checking tools directly on the host for final validation -- always use `./ci check` to ensure consistent tool versions

## Known Pitfalls & Constraints

1. **uv.lock and library packages**: For a library/tool package (as opposed to an application), `uv.lock` should generally be in `.gitignore`. The lock file pins exact versions for the developer's environment but consumers install with their own dependency resolution. If reproducible builds are needed later, the lock file can be committed, but for now it is excluded.

2. **Hatchling dynamic version**: The `[tool.hatch.version]` configuration reads `__version__` from `src/dagent/__init__.py`. The regex pattern must match exactly `__version__ = "X.Y.Z"`. Non-standard formatting of that line will break version detection.

3. **Pyright strict mode**: Starting with strict mode on a greenfield project is ideal but can produce many warnings when third-party libraries lack type stubs. The configuration relaxes `reportMissingTypeStubs` and several `reportUnknown*` rules to `warning` level to avoid blocking development while still surfacing type issues.

4. **Docker is a hard requirement**: The CI script requires Docker to be installed and running on the developer's machine. Without Docker, `./ci check`, `./ci test`, `./ci fmt`, `./ci run`, and `./ci shell` will not work. Only `./ci setup` (git hook configuration) works without Docker. Developers who cannot run Docker can run tools directly via `uv run ruff check src/` etc., but this bypasses the reproducibility guarantee.

5. **First container build latency**: The first invocation of any container command (`./ci check`, `./ci test`, etc.) triggers a Docker image build that takes 30-60 seconds. Subsequent invocations are fast due to layer caching. This initial cost also applies after changes to `Dockerfile.devenv` or `pyproject.toml` (though only affected layers are rebuilt).

6. **Git hooks path**: The `.githooks/` directory is only activated after running `./ci setup`. If a developer forgets to run `./ci setup` after cloning, neither the pre-commit nor pre-push hook will run. There is no enforcement mechanism for this beyond documentation and team convention.

7. **No CI workers**: The GitLab instance at 192.168.86.68 has no CI workers. All quality checks run locally via Git hooks delegating to the CI script. This means a developer could theoretically push unchecked code by using `--no-verify`. There is no server-side enforcement.

8. **Click as a runtime dependency**: Click is the first and only runtime dependency of the `dagent` package. It is well-maintained, has no transitive dependencies beyond `colorama` (Windows-only), and is a reasonable addition for CLI tooling. Phase 1+ will add more dependencies (e.g., Anthropic SDK). Note: the CI script also uses Click, but as a PEP 723 inline dependency -- not as a package dependency.

9. **Pre-commit hook runs full ./ci check**: Unlike the previous design where the pre-commit hook only checked staged files, this design runs `./ci check` which lints and type-checks the entire codebase. This takes 5-10 seconds instead of sub-second. The trade-off is simplicity and consistency: the same check runs at commit time, push time, and via manual `./ci check`. If commit-time latency becomes a problem, the pre-commit hook can be changed to run only ruff on staged files (without the container).

10. **File lock is Unix-only**: The `fcntl.flock` call in the CI script works on Linux and macOS but not on Windows. Since the development environment is Linux-based (WSL2), this is acceptable.

11. **Container mounts and pyproject.toml sync**: The Docker image pre-installs dependencies based on the `pyproject.toml` at build time, but at runtime the host's `pyproject.toml` is bind-mounted and may differ (e.g., new dependencies added). The container's `uv sync` cache handles this gracefully -- it detects the mismatch and installs missing packages on the fly -- but this adds a few seconds to the first run after a dependency change. Running `./ci rebuild-image` after dependency changes avoids this.

## Dependencies

### Runtime Dependencies

| Package | Purpose | Version Constraint |
|---------|---------|-------------------|
| click | CLI framework | >= 8.1 |

### Development Dependencies

| Package | Purpose | Version Constraint |
|---------|---------|-------------------|
| pytest | Test runner | >= 8.0 |
| pytest-cov | Coverage measurement | >= 6.0 |
| ruff | Linter and formatter | >= 0.9 |
| pyright | Static type checker | >= 1.1 |

### CI Script Dependencies (PEP 723 inline)

| Package | Purpose | Version Constraint |
|---------|---------|-------------------|
| click | CLI framework for CI commands | >= 8.1.0 |
| rich | Console output formatting | >= 13.0.0 |

### External Dependencies

| Dependency | Purpose | Notes |
|------------|---------|-------|
| Python >= 3.11 | Runtime | As specified in HLD |
| uv | Package management, PEP 723 script runner | Assumed installed on developer machines and in the Docker image |
| Git | Version control | Already in use |
| Docker | Container runtime for CI commands | Must be installed and running on developer machines |

## References

- [Dagent HLD](/architecture/hld/dagent/HLD.md) -- High-Level Design document
- [PEP 621](https://peps.python.org/pep-0621/) -- Storing project metadata in pyproject.toml
- [PEP 723](https://peps.python.org/pep-0723/) -- Inline script metadata
- [Hatchling](https://hatch.pypa.io/latest/) -- Build backend documentation
- [Click](https://click.palletsprojects.com/) -- CLI framework documentation
- [Rich](https://rich.readthedocs.io/) -- Console output library
- [Ruff](https://docs.astral.sh/ruff/) -- Linter and formatter
- [Pyright](https://microsoft.github.io/pyright/) -- Static type checker
- [uv](https://docs.astral.sh/uv/) -- Python package manager
- Reference CI script: `/home/svdh/code/bazel_test_sets/ci` -- established pattern for host-container delegation

## Implementation Priorities

1. **pyproject.toml + src/dagent/__init__.py + .gitignore** -- Create the minimal installable package. After this step, `uv sync` and `uv pip install -e .` work. Rationale: everything else depends on having a valid Python package.

2. **CLI stub (Click) + ir/ stub + smoke tests** -- Create `src/dagent/cli/__init__.py` with Click group, `src/dagent/ir/__init__.py` as empty stub, `tests/conftest.py` and `tests/test_smoke.py`. After this step, `dagent --version` works and `uv run pytest` passes. Rationale: validates the entry point and package structure.

3. **Tool configuration (ruff, pyright)** -- Add `[tool.ruff]` config to `pyproject.toml` and create `pyrightconfig.json`. After this step, `uv run ruff check src/ tests/` and `uv run pyright` pass. Rationale: tools must be configured before the CI script can invoke them.

4. **Dockerfile.devenv + CI script** -- Create `Dockerfile.devenv` and `./ci` script. After this step, `./ci check` and `./ci test` work. Rationale: the containerized environment must work before Git hooks can delegate to it.

5. **Git hooks + CLAUDE.md + ./ci setup** -- Create `.githooks/pre-commit`, `.githooks/pre-push`, and `CLAUDE.md`. Run `./ci setup` to activate hooks in this clone. After this step, commits and pushes are guarded by automated checks running in containers, and Claude Code knows how to use the project tooling. Rationale: this is the last step because it depends on the CI script and Docker image being functional.

All five priorities can reasonably be done in a single implementation pass since they are small and tightly coupled.

## Implementation Discoveries

[This section is populated during implementation as the team learns new things about
the design assumptions, API behaviors, performance characteristics, etc.
These discoveries inform future design revisions.]

## Open Questions

None. All questions have been resolved.

## Alternatives Considered

### Flat layout vs. src/ layout

**Flat layout** (`dagent/` at repo root):
- Simpler directory structure
- Common in smaller projects

**src/ layout** (`src/dagent/`):
- Prevents accidental imports of the development version
- Forces proper installation before testing
- Modern Python packaging best practice
- Recommended by most packaging tools

**Decision**: Use `src/` layout. The extra directory level is a minor inconvenience that prevents a class of subtle import bugs.

### Build backend: hatchling vs. setuptools vs. flit

- **setuptools**: The legacy default. Requires `setup.cfg` or `setup.py`. More complex configuration.
- **flit**: Minimal configuration but limited customization.
- **hatchling**: Modern, well-maintained, good `uv` integration, supports dynamic versioning from `__init__.py`, minimal boilerplate.

**Decision**: Use `hatchling`. It offers the right balance of simplicity and flexibility for this project.

### Formatter: ruff vs. black

- **Black**: The established standard Python formatter.
- **Ruff**: Includes a Black-compatible formatter alongside its linter. One tool instead of two. Faster.

**Decision**: Use Ruff for both linting and formatting. Reduces the number of tools to install and configure.

### Type checker: pyright vs. mypy

- **mypy**: The established Python type checker. Slower, more permissive defaults.
- **pyright**: Faster, stricter defaults, better IDE integration (used by Pylance in VS Code).

**Decision**: Use Pyright with strict mode. Starting strict on a greenfield project catches type issues early with minimal retrofitting cost.

### CI: GitLab CI vs. Git hooks

- **GitLab CI**: Server-side enforcement, runs automatically, visible in merge request UI. Requires CI workers.
- **Git hooks (pre-commit + pre-push)**: Runs locally, no infrastructure needed, faster feedback loop. No server-side enforcement.

**Decision**: Use Git hooks (two-layer model). The GitLab instance has no CI workers. A pre-commit hook runs `./ci check` (lint + typecheck) at commit time. A pre-push hook runs `./ci check` + `./ci test` before pushing. The trade-off is that enforcement relies on developer discipline (hooks can be bypassed with `--no-verify`).

### Build/test orchestration: Makefile vs. Docker-based CI script

- **Makefile**: Simple, widely understood, no Docker dependency. Tools run directly on the host with whatever versions are installed.
- **Docker-based CI script (./ci)**: Tools run in a container with pinned versions. Reproducible across machines. More complex setup (requires Docker). Host-container delegation pattern provides both isolation and ergonomics.

**Decision**: Use Docker-based CI script. The reproducibility guarantee is worth the Docker dependency. The CI script pattern (PEP 723 inline metadata, Click CLI, host-container delegation) is already proven in the codebase (`/home/svdh/code/bazel_test_sets/ci`). The `./ci shell` command provides a convenient escape hatch for interactive debugging.

### CLI framework: argparse vs. Click

- **argparse**: Standard library, no external dependency. Verbose for complex CLIs with subcommands.
- **Click**: Clean decorator-based API, built-in subcommand groups, testable with `CliRunner`, widely used.

**Decision**: Use Click. The Dagent CLI will grow to include many subcommands (`dagent run`, `dagent test`, `dagent init`, `dagent store`, etc.). Click's group-based architecture handles this cleanly and provides a better developer experience from the start. The single runtime dependency is an acceptable trade-off.
