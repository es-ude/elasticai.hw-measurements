from pathlib import Path
from shutil import rmtree

import pytest

# Folders created by the tests, deleted at the start and the end of each test session.
# Test code writes into sub-folders of "temp_test", e.g. get_path_to_project("temp_test/files").
TEST_FOLDERS = ["build_sim", "temp_test"]
# Fixture hardware_test_fixture for the tests on a board
pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]


def _clean_test_folders() -> None:
    from elasticai.hw_measurements import get_path_to_project

    for name in TEST_FOLDERS:
        path2temp: Path = get_path_to_project() / name
        if path2temp.exists():
            rmtree(path2temp, ignore_errors=True)


def pytest_sessionstart(session):
    _clean_test_folders()


def pytest_sessionfinish(session, exitstatus):
    _clean_test_folders()


@pytest.fixture(scope="module")
def isolated_project(request: pytest.FixtureRequest):
    """Own project folder in "temp_test" (with an empty pyproject.toml) for all tests of one module.
    The working directory is changed into it, so get_path_to_project() returns this folder and the folders
    "runs" and "config" of the real project are not touched. Use it for tests which write into these folders."""
    from elasticai.hw_measurements import get_path_to_project

    name = request.module.__name__.rsplit(".", maxsplit=1)[-1]
    path2project: Path = get_path_to_project(f"temp_test/project_{name}")
    path2project.mkdir(parents=True, exist_ok=True)
    (path2project / "pyproject.toml").write_text("")
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.chdir(path2project)
        yield path2project
