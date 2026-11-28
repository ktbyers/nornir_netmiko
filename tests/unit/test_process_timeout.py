import os
import signal
import subprocess
import time

import pytest

from tests.helpers import check, communicate_with_timeout


def test_process_success_preserves_output_and_status():
    with subprocess.Popen(
        ["/bin/bash", "-c", "printf output; printf error >&2; exit 7"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        result = communicate_with_timeout(process, timeout=5)
    check.assertEqual(result.returncode, 7)
    check.assertEqual(result.stdout, "output")
    check.assertEqual(result.stderr, "error")


def test_timeout_kills_descendant_and_reaps_parent(tmp_path):
    # The child ignores TERM and deliberately closes output pipes: merely killing
    # the parent would return promptly but leave this child running.
    with subprocess.Popen(
        [
            "/bin/bash",
            "-c",
            "trap '' TERM; sleep 60 >/dev/null 2>&1 & echo $!; echo ready >&2; wait",
        ],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        try:
            with pytest.raises(subprocess.TimeoutExpired) as caught:
                communicate_with_timeout(process, timeout=0.5)
            child_pid = int(caught.value.output.strip())
            check.assertEqual(process.returncode, -signal.SIGKILL)
            check.assertIn("ready", caught.value.stderr)
            # Orphaned zombies can persist briefly before init reaps them. They
            # are terminated, not live descendants. ps works on Linux and macOS.
            deadline = time.monotonic() + 3
            while True:
                listing = subprocess.run(
                    ["/bin/ps", "-eo", "pid=,stat="],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=5,
                )
                states = {
                    int(pid): state
                    for pid, state in (
                        line.split(maxsplit=1) for line in listing.stdout.splitlines()
                    )
                }
                state = states.get(child_pid)
                if state is None or state.startswith("Z"):
                    break
                if time.monotonic() >= deadline:
                    check.fail(f"Child {child_pid} survived timeout: {state}")
                time.sleep(0.05)
        finally:
            # Also clean up if a deliberately broken helper is under mutation test.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
