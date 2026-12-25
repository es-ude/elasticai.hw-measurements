from importlib.util import module_from_spec, spec_from_file_location
from shutil import rmtree

import pytest

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing.copy_design import TargetsDevice, copy_design_files


@pytest.mark.simulation
@pytest.mark.parametrize("test_name", ["test_echo", "test_led"])
@pytest.mark.parametrize("board", list(TargetsDevice))
def test_copied_design(board: TargetsDevice, test_name: str) -> None:
    """Copying the design and the cocotb tests of a board into a new folder and running a test of the copied runner"""
    project = get_path_to_project("temp_test/build") / f"{board}_{test_name}"
    rmtree(project, ignore_errors=True)
    copy_design_files(board, dest=project / "designs")

    spec = spec_from_file_location(f"copied_test_{board}", project / "tests" / f"{board}_test.py")
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    getattr(module, test_name)()
