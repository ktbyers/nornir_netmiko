import pytest

from tests.helpers import MockNetmikoDriver, check


def test_driver_rejects_unknown_method():
    with pytest.raises(AttributeError):
        MockNetmikoDriver(("nonexistent_method", (), {}, None))


def test_driver_enforces_real_signature():
    driver = MockNetmikoDriver(("disconnect", (), {}, None))
    with pytest.raises(TypeError):
        driver.disconnect(unexpected=True)
    # Invalid calls must not consume the expected operation.
    driver.disconnect()
    driver.verify()


def test_driver_rejects_unexpected_real_operation():
    driver = MockNetmikoDriver()
    with pytest.raises(AssertionError, match="Unexpected device operation: enable"):
        driver.enable()


def test_driver_records_calls_and_preserves_output():
    driver = MockNetmikoDriver(("send_command", ("show version",), {}, "output"))
    check.assertEqual(driver.send_command("show version"), "output")
    driver.mock.send_command.assert_called_once_with("show version")
    driver.verify()
