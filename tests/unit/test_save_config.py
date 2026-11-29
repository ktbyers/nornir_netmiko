import pytest

from nornir_netmiko.tasks import netmiko_save_config
from tests.helpers import MockNetmikoDriver, check, verify_result


@pytest.mark.parametrize("cmd", [None, "", "write memory"], ids=["default", "empty", "custom"])
@pytest.mark.parametrize("confirm", [False, True])
def test_save_config_options(task_for, cmd, confirm):
    """Forward confirmation options and optional save commands, preserving output and changed status."""
    response = "yes" if confirm else ""
    caller = {"cmd": cmd} if cmd is not None else {}
    if confirm:
        caller.update(confirm=True, confirm_response=response)
    expected = {"confirm": confirm, "confirm_response": response}
    if cmd:
        expected["cmd"] = cmd
    output = object()
    connection = MockNetmikoDriver(("save_config", (), expected, output))
    task = task_for(connection)

    result = netmiko_save_config(task=task, **caller)

    verify_result(task, result, output=output, changed=True)
    connection.verify()


@pytest.mark.parametrize("cmd", ["", "write memory"], ids=["default", "custom"])
def test_save_config_failure(task_for, cmd):
    """Propagate save failures for both default and explicit commands."""
    error = OSError("save failed")
    expected = {"confirm": False, "confirm_response": ""}
    if cmd:
        expected["cmd"] = cmd
    connection = MockNetmikoDriver(("save_config", (), expected, error))
    with pytest.raises(OSError) as caught:
        netmiko_save_config(task=task_for(connection), cmd=cmd)
    check.assertIs(caught.value, error)
    connection.verify()
