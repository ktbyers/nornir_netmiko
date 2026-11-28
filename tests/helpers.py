import os
import signal
import subprocess

from unittest import TestCase
from unittest.mock import create_autospec

from netmiko import BaseConnection, ConnectHandler, file_transfer

check = TestCase()


class MockNetmikoDriver:
    """Autospecced Netmiko connection with explicit, ordered operation expectations.

    No real driver is instantiated. The installed driver's methods and signatures
    constrain calls before the expected sequence is checked. Use a specific driver
    spec when exercising platform-specific options (for example Juniper commit).
    """

    def __init__(self, *steps, driver_class=BaseConnection):
        self.steps = list(steps)
        self.mock = create_autospec(spec=driver_class, instance=True, spec_set=True)
        for name, _, _, _ in steps:
            # Looking up the method also rejects misspelled expectations at setup.
            method = getattr(self.mock, name)
            method.side_effect = self._operation(name=name)

    def _operation(self, *, name):
        def operation(*args, **kwargs):
            check.assertTrue(self.steps, msg=f"Unexpected device operation: {name}")
            expected, expected_args, expected_kwargs, outcome = self.steps.pop(0)
            check.assertEqual((name, args, kwargs), (expected, expected_args, expected_kwargs))
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        return operation

    def __getattr__(self, name):
        method = getattr(self.mock, name)
        if name not in {step[0] for step in self.steps}:
            # Real but unconfigured methods must not silently return another Mock.
            raise AssertionError(f"Unexpected device operation: {name}")
        return method

    def verify(self):
        check.assertEqual(self.steps, [], msg="Expected device operations were not called")


def mock_connect_handler(*, return_value=None, side_effect=None):
    """Replace the external factory, never the plugin's open implementation.

    ConnectHandler accepts arbitrary arguments, so callers must still assert the
    complete forwarded parameter dictionary. No real connection is constructed.
    """
    connection = MockNetmikoDriver() if return_value is None else return_value
    return create_autospec(
        spec=ConnectHandler, spec_set=True, return_value=connection, side_effect=side_effect
    )


def mock_file_transfer(*, return_value=None, side_effect=None):
    """Use Netmiko's actual transfer signature without invoking SCP or a device."""
    if return_value is None and side_effect is None:
        raise ValueError("Configure a transfer result or exception explicitly")
    return create_autospec(
        spec=file_transfer, spec_set=True, return_value=return_value, side_effect=side_effect
    )


def communicate_with_timeout(process, *, timeout):
    """Collect output from a POSIX process started with start_new_session=True.

    Kill the entire group on timeout, including descendants holding output pipes,
    then reap the direct child. Keep the timeout as a test failure with diagnostics.
    """
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            # The group may have exited between the timeout and cleanup.
            pass
        stdout, stderr = process.communicate()
        error.output = stdout
        error.stderr = stderr
        raise
    return subprocess.CompletedProcess(
        args=process.args, returncode=process.returncode, stdout=stdout, stderr=stderr
    )


def verify_result(task, result, *, output, changed):
    task.host.get_connection.assert_called_once_with("netmiko", task.nornir.config)
    check.assertIs(result.host, task.host)
    check.assertIs(result.result, output)
    check.assertIs(result.changed, changed)
    check.assertFalse(result.failed)
