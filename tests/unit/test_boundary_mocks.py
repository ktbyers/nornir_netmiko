import pytest

from tests.helpers import MockNetmikoDriver, check, mock_connect_handler, mock_file_transfer


def test_factory_returns_driver_and_records_parameters():
    """Return a default mock driver and record the factory's connection parameters."""
    factory = mock_connect_handler()
    connection = factory(host="router.invalid", device_type="cisco_ios")
    check.assertIsInstance(connection, MockNetmikoDriver)
    factory.assert_called_once_with(host="router.invalid", device_type="cisco_ios")
    connection.verify()


def test_factory_returns_supplied_driver():
    """Return the caller-supplied mock driver without replacing it."""
    connection = MockNetmikoDriver()
    factory = mock_connect_handler(return_value=connection)
    check.assertIs(factory(host="router.invalid"), connection)


@pytest.mark.parametrize("make", [mock_connect_handler, mock_file_transfer])
def test_boundary_propagates_configured_error(make):
    """Both boundary mocks raise the exact exception configured by the test."""
    error = OSError("synthetic failure")
    boundary = make(side_effect=error)
    with pytest.raises(OSError) as caught:
        boundary(ssh_conn=MockNetmikoDriver(), source_file="source", dest_file="dest")
    check.assertIs(caught.value, error)


def test_transfer_requires_configuration():
    """Require an explicit transfer result or side effect rather than a silent mock default."""
    with pytest.raises(ValueError, match="Configure a transfer result or exception explicitly"):
        mock_file_transfer()


@pytest.mark.parametrize(
    "kwargs", [{}, {"source_file": "source", "dest_file": "dest", "typo": True}]
)
def test_transfer_rejects_invalid_signature(kwargs):
    """Reject missing or unknown transfer arguments before recording a call."""
    transfer = mock_file_transfer(return_value={"file_exists": False})
    with pytest.raises(TypeError):
        transfer(ssh_conn=MockNetmikoDriver(), **kwargs)
    transfer.assert_not_called()


def test_transfer_preserves_result():
    """Return the configured transfer result unchanged and record the exact arguments."""
    response = {"file_exists": True, "file_verified": False, "file_transferred": False}
    transfer = mock_file_transfer(return_value=response)
    connection = MockNetmikoDriver()
    check.assertIs(transfer(ssh_conn=connection, source_file="source", dest_file="dest"), response)
    transfer.assert_called_once_with(ssh_conn=connection, source_file="source", dest_file="dest")
