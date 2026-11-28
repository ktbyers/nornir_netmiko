import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

import pytest

from tests.helpers import check, communicate_with_timeout

ROOT = Path(__file__).resolve().parents[2]


def clean_environment():
    # The source checkout and active env must not mask missing wheel files.
    env = os.environ.copy()
    for name in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
        env.pop(name, None)
    return env


@pytest.fixture(params=["wheel", "sdist"], ids=["wheel", "sdist-wheel"])
def installed_distribution(request, tmp_path):
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is required to validate built distributions")
    env = clean_environment()
    env.update(
        TEST_UV=uv, TEST_PYTHON=sys.executable, TEST_ARTIFACT=request.param, TEST_SOURCE=str(ROOT)
    )
    driver = Path(__file__).with_name("build_install.sh")
    shutil.copyfile(src=driver, dst=tmp_path / driver.name)
    with subprocess.Popen(
        ["/bin/bash", "build_install.sh"],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        result = communicate_with_timeout(process, timeout=120)
    if result.returncode:
        raise RuntimeError(
            f"Could not build or install distribution:\n{result.stdout}{result.stderr}"
        )


def test_installed_distribution(installed_distribution, tmp_path):
    env = clean_environment()
    with (ROOT / "pyproject.toml").open("rb") as config:
        env.setdefault("EXPECTED_PACKAGE_VERSION", tomllib.load(config)["project"]["version"])
    verifier = Path(__file__).with_name("verify_install.py")
    shutil.copyfile(src=verifier, dst=tmp_path / verifier.name)
    with subprocess.Popen(
        ["/bin/bash", "-c", "exec ./venv/bin/python -I verify_install.py"],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        result = communicate_with_timeout(process, timeout=30)
    # Treat setup and verification infrastructure failures separately from observed contract violations.
    if result.returncode and "AssertionError:" not in result.stderr:
        raise RuntimeError(
            f"Could not verify installed distribution:\n{result.stdout}{result.stderr}"
        )
    check.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
