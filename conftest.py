from pathlib import Path
from shutil import rmtree

# Folders created by the tests, deleted at the start and the end of each test session.
# Test code writes into sub-folders of "temp_test", e.g. get_path_to_project("temp_test/files").
TEST_FOLDERS = ["build_sim", "temp_test"]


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
