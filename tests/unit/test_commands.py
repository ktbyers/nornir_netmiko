import pytest

from nornir_netmiko.tasks import netmiko_multiline, netmiko_send_command
from tests.helpers import MockNetmikoDriver, check, verify_result

COMMAND_CASES = [
    pytest.param(netmiko_send_command, "show status", "send_command", "text", id="command"),
    pytest.param(
        netmiko_send_command, "show status", "send_command", [{"state": "up"}], id="parsed"
    ),
    pytest.param(netmiko_multiline, ["one", "two"], "send_multiline", "output", id="strings"),
    pytest.param(netmiko_multiline, [["one", "response"]], "send_multiline", "", id="nested"),
    pytest.param(netmiko_multiline, [], "send_multiline", "", id="empty"),
]


@pytest.mark.parametrize(("run", "commands", "method", "output"), COMMAND_CASES)
@pytest.mark.parametrize("timing", [False, True], ids=["prompt", "timing"])
@pytest.mark.parametrize("enable", [False, True], ids=["no-enable", "enable"])
def test_command_dispatch(task_for, run, commands, method, output, timing, enable):
    """Select the command method, optionally enable first, and preserve arguments and output."""
    timing_options = {"use_timing": True} if timing else {}
    enable_options = {"enable": True} if enable else {}
    selected = f"{method}_timing" if timing else method
    options = {"read_timeout": 5}
    steps = [("enable", (), {}, None)] if enable else []
    connection = MockNetmikoDriver(*steps, (selected, (commands,), options, output))
    task = task_for(connection)
    command_arg = "command_string" if method == "send_command" else "commands"

    result = run(
        task=task, **{command_arg: commands}, **timing_options, **enable_options, **options
    )

    verify_result(task, result, output=output, changed=False)
    connection.verify()


@pytest.mark.parametrize(
    ("run", "command_args", "method"),
    [
        pytest.param(
            netmiko_send_command, {"command_string": "show status"}, "send_command", id="command"
        ),
        pytest.param(netmiko_multiline, {"commands": ["one"]}, "send_multiline", id="multiline"),
    ],
)
@pytest.mark.parametrize("stage", ["enable", "send"])
def test_command_failure_stops_dispatch(task_for, run, command_args, method, stage):
    """Propagate enable or send failures without performing subsequent operations."""
    error = OSError("device operation failed")
    if stage == "enable":
        steps = [("enable", (), {}, error)]
    else:
        steps = [("enable", (), {}, None), (method, tuple(command_args.values()), {}, error)]
    connection = MockNetmikoDriver(*steps)
    with pytest.raises(OSError) as caught:
        run(task=task_for(connection), enable=True, **command_args)
    check.assertIs(caught.value, error)
    connection.verify()
