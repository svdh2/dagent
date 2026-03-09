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
