# Testing plan

## Scope and status

This document describes the offline test suite and the rules for maintaining it.
`tests.sh` runs static checks, dependency auditing, and pytest with statement and
branch coverage. Agents separately perform mutation validation following
`AGENTS.md`. GitHub Actions defines checks for the supported platform matrix and
minimum/latest-compatible runtime dependencies.

The behavioral inventory below describes the implemented test cases, not proof
that every possible input or driver is supported. Testing and mutation rules are
ongoing requirements; they do not imply that every possible mutation has been run.

Supported Python versions are 3.11–3.15. Runtime dependency minimums are Netmiko
4.8.0 and Nornir 3.5.0, without upper bounds.

All behavioral tests run without live devices. No device access or real credentials
are required, including for mutation validation. The socket guard is defense in
depth, not a network sandbox; dependency installation and auditing can access
package registries and vulnerability services.

## Non-negotiable principles

1. **Exercise the real subject under test.** Never mock or replace a task function,
   connection plugin method, public export, or registration mechanism when that is
   the behavior being tested. Tests must fail when the real implementation breaks.
2. **Mocks are allowed for dependencies, not the subject under test.** Unit tests
   may mock Nornir collaborators, Netmiko's connection factory or file-transfer
   function, and connection methods. Patch dependencies at their lookup locations
   and invoke the real task or plugin method. Never replace that method and then
   assert its configured mock return value: no "true is true" tests.
3. Define the subject of each test explicitly. For a task unit test,
   `Host.get_connection` or `Task.is_dry_run` may be mocked to provide inputs;
   assertions must validate the task's actual dispatch, forwarding, guards, and
   result construction. For Nornir integration tests, use real inventory,
   configuration, host, execution, and result objects, register the real plugin,
   and replace only device-facing dependencies. Do not mock the lifecycle or
   discovery behavior the integration test claims to verify.
4. Assert meaningful behavior: exact arguments, output values and identity where
   relevant, host association, change/failure flags, call count, ordering, and
   absence of prohibited side effects. Mere successful execution is insufficient.
5. Cover successful, unsuccessful, boundary, and exceptional paths. Expected
   behavior comes from the public contract, not from copying implementation logic
   into the test. Ambiguous behavior must be reviewed rather than silently frozen.
6. **Mutation validation applies to every test category.** Coverage alone does not
   demonstrate that assertions detect defects. See the mutation policy below.
7. **No bypasses without explicit approval from the repository owner.** Do not add
   `noqa`, new type-checker suppressions, coverage exclusions, mutation exclusions,
   `skip`/`skipif`/`xfail`, disabled tests, reduced thresholds, ignored audit
   findings, `continue-on-error`, or swallowed failures to make checks pass.
   Equivalent-mutant exemptions also require approval. Record any approved
   exception, its rationale, scope, and removal conditions in the repository.
8. Keep tests deterministic, isolated, and readable. Use `tmp_path` for local
   files, restore plugin registry changes, close connections, avoid global state
   leakage, and never depend on test ordering or real credentials.
9. Never connect to network devices. Replace device-facing dependencies in every
   suite and mutation run. Use clearly synthetic credentials when testing argument
   forwarding; keep real credentials out of fixtures, logs, and artifacts.

## Test structure and fixtures

Test layout:

```text
tests/
  conftest.py
  helpers.py
  unit/
    test_boundary_mocks.py
    test_mock_driver.py
    test_connection.py
    test_commit.py
    test_file_transfer.py
    test_commands.py
    test_save_config.py
    test_send_config.py
    test_task_acquisition.py
  integration/
    test_nornir_lifecycle.py
```

- `MockNetmikoDriver` in `tests/helpers.py` wraps an autospecced `BaseConnection`,
  checking expected call order, arguments, return values, and exceptions. Unknown
  and unconfigured methods fail. Commit-option tests use a `JuniperSSH` spec because
  the base class's `commit()` signature does not accept those options.
- `mock_connect_handler` returns a mock driver or a configured result/error.
  ConnectHandler's permissive signature still requires exact argument assertions.
  `mock_file_transfer` enforces the real function signature and requires an explicit
  result or side effect. Both replace dependencies at this package's lookup sites.
- Helper tests verify method/signature rejection, call recording, output identity,
  and configured errors. Autospec checks signatures, not types or real device behavior;
  `**kwargs` remains permissive. Doubles must not duplicate the logic under test.
- Unit tests may invoke real task functions with mocked Nornir collaborators.
  Assert the real function's results and interactions, not just mock setup.
- Integration tests build minimal real Nornir inventories and execute tasks through
  `Nornir.run`. Assert actual Nornir failure results and underlying exceptions when
  the runner captures them; do not assume every error escapes `Nornir.run` directly.
- Parameterize independent cases with descriptive IDs. Keep expected mapping
  tables independent of production constants so changing the implementation does
  not change both the input and oracle.

## Behavioral test inventory

### Connection plugin

- Forward host, username, password, and port unchanged, including `None` values.
- Check each platform mapping independently: `ios`, `nxos`, `nxos_ssh`, `eos`,
  `junos`, and `iosxr`. Unknown platform names pass through unchanged; `None`
  omits `device_type`.
- Verify absent and empty extras, extra-only parameters, and extras overriding
  base parameters, mapped device type, and SSH configuration. Caller dictionaries
  must not be modified.
- Cover missing configuration, configuration without an `ssh` attribute, and
  a real Nornir `Config` with an SSH config file, without patching `Netmiko.open`.
- Confirm the factory is called once with the complete expected dictionary, and
  the exact returned connection is stored.
- Confirm `close` disconnects that connection once. Check factory and disconnect
  failures remain visible rather than producing false success.

### Shared task contracts

For every task:

- Verify acquisition of the `netmiko` connection with the correct configuration.
  Unit tests may mock acquisition; integration tests exercise real Nornir connection
  management with device-facing dependencies replaced.
- Associate results with the correct host and preserve the delegated output.
- Verify the defaults and explicit options exercised by each task's tests, and
  reject unexpected boundary calls.
- Check exceptions from connection acquisition and delegated operations. A failed
  operation must not become a successful `Result` or trigger later operations.
- Assert changed flags: command and multiline tasks remain unchanged; successful
  commit/save/config tasks mark changed; file transfer uses the transfer outcome.

### `netmiko_send_command`

- Exercise timing/non-timing selection crossed with enable on/off, including
  defaults. Assert enable happens before sending, exactly once when requested.
- Forward command and keyword arguments unchanged; never call the alternate method.
- Preserve a text result and a structured list-of-dictionaries result. Empty command
  results are not currently a separate test case.
- On enable failure, do not send a command; on non-timing send failure, expose the
  error. Timing-method failures are not separately parameterized.

### `netmiko_multiline`

- Cover timing/non-timing dispatch with enable requested or left at its false
  default, as for command execution. Explicit false overrides are not separate cases.
- Forward string sequences and nested command/response lists without flattening
  or modification. Include empty input to verify delegation, not invented policy.
- Preserve output (including empty strings), verify ordering, and exercise enable
  and non-timing send failures.

### `netmiko_send_config`

- Cover command-list and file dispatch, forwarded keywords, and enable default/on/off.
- Verify a nonempty command list takes precedence when both inputs are provided.
- Exercise empty lists, empty filenames, and missing inputs; check the expected
  `ValueError` when neither usable input is provided.
- Cross global Nornir dry-run true/false with task override `None`/true/false.
  Effective dry-run must fail without enable or configuration commands.
- Record that connection acquisition currently precedes dry-run validation, and
  enable currently precedes missing-input validation. Do not claim these cases
  have zero connection activity; review any proposed ordering change explicitly.
- Verify exactly one configuration method is called and successful results have
  `changed=True`; expose enable and configuration failures.

### `netmiko_commit`

- Forward the tested `comment` and `confirm` commit options using the Juniper spec,
  and preserve the returned output.
- Assert order: commit, check configuration mode, and conditionally exit mode.
- Cover both mode states, including no exit call when already outside config mode.
- Expose failures at each stage; do not continue after a failed stage.

### `netmiko_save_config`

- With a nonempty command, forward it; with the default/empty command, omit `cmd`
  so Netmiko's own default remains effective.
- Forward confirmation flag and response exactly for both command branches.
- Preserve output, mark successful results changed, and expose failures.

### `netmiko_file_transfer`

- Forward the exact connection supplied by task connection acquisition, source,
  destination, and extra options to the mocked Netmiko transfer dependency.
- Default direction to `put`; preserve explicit `get` and `put`.
- Exercise all combinations of `file_exists`, `file_verified`, and
  `file_transferred`, with MD5 verification enabled and disabled.
- Verify normal validity is existence AND verification; when `disable_md5=True`,
  validity depends only on existence. Include omitted and explicit false settings.
- Check the identity-sensitive `is True` branch with a non-boolean truthy value
  as a characterization case; do not present that value as supported public API.
- Assert `changed` is independent of validity and follows `file_transferred`.
- Expose transfer exceptions and malformed transfer results rather than claiming
  success. Use deliberately contradictory flags to catch boolean substitutions.

## Integration tests

### Offline Nornir integration

Use real Nornir and this package's real plugin, replacing only the network factory:

- Automatic plugin discovery and acquisition under connection name `netmiko`.
- Host/group/default inventory inheritance and connection-option extras reaching
  the factory through the complete Nornir path.
- Connection reuse across multiple tasks and real Nornir-driven cleanup.
- Multiple hosts with distinct outputs, failures, credentials, and connections;
  verify isolation and aggregation without order-dependent assertions.
- Real dry-run propagation and failed-host/result behavior.

Wheel/sdist build and installation checks are outside this test suite and CI.

## Mutation policy: all test categories

Mutation testing changes production behavior and requires tests to detect the
change. Do not mutate assertion code instead of validating the implementation.

1. The AI agent performs temporary mutations directly as part of testing, following
   `AGENTS.md`. There is no repository mutation runner, catalog, or mutation CI job.
2. Establish a passing baseline before mutation. For new or changed tests, validate
   each scenario against a meaningful fault; when reviewing the whole suite, cover
   all test categories. Use temporary copies containing current work, preserve
   unrelated edits, and never leave mutations in the worktree.
3. Every behavioral test or parameterized scenario must have a documented fault
   it is intended to detect. Maintain a test-to-fault mapping in the mutation
   report; do not mistake one aggregate mutation score for proof of every test's
   sensitivity. Redundant tests may share the same fault.
4. Run the relevant tests against each isolated mutant, with a full-suite pass to
   check survivors where test selection could have missed a dependency. Mutations
   must actually reach the imported implementation, not an unmodified editable
   install or cached artifact.
5. Include boundary-value changes, removed calls, wrong method selection, argument
   omission/replacement, reversed precedence, boolean changes, result/host changes,
   altered flags, swallowed exceptions, and reordered operations.
6. Apply mutation validation to unit and offline integration tests, keeping
   device-facing dependencies replaced. Mutate the actual subject under test:
   task/plugin code for behavior tests, or the helper implementation when the
   helper itself is being tested. Never mutate assertions or configure a mock to
   manufacture a failure in place of changing the subject's behavior.
7. Count faults as detected only when a meaningful assertion or expected-error
   check fails. Collection/setup errors, timeouts, syntax errors, and tool crashes
   are not kills. Investigate unexpected errors even if other tests detect the fault.
8. Target detection of every non-equivalent, valid mutant. Each survivor requires
   stronger tests or a documented equivalence investigation. Exclusions, accepted
   survivors, or threshold reductions require explicit owner approval.
9. Report the mutation, affected scenarios, detecting tests, outcomes, restoration
   status, and any survivors in the agent's handoff. No suppressions without approval.

## Tooling, CI, and local execution

- Keep Ruff security rules (`S`), formatting, mypy, and `uv audit --locked` mandatory.
  Tests use `unittest.TestCase` assertion methods with pytest so assertions remain
  active without disabling Ruff S101.
- `tests.sh` and the coverage CI job require 100% statement and branch coverage
  of the package. Any unreachable path requires review, not a coverage exclusion.
- CI is configured to run unit/integration tests on Ubuntu 24.04 Python 3.11–3.15,
  macOS 15 Intel Python 3.15, and macOS 26 Python 3.12/3.15. No real network devices
  are needed. The Ubuntu/Python 3.12 coverage job requires 100% package coverage.
- Mutation validation is agent-driven, not a CI job. Windows is not currently in CI.
- CI runs the unit and integration tests against Netmiko 4.8.0 and Nornir 3.5.0,
  and separately against the latest compatible dependencies. These runs use
  isolated environments and do not write to `uv.lock`.
- Actions are SHA-pinned; the workflow sets `contents: read` and disables checkout
  credential persistence. Preserve these settings. Install coverage tools through
  declared development dependencies and the lockfile, not unmanaged global tools.

## Run locally

From the repository root, run the complete suite with Bash and uv:

```bash
./tests.sh
```

To run only the offline behavior tests:

```bash
uv run --locked pytest tests/unit tests/integration
```

Agents must additionally perform mutation validation according to `AGENTS.md`,
restore the original implementation, and rerun the clean suite. `tests.sh` alone
is not evidence that the agent performed this additional validation.
