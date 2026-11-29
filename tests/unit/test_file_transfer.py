from importlib import import_module

import pytest

from nornir_netmiko.tasks import netmiko_file_transfer
from tests.helpers import MockNetmikoDriver, check, mock_file_transfer, verify_result

transfer_module = import_module("nornir_netmiko.tasks.netmiko_file_transfer")


@pytest.mark.parametrize("exists", [False, True], ids=["missing", "exists"])
@pytest.mark.parametrize("verified", [False, True], ids=["unverified", "verified"])
@pytest.mark.parametrize("transferred", [False, True], ids=["unchanged", "changed"])
@pytest.mark.parametrize(
    "disable_md5", [None, False, True, 1], ids=["default", "check", "disabled", "truthy"]
)
def test_transfer_result(
    task_for, monkeypatch, tmp_path, exists, verified, transferred, disable_md5
):
    """Forward transfer options and derive validity and changed flags from the transfer outcome."""
    source = tmp_path / "device.cfg"
    source.write_text("sample config\n", encoding="utf-8")
    connection = MockNetmikoDriver()
    task = task_for(connection)
    transfer = mock_file_transfer(
        return_value={
            "file_exists": exists,
            "file_verified": verified,
            "file_transferred": transferred,
        }
    )
    monkeypatch.setattr(transfer_module, "file_transfer", transfer)
    options = {} if disable_md5 is None else {"disable_md5": disable_md5}

    result = netmiko_file_transfer(
        task=task, source_file=str(source), dest_file="remote.cfg", file_system="flash:", **options
    )

    transfer.assert_called_once_with(
        connection,
        source_file=str(source),
        dest_file="remote.cfg",
        direction="put",
        file_system="flash:",
        **options,
    )
    valid_outcomes = {(True, True), (True, False)} if disable_md5 is True else {(True, True)}
    verify_result(task, result, output=(exists, verified) in valid_outcomes, changed=transferred)


@pytest.mark.parametrize("direction", ["get", "put"])
def test_explicit_direction(task_for, monkeypatch, direction):
    """Preserve explicit get/put directions rather than overwriting them with the default."""
    connection = MockNetmikoDriver()
    task = task_for(connection)
    transfer = mock_file_transfer(
        return_value={"file_exists": True, "file_verified": True, "file_transferred": False}
    )
    monkeypatch.setattr(transfer_module, "file_transfer", transfer)
    result = netmiko_file_transfer(
        task=task, source_file="source", dest_file="dest", direction=direction
    )
    transfer.assert_called_once_with(
        connection, source_file="source", dest_file="dest", direction=direction
    )
    verify_result(task, result, output=True, changed=False)


@pytest.mark.parametrize("missing", ["file_exists", "file_verified", "file_transferred"])
def test_malformed_transfer_result_fails(task_for, monkeypatch, missing):
    """Raise KeyError when a required transfer-result field is missing."""
    response = {"file_exists": True, "file_verified": True, "file_transferred": True}
    del response[missing]
    monkeypatch.setattr(transfer_module, "file_transfer", mock_file_transfer(return_value=response))
    with pytest.raises(KeyError) as caught:
        netmiko_file_transfer(task=task_for(object()), source_file="source", dest_file="dest")
    check.assertEqual(caught.value.args, (missing,))


def test_transfer_failure(task_for, monkeypatch):
    """Propagate the transfer dependency's exception unchanged."""
    error = OSError("transfer failed")
    monkeypatch.setattr(transfer_module, "file_transfer", mock_file_transfer(side_effect=error))
    with pytest.raises(OSError) as caught:
        netmiko_file_transfer(task=task_for(object()), source_file="source", dest_file="dest")
    check.assertIs(caught.value, error)
