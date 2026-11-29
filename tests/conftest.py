import socket
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from nornir.core.configuration import Config
from nornir.core.inventory import Host


@pytest.fixture(autouse=True)
def block_network_devices(monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("Tests must not open device sockets")

    monkeypatch.setattr(socket.socket, "connect", reject)
    monkeypatch.setattr(socket.socket, "connect_ex", reject)


@pytest.fixture
def task_for():
    def make(connection):
        host = Mock(spec_set=Host)
        host.get_connection.return_value = connection
        return SimpleNamespace(host=host, nornir=SimpleNamespace(config=Config()))

    return make
