import pytest

from tests.helpers import MockNetmikoDriver, check


def test_driver_rejects_unknown_method():
    """Reject expected methods that do not exist on the installed Netmiko driver."""
    with pytest.raises(AttributeError):
        MockNetmikoDriver(("nonexistent_method", (), {}, None))


def test_driver_enforces_real_signature():
    """Reject invalid arguments without consuming the expected operation."""
    driver = MockNetmikoDriver(("disconnect", (), {}, None))
    with pytest.raises(TypeError):
        driver.disconnect(unexpected=True)
    # Invalid calls must not consume the expected operation.
    driver.disconnect()
    driver.verify()


def test_driver_rejects_unexpected_real_operation():
    """Reject real driver methods that the test did not configure as expected operations."""
    driver = MockNetmikoDriver()
    with pytest.raises(AssertionError, match="Unexpected device operation: enable"):
        driver.enable()


def test_driver_records_calls_and_preserves_output():
    """Record the exact command call and return its configured output."""
    driver = MockNetmikoDriver(("send_command", ("show version",), {}, "output"))
    check.assertEqual(driver.send_command("show version"), "output")
    driver.mock.send_command.assert_called_once_with("show version")
    driver.verify()
