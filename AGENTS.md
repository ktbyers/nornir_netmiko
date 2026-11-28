# nornir_netmiko development and testing rules

## Scope and tooling

- Support Python 3.11–3.15. Runtime minimums are Netmiko 4.8.0 and Nornir 3.5.0;
  do not add upper bounds to either dependency without approval.
- Use uv for environments, dependencies, builds, and execution. Declare tools in
  `pyproject.toml`, regenerate `uv.lock` after dependency changes, and include both
  files in the change. Do not use unmanaged global tool installations.
- Use `uv sync --locked` for setup. `--locked` checks lockfile consistency;
  `--frozen` uses the existing lockfile without checking it against project metadata.
- Preserve the package's public exports and Nornir connection entry point.
- Use named arguments for calls with multiple parameters where the API permits it.

## Required checks

Run from this repository:

```bash
./tests.sh
```

This runs:

```bash
uv run --frozen ruff format --check .
uv run --frozen ruff check .
uv run --frozen mypy ./nornir_netmiko/
uv audit --locked
uv run --locked pytest --cov=nornir_netmiko --cov-branch --cov-report=term-missing --cov-fail-under=100
```

- Ruff formats at 100 columns and targets Python 3.11. Preserve lint selections
  `E4`, `E7`, `E9`, `F`, and security rules `S`.
- Preserve the explicit mypy settings in `pyproject.toml`: typed definitions and
  calls, checked untyped bodies, no unspecified generics, strict optional checks,
  and warnings for unused ignores, redundant casts, and returning Any. Do not
  weaken these settings or add module exclusions to make checks pass.
- `uv audit --locked` must pass without unapproved ignores or dependency overrides.
  Investigate the dependency path and compatible fixes for reported vulnerabilities.
- Require 100% package statement and branch coverage without exclusions. Coverage
  is not a substitute for testing behavior or mutation validation.
- Tests use `unittest.TestCase` assertion methods under pytest; these avoid Ruff
  S101 without disabling security linting or relying on removable `assert` statements.
- Report what actually ran, failures, environment limitations, and remaining work.
  Never claim hosted CI or platform checks ran when only local tests were executed.

## Testing principles

See `testing-plan.md` for the per-plugin and per-task behavioral inventory.

- **No live-device testing.** No lab or production device access. Mock device-facing
  dependencies. Use synthetic credentials, temporary files, and deterministic data.
- Mocks are permitted for collaborators, but never mock the actual item under test.
  Invoke the real task/plugin implementation; no "true is true" tests that merely
  confirm a mock's configured answer.
- Assert exact delegation, arguments, output, host association, changed/failure
  flags, operation order, and absence of unintended operations. Test failure paths,
  defaults, explicit overrides, empty inputs, and branch boundaries.
- Keep expected behavior independent of production constants and implementation
  logic. Validate doubles against real dependency interfaces where practical; a
  recording double alone does not prove compatibility with Netmiko signatures.
- Unit tests may mock Nornir collaborators. Integration tests must use real Nornir
  discovery, inventory inheritance, execution, connection reuse, cleanup, dry-run
  handling, and result aggregation for the behavior they claim to cover.
- Validate wheels and wheels rebuilt from sdists in clean environments outside the
  checkout. Check exports, installed file contents, dependency metadata, version,
  and actual entry-point discovery. Do not let editable installs mask missing files.
- Restore registries and other global state, close connections, and avoid ordering
  dependencies. Fail immediately on unexpected device operations.
- The socket guard is defense in depth, not a sandbox: it does not protect imports
  before fixture setup or subprocesses. Package installation/builds can access
  registries; "no-device" does not mean fully network-isolated execution.
- Use subprocess argument lists or fixed, reviewed shell commands; never interpolate
  untrusted input into shell commands. Handle timeouts and child-process cleanup.
- **No bypasses without explicit approval from the repository owner.** This includes
  `noqa`, new type ignores, lint suppressions, coverage/mutation exclusions,
  `skip`/`skipif`/`xfail`, disabled tests, reduced thresholds, audit ignores,
  swallowed failures, and CI `continue-on-error`. Record approved exceptions with
  rationale, scope, and removal conditions. Do not silently accept survivors.

## Mutation validation: performed by the AI agent

Mutation testing is a required part of the agent's testing work, not a repository
runner or GitHub Actions job. **Do not add `run_mutations.py`, a replacement runner,
mutation catalogs/probe scripts, or a mutation CI job.** `tests.sh` does not perform
mutation validation for you.

1. Establish a passing baseline. For each new or changed test, including each
   parameterized scenario, identify a real production fault its assertions should
   detect. Apply this to unit, integration, and packaging tests, not just happy paths.
   When implementing or reviewing the whole suite, validate all test categories.
2. Make a temporary, deliberate change to the real implementation—not the mock or
   assertion. Prefer an isolated temporary checkout containing current uncommitted
   work. Never overwrite the user's unrelated edits with a reset or checkout.
3. Exercise removed calls, incorrect arguments, wrong method selection, inverted
   guards, precedence changes, incorrect output/host/changed flags, swallowed errors,
   and operation ordering as applicable. One meaningful fault may validate multiple
   tests, but document which cases actually detect it.
4. Run the relevant tests against each isolated mutation and inspect the failure.
   Verify the mutated copy is what Python imported. A kill requires an assertion or
   expected-error check detecting the intended behavioral defect. Syntax errors,
   collection/setup failures, timeouts, crashes, or missing tools are not kills.
   Investigate unexpected errors even if another test detects the same mutation.
5. For packaging tests, introduce broken metadata, exports, entry points, or missing
   packaged files; rebuild and install the mutated artifact. Testing an unchanged
   installed wheel does not validate a source mutation.
6. For surviving mutations, run the broader suite to rule out incorrect selection,
   then strengthen the tests or explain the suspected equivalence and seek approval.
   Do not exclude mutants or weaken expectations to obtain a pass.
7. Keep all device-facing dependencies mocked throughout. Do not introduce live
   access as part of mutation validation. Do not leave mutations in the worktree.
8. Restore the exact original implementation after each mutation and rerun the
   clean suite at the end. Include a concise fault-to-test report in the handoff:
   mutation, detecting test/cases, outcome, any survivors, and restoration status.
   Do not claim an exhaustive mutation score from a small sample.

## GitHub Actions

The workflow is `.github/workflows/commit.yaml`, triggered on pushes and PRs:

- Ubuntu 24.04, Python 3.12: Ruff lint/format, mypy, and `uv audit`.
- Ubuntu 24.04, Python 3.11–3.15: unit and offline Nornir integration tests.
- macOS 15 Intel, Python 3.15: unit/integration tests.
- macOS 26, Python 3.12 and 3.15: unit/integration tests.
- Ubuntu/Python 3.12: 100% coverage and clean wheel/sdist installation tests.
- Separate minimum-dependency (Python 3.11) and latest-compatible (Python 3.15)
  checks. These intentionally resolve independent environments, not the frozen
  baseline; they must not rewrite the committed lockfile.

Keep actions pinned to full commit SHAs with version comments. Current actions
are checkout v7.0.1 and setup-uv v8.2.0. Do not add unpinned actions. Prefer minimal
workflow permissions and no persisted checkout credentials; never expose secrets
to untrusted PR code. Keep all checks fail-closed and report CI limitations honestly.
