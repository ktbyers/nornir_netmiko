import pytest

from nornir_netmiko.tasks import (
    netmiko_commit,
    netmiko_file_transfer,
    netmiko_multiline,
    netmiko_save_config,
    netmiko_send_command,
    netmiko_send_config,
)
from tests.helpers import check


@pytest.mark.parametrize(
    ("run", "kwargs"),
    [
        pytest.param(netmiko_commit, {}, id="commit"),
        pytest.param(
            netmiko_file_transfer, {"source_file": "source", "dest_file": "dest"}, id="transfer"
        ),
        pytest.param(netmiko_multiline, {"commands": ["one"]}, id="multiline"),
        pytest.param(netmiko_save_config, {}, id="save"),
        pytest.param(netmiko_send_command, {"command_string": "show status"}, id="command"),
        pytest.param(netmiko_send_config, {"config_commands": ["description test"]}, id="config"),
    ],
)
def test_task_propagates_acquisition_failure(task_for, run, kwargs):
    """Each task requests the netmiko connection and propagates acquisition failures unchanged."""
    error = OSError("acquisition failed")
    task = task_for(None)
    task.host.get_connection.side_effect = error
    with pytest.raises(OSError) as caught:
        run(task=task, **kwargs)
    check.assertIs(caught.value, error)
    task.host.get_connection.assert_called_once_with("netmiko", task.nornir.config)
