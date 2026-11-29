from unittest.mock import call

import pytest
from nornir import InitNornir
from nornir.core.plugins.connections import ConnectionPluginRegister

from nornir_netmiko.connections import Netmiko
from nornir_netmiko.connections import netmiko as connection_module
from nornir_netmiko.tasks import netmiko_send_command, netmiko_send_config
from tests.helpers import MockNetmikoDriver, check, mock_connect_handler


@pytest.fixture
def nornir_inventory(tmp_path, monkeypatch):
    monkeypatch.setattr(ConnectionPluginRegister, "available", {})
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text(
        """east:
  hostname: east.invalid
  groups: [routers]
  connection_options:
    netmiko:
      extras:
        conn_timeout: 3
west:
  hostname: west.invalid
  username: west-user
  groups: [routers]
""",
        encoding="utf-8",
    )
    groups = tmp_path / "groups.yaml"
    groups.write_text("routers:\n  platform: ios\n  username: group-user\n", encoding="utf-8")
    defaults = tmp_path / "defaults.yaml"
    defaults.write_text("port: 2222\npassword: synthetic\n", encoding="utf-8")

    def make(*, dry_run=False):
        return InitNornir(
            dry_run=dry_run,
            inventory={
                "plugin": "SimpleInventory",
                "options": {
                    "host_file": str(hosts),
                    "group_file": str(groups),
                    "defaults_file": str(defaults),
                },
            },
            runner={"plugin": "serial"},
            logging={"enabled": False},
            ssh={"config_file": "test-ssh.conf"},
        )

    return make


def test_discovery_inheritance_reuse_failures_and_cleanup(nornir_inventory, monkeypatch):
    """Exercise real Nornir discovery, inventory inheritance, reuse, failed-host tracking, and cleanup."""
    error = OSError("west failed")
    east = MockNetmikoDriver(
        ("send_command", ("show status",), {}, "east output"),
        ("send_command", ("show status",), {}, "east reused"),
        ("disconnect", (), {}, None),
    )
    west = MockNetmikoDriver(
        ("send_command", ("show status",), {}, error),
        ("disconnect", (), {}, None),
    )
    devices = {"east.invalid": east, "west.invalid": west}
    factory = mock_connect_handler(side_effect=lambda **kwargs: devices[kwargs["host"]])
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)

    with nornir_inventory() as nr:
        check.assertIs(ConnectionPluginRegister.get_plugin("netmiko"), Netmiko)
        first = nr.run(task=netmiko_send_command, command_string="show status")
        check.assertEqual(set(first), {"east", "west"})
        check.assertEqual(first["east"][0].result, "east output")
        check.assertIs(first["east"][0].host, nr.inventory.hosts["east"])
        check.assertFalse(first["east"].failed)
        check.assertTrue(first["west"].failed)
        check.assertIs(first["west"][0].exception, error)
        check.assertEqual(nr.data.failed_hosts, {"west"})
        second = nr.run(task=netmiko_send_command, command_string="show status")
        check.assertEqual(set(second), {"east"})
        check.assertEqual(second["east"][0].result, "east reused")

    shared = {
        "port": 2222,
        "password": "synthetic",
        "device_type": "cisco_ios",
        "ssh_config_file": "test-ssh.conf",
    }
    factory.assert_has_calls(
        [
            call(host="east.invalid", username="group-user", conn_timeout=3, **shared),
            call(host="west.invalid", username="west-user", **shared),
        ],
        any_order=True,
    )
    check.assertEqual(factory.call_count, 2)
    for device in devices.values():
        device.verify()
    for host in nr.inventory.hosts.values():
        check.assertEqual(host.connections, {})


@pytest.mark.parametrize(
    ("global_dry_run", "override", "expected_failure"),
    [
        (False, None, False),
        (True, None, True),
        (False, False, False),
        (True, False, False),
        (False, True, True),
        (True, True, True),
    ],
)
def test_nornir_dry_run(nornir_inventory, monkeypatch, global_dry_run, override, expected_failure):
    """Honor global and task dry-run settings, rejecting effective dry runs before configuration."""
    commands = ["description test"]
    steps = (
        []
        if expected_failure
        else [
            ("enable", (), {}, None),
            ("send_config_set", (), {"config_commands": commands}, "configured"),
        ]
    )
    device = MockNetmikoDriver(*steps, ("disconnect", (), {}, None))
    factory = mock_connect_handler(return_value=device)
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)

    with nornir_inventory(dry_run=global_dry_run).filter(name="east") as nr:
        result = nr.run(task=netmiko_send_config, config_commands=commands, dry_run=override)[
            "east"
        ][0]
        check.assertIs(result.failed, expected_failure)
        if expected_failure:
            check.assertIsInstance(result.exception, ValueError)
            check.assertEqual(str(result.exception), "netmiko_send_config does not support dry_run")
        else:
            check.assertEqual(result.result, "configured")
            check.assertTrue(result.changed)

    factory.assert_called_once()
    device.verify()
