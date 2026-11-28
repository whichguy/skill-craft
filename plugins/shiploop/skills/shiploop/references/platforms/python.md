# Python development

Return to the [guidance selector](../coding-guidance.md#select-guidance) when
the runtime or boundary changes. Use the supported interpreter and current
repository packaging, test, lint, and type-checking conventions. Define mutable
state ownership, iterator consumption, exception contracts, and resource
lifetime where callers can observe them. Use context managers or an appropriate
[cleanup stack](https://docs.python.org/3/library/contextlib.html#contextlib.ExitStack)
so partial setup releases acquired resources; avoid shared mutable defaults and
leaked test state.

Prefer argument-list subprocess APIs when a shell is unnecessary. Check status
and timeouts while preserving causal failure information. Async work must
preserve [cancellation](https://docs.python.org/3/library/asyncio-task.html#task-cancellation)
and bounded task ownership; cleanup must not silently turn failure into success.
Exercise representative malformed input, failure or cancellation paths, and
isolated temporary resources at the actual boundary.

Use parameterized or property/state-based tests when an invariant and independent
oracle justify them; do not mandate another framework for a few concrete cases.
Lint, types, and behavioral tests answer different questions. Review automated
fixes against the accepted contract, including empty inputs, error behavior, and
iterator side effects. An unsafe fix needs explicit review and relevant tests.

Place a module inside the repository's existing package, not beside it on the
import path. A module named like a standard-library or installed module (for
example `json.py`, `logging.py`) shadows it whenever that directory comes first
on the import path, as a script's own directory does. Mark module-private names
with a leading underscore and, where the package defines one, keep `__all__` to
the names consumers need.

## Testing

Exercise representative malformed input, failure or cancellation paths, and
isolated temporary resources (`tempfile.TemporaryDirectory`, isolated env) at the actual boundary. Use parameterized or property/state-based tests when an invariant and independent oracle justify them; do not mandate another framework for a few concrete cases.

Record a focused command with a reporter ShipLoop reads: `pytest -v` and `python -m unittest -v` print each test's
name with its outcome. Without `-v` they name only failing tests, so ShipLoop cannot read a passing one.

## Dependency directories

The test stage's base run and mutation check work in a copy that holds only tracked files. ShipLoop links each
directory below in from the checkout when it is there, so a runner installed in it can start. List only directories a
command reads as input, never build output.

- `.venv`
- `venv`

## Tool state

Tools write their own files inside the project: `__pycache__/` and `*.pyc`, a virtual environment (`.venv/`), and
runner caches (`.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`). All belong in `.gitignore`; unignored, they change on
every run and read as product changes to ShipLoop's checks.
