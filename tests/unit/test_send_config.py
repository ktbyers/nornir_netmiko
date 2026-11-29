from unittest.mock import Mock

import pytest

from nornir_netmiko.tasks import netmiko_send_config
from tests.helpers import MockNetmikoDriver, check, verify_result


@pytest.mark.parametrize(
    ("inputs", "method", "expected"),
    [
        pytest.param(
            {"config_commands": ["description test"]},
            "send_config_set",
            {"config_commands": ["description test"]},
            id="commands",
        ),
        pytest.param(
            {"config_file": "config.txt"},
            "send_config_from_file",
            {"config_file": "config.txt"},
            id="file",
        ),
        pytest.param(
            {"config_commands": [], "config_file": "config.txt"},
            "send_config_from_file",
            {"config_file": "config.txt"},
            id="empty-commands",
        ),
        pytest.param(
            {"config_commands": ["description test"], "config_file": "unused.txt"},
            "send_config_set",
            {"config_commands": ["description test"]},
            id="commands-win",
        ),
    ],
)
@pytest.mark.parametrize("enable", [None, True, False], ids=["default", "enable", "no-enable"])
def test_config_dispatch(task_for, inputs, method, expected, enable):
    """Select command-list or file configuration with correct precedence, enable behavior, and output."""
    output = object()
    kwargs = {} if enable is None else {"enable": enable}
    steps = [] if enable is False else [("enable", (), {}, None)]
    connection = MockNetmikoDriver(*steps, (method, (), {**expected, "read_timeout": 5}, output))
    task = task_for(connection)
    task.is_dry_run = Mock(return_value=False)

    result = netmiko_send_config(task=task, **inputs, **kwargs, read_timeout=5)

    task.is_dry_run.assert_called_once_with(None)
    verify_result(task, result, output=output, changed=True)
    connection.verify()


@pytest.mark.parametrize(
    "inputs",
    [{}, {"config_commands": []}, {"config_file": ""}],
    ids=["missing", "empty-list", "empty-file"],
)
def test_config_rejects_no_input(task_for, inputs):
    """Reject missing or empty configuration inputs after the current enable step."""
    connection = MockNetmikoDriver(("enable", (), {}, None))
    task = task_for(connection)
    task.is_dry_run = Mock(return_value=False)
    with pytest.raises(ValueError, match="^Must specify either config_commands or config_file$"):
        netmiko_send_config(task=task, **inputs)
    connection.verify()


@pytest.mark.parametrize("stage", ["enable", "commands", "file"])
def test_config_failure_stops_dispatch(task_for, stage):
    """Propagate enable or configuration failures without continuing execution."""
    error = OSError("config operation failed")
    inputs = (
        {"config_file": "config.txt"}
        if stage == "file"
        else {"config_commands": ["description test"]}
    )
    steps = [("enable", (), {}, error if stage == "enable" else None)]
    if stage != "enable":
        method = "send_config_from_file" if stage == "file" else "send_config_set"
        steps.append((method, (), inputs, error))
    connection = MockNetmikoDriver(*steps)
    task = task_for(connection)
    task.is_dry_run = Mock(return_value=False)
    with pytest.raises(OSError) as caught:
        netmiko_send_config(task=task, **inputs)
    check.assertIs(caught.value, error)
    connection.verify()
