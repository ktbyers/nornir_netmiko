import pytest
from nornir.core.configuration import Config, SSHConfig

from nornir_netmiko.connections import Netmiko
from nornir_netmiko.connections import netmiko as connection_module
from tests.helpers import MockNetmikoDriver, check, mock_connect_handler

BASE = {
    "host": "router.invalid",
    "username": "tester",
    "password": "synthetic",
    "port": 2222,
}


def open_plugin(plugin, *, platform=None, extras=None, configuration=None):
    plugin.open(
        hostname=BASE["host"],
        username=BASE["username"],
        password=BASE["password"],
        port=BASE["port"],
        platform=platform,
        extras=extras,
        configuration=configuration,
    )


@pytest.mark.parametrize(
    ("platform", "device_type"),
    [
        ("ios", "cisco_ios"),
        ("nxos", "cisco_nxos"),
        ("nxos_ssh", "cisco_nxos"),
        ("eos", "arista_eos"),
        ("junos", "juniper_junos"),
        ("iosxr", "cisco_xr"),
        ("custom_platform", "custom_platform"),
    ],
)
def test_platform_mapping(monkeypatch, platform, device_type):
    """Map platform aliases and store the exact connection returned by the factory."""
    connection = MockNetmikoDriver()
    factory = mock_connect_handler(return_value=connection)
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)
    plugin = Netmiko()

    open_plugin(plugin, platform=platform)

    factory.assert_called_once_with(**BASE, device_type=device_type)
    check.assertIs(plugin.connection, connection)


@pytest.mark.parametrize("extras", [None, {}], ids=["absent", "empty"])
def test_none_parameters_and_missing_ssh(monkeypatch, extras):
    """Forward None connection fields and omit unavailable platform and SSH settings."""
    factory = mock_connect_handler()
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)
    configuration = Config()
    monkeypatch.delattr(configuration, "ssh", raising=False)

    Netmiko().open(
        hostname=None,
        username=None,
        password=None,
        port=None,
        platform=None,
        extras=extras,
        configuration=configuration,
    )

    factory.assert_called_once_with(host=None, username=None, password=None, port=None)


def test_ssh_configuration(monkeypatch):
    """Forward the SSH configuration filename to ConnectHandler."""
    factory = mock_connect_handler()
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)
    open_plugin(Netmiko(), configuration=Config(ssh=SSHConfig(config_file="ssh.conf")))
    factory.assert_called_once_with(**BASE, ssh_config_file="ssh.conf")


def test_extras_win_without_mutating_inputs(monkeypatch):
    """Let extras override connection settings without modifying the caller's dictionary."""
    factory = mock_connect_handler()
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)
    extras = {
        "host": "other.invalid",
        "username": "other",
        "password": "fake",
        "port": 8022,
        "device_type": "linux",
        "ssh_config_file": "extra.conf",
        "conn_timeout": 2,
    }
    original = extras.copy()
    open_plugin(
        Netmiko(),
        platform="ios",
        extras=extras,
        configuration=Config(ssh=SSHConfig(config_file="ssh.conf")),
    )
    factory.assert_called_once_with(**original)
    check.assertEqual(extras, original)


def test_open_propagates_factory_failure(monkeypatch):
    """Propagate the factory's exception without assigning a connection."""
    error = OSError("connection failed")
    factory = mock_connect_handler(side_effect=error)
    monkeypatch.setattr(connection_module, "ConnectHandler", factory)
    plugin = Netmiko()

    with pytest.raises(OSError) as caught:
        open_plugin(plugin)

    check.assertIs(caught.value, error)
    check.assertFalse(hasattr(plugin, "connection"))


@pytest.mark.parametrize("fail", [False, True], ids=["ok", "error"])
def test_close_disconnects(monkeypatch, fail):
    """Disconnect once and propagate any disconnect error unchanged."""
    error = OSError("disconnect failed") if fail else None
    connection = MockNetmikoDriver(("disconnect", (), {}, error))
    monkeypatch.setattr(
        connection_module, "ConnectHandler", mock_connect_handler(return_value=connection)
    )
    plugin = Netmiko()
    open_plugin(plugin)

    if fail:
        with pytest.raises(OSError) as caught:
            plugin.close()
        check.assertIs(caught.value, error)
    else:
        plugin.close()
    connection.verify()
