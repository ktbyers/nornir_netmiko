import pytest
from netmiko.juniper import JuniperSSH

from nornir_netmiko.tasks import netmiko_commit
from tests.helpers import MockNetmikoDriver, check, verify_result


@pytest.mark.parametrize("in_config", [False, True], ids=["normal-mode", "config-mode"])
def test_commit_cleanup(task_for, in_config):
    """Forward commit options, exit config mode only when needed, and mark the result changed."""
    output = object()
    options = {"comment": "test commit", "confirm": True}
    steps = [("commit", (), options, output), ("check_config_mode", (), {}, in_config)]
    if in_config:
        steps.append(("exit_config_mode", (), {}, None))
    connection = MockNetmikoDriver(*steps, driver_class=JuniperSSH)
    task = task_for(connection)

    result = netmiko_commit(task=task, **options)

    verify_result(task, result, output=output, changed=True)
    connection.verify()


@pytest.mark.parametrize("operation", ["commit", "check_config_mode", "exit_config_mode"])
def test_commit_failure_stops_cleanup(task_for, operation):
    """Propagate failures at each commit/cleanup stage and stop subsequent operations."""
    error = OSError(f"{operation} failed")
    steps = []
    for method, outcome in [
        ("commit", "done"),
        ("check_config_mode", True),
        ("exit_config_mode", None),
    ]:
        steps.append((method, (), {}, error if method == operation else outcome))
        if method == operation:
            break
    connection = MockNetmikoDriver(*steps)
    with pytest.raises(OSError) as caught:
        netmiko_commit(task=task_for(connection))
    check.assertIs(caught.value, error)
    connection.verify()
