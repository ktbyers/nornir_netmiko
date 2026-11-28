"""Check package contracts using only the clean environment's installed wheel."""

from importlib import import_module, metadata
import os
from pathlib import Path
import sys
from unittest import TestCase

from nornir.core.plugins.connections import ConnectionPluginRegister


def main():
    check = TestCase()
    project = metadata.distribution("nornir-netmiko")
    root = "nornir_netmiko"
    tasks = {
        "netmiko_commit",
        "netmiko_file_transfer",
        "netmiko_multiline",
        "netmiko_save_config",
        "netmiko_send_command",
        "netmiko_send_config",
    }
    connections = {"Netmiko", "CONNECTION_NAME"}
    check.assertEqual(project.version, os.environ["EXPECTED_PACKAGE_VERSION"])
    check.assertCountEqual(project.metadata["Requires-Python"].split(","), [">=3.11", "<4.0"])
    check.assertCountEqual(project.requires, ["netmiko>=4.8.0", "nornir>=3.5.0"])
    expected_files = {
        f"{root}/__init__.py",
        f"{root}/tasks/__init__.py",
        f"{root}/connections/__init__.py",
        f"{root}/connections/netmiko.py",
        *(f"{root}/tasks/{name}.py" for name in tasks),
    }
    check.assertTrue(expected_files.issubset({path.as_posix() for path in project.files}))
    package = import_module(root)
    check.assertTrue(Path(package.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()))
    package_tasks = import_module(f"{root}.tasks")
    package_connections = import_module(f"{root}.connections")
    check.assertCountEqual(package.__all__, tasks | connections)
    check.assertCountEqual(package_tasks.__all__, tasks)
    check.assertCountEqual(package_connections.__all__, connections)
    for name in tasks:
        implementation = getattr(import_module(f"{root}.tasks.{name}"), name)
        check.assertTrue(callable(implementation))
        check.assertIs(getattr(package, name), implementation)
        check.assertIs(getattr(package_tasks, name), implementation)
    check.assertEqual(package.CONNECTION_NAME, "netmiko")
    check.assertEqual(package_connections.CONNECTION_NAME, "netmiko")
    check.assertIs(package.Netmiko, package_connections.Netmiko)
    entries = [ep for ep in project.entry_points if ep.group == "nornir.plugins.connections"]
    check.assertEqual(len(entries), 1)
    (entry,) = entries
    check.assertEqual(entry.name, "netmiko")
    check.assertIs(entry.load(), package.Netmiko)
    ConnectionPluginRegister.auto_register()
    check.assertIs(ConnectionPluginRegister.get_plugin("netmiko"), package.Netmiko)


if __name__ == "__main__":
    main()
