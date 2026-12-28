import sys
from runpy import run_path
from shutil import copyfile, rmtree
from unittest.mock import MagicMock

import pytest
from fpga_build_tools.oss_cad import TEMPLATE_DIR

from elasticai.fpga_testing import get_path_to_project

from .copy_design import (
    TargetsDevice,
    TargetsSkeleton,
    _get_template_path,
    copy_design_files,
)


@pytest.fixture(scope="module", autouse=True)
def path():
    path2temp = get_path_to_project() / "temp_test/build"
    if path2temp.exists():
        rmtree(path2temp)
    path2temp.mkdir(parents=True, exist_ok=True)
    yield path2temp


def test_template_path() -> None:
    dst = _get_template_path()
    chck = get_path_to_project() / "elasticai" / "fpga_testing" / "template"
    assert dst.as_posix() == chck.as_posix()


def test_copy_design_files_arty7(path) -> None:
    path2dst = path / "arty7"
    copy_design_files(TargetsDevice.ARTY7, dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.xdc",
        "test_dut.v",
        "top_module.v",
        "uart_com.v",
        "uart_fifo.v",
        "middleware.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


def test_copy_design_files_env5(path) -> None:
    path2dst = path / "env5"
    copy_design_files(TargetsDevice.ENV5, dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.xdc",
        "test_dut.v",
        "top_module.v",
        "middleware.v",
        "spi_slave_wclk.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


def test_copy_design_files_arty7_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "arty7_cocotb"
    copy_design_files(TargetsDevice.ARTY7, dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "arty7_test.py",
        "cocotb_funcs.py",
        "uart_echo_bench.py",
        "uart_led_bench.py",
    ]


def test_copy_design_files_env5_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "env5_cocotb"
    copy_design_files(TargetsDevice.ENV5, dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "cocotb_funcs.py",
        "env5_test.py",
        "spi_echo_bench.py",
        "spi_led_bench.py",
    ]


def test_copy_design_files_env6mini_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "env6_mini_cocotb"
    copy_design_files(TargetsDevice.ENV6_MINI, dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "cocotb_funcs.py",
        "env6_mini_hw_test.py",
        "env6_mini_test.py",
        "spi_echo_bench.py",
        "spi_led_bench.py",
    ]


def test_copy_design_files_copies_the_cocotb_tests_into_given_folder(path) -> None:
    path2dst = path / "env5_own_tests"
    path2tests = path / "env5_own_tests_folder"
    copy_design_files(TargetsDevice.ENV5, dest=path2dst / "designs", dest_tests=path2tests)

    assert (path2tests / "env5_test.py").is_file()
    assert not (path2dst / "tests").exists()


@pytest.mark.parametrize(
    "board, device, package",
    [
        (TargetsDevice.ARTY7, "AMD", "xc7a100tcsg324-1"),
        (TargetsDevice.ENV5, "AMD", "xc7s50ftgb196-1"),
        (TargetsDevice.ENV6_MINI, "UP5K", "sg48"),
    ],
)
def test_copy_design_files_selects_target_in_makefile(
    path, board: TargetsDevice, device: str, package: str
) -> None:
    path2project = path / f"makefile_{device}_{package}"
    path2project.mkdir(parents=True)
    copyfile(TEMPLATE_DIR / "Makefile", path2project / "Makefile")

    copy_design_files(board, dest=path2project / "designs")

    settings = [
        line
        for line in (path2project / "Makefile").read_text().splitlines()
        if line.startswith("DEVICE") or line.startswith("PACKAGE")
    ]
    assert settings == [f"DEVICE = {device}", f"PACKAGE = {package}"]


def test_copy_design_files_selects_target_in_given_makefile(path) -> None:
    path2dst = path / "env6_own_makefile"
    path2makefile = path / "env6_own_makefile_file" / "Makefile"
    path2makefile.parent.mkdir(parents=True)
    copyfile(TEMPLATE_DIR / "Makefile", path2makefile)
    path2makefile.write_text(path2makefile.read_text().replace("DEVICE = UP5K", "#DEVICE = UP5K"))

    copy_design_files(TargetsDevice.ENV6_MINI, dest=path2dst / "designs", makefile=path2makefile)

    assert "\nDEVICE = UP5K\n" in path2makefile.read_text()
    assert not (path2dst / "Makefile").exists()


def test_copy_design_files_unknown_board(path) -> None:
    with pytest.raises(ValueError, match="TargetsDevice"):
        copy_design_files("env7", dest=path / "unknown")
    assert not (path / "unknown").exists()


def test_cocotb_benches_use_the_functions_of_cocotb_funcs() -> None:
    path2cocotb = _get_template_path() / "cocotb"
    benches = sorted(path2cocotb.glob("*_bench.py"))

    assert len(benches) == 4
    for bench in benches:
        assert "from cocotb_funcs import" in bench.read_text()


@pytest.mark.parametrize(
    "board, interface",
    [(TargetsDevice.ENV5, "spi"), (TargetsDevice.ENV6_MINI, "spi"), (TargetsDevice.ARTY7, "uart")],
)
def test_test_runner_gets_the_interface_of_the_board(path, board: TargetsDevice, interface: str) -> None:
    project = path / f"runner_{board}"
    copy_design_files(board, dest=project / "designs")
    assert f'INTERFACE = "{interface}"  #' in (project / "tests" / f"{board}_test.py").read_text()


def test_copy_design_files_env6mini(path) -> None:
    path2dst = path / "env6mini"
    copy_design_files(TargetsDevice.ENV6_MINI, dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.pcf",
        "test_dut.v",
        "top_module.v",
        "middleware.v",
        "spi_slave_wclk.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


@pytest.mark.parametrize("skeleton", list(TargetsSkeleton))
def test_skeleton_is_in_the_template(skeleton: TargetsSkeleton) -> None:
    assert (_get_template_path() / "skeleton" / f"skeleton_{skeleton.value}.v").is_file()


@pytest.mark.parametrize("board", list(TargetsDevice))
def test_copy_design_files_provides_the_host_file(path, board: TargetsDevice) -> None:
    path2dst = path / f"{board}_host"
    rmtree(path2dst, ignore_errors=True)
    copy_design_files(board, dest=path2dst / "designs", bitwidth_adr=14, bitwidth_data=8)

    text = (path2dst / f"{board}_device.py").read_text()
    assert "bitwidth_adr: int = 14" in text
    assert "bitwidth_data: int = 8" in text
    assert not list((path2dst / "designs").rglob("*.py"))


def test_copy_design_files_keeps_an_adapted_host_file(path) -> None:
    path2dst = path / "host_adapted"
    rmtree(path2dst, ignore_errors=True)
    copy_design_files(TargetsDevice.ENV6_MINI, dest=path2dst / "designs")
    file = path2dst / "env6_mini_device.py"
    file.write_text(file.read_text() + "# own change\n")

    copy_design_files(
        TargetsDevice.ENV6_MINI, dest=path2dst / "designs", bitwidth_adr=14, bitwidth_data=8
    )

    assert file.read_text().endswith("# own change\n")
    assert "bitwidth_adr: int = 14" in file.read_text()


@pytest.mark.parametrize(
    "board, device",
    [("env5", "DeviceEnv5"), ("env6_mini", "DeviceEnv6Mini")],
)
def test_host_file_hands_the_fpga_of_the_runtime_to_the_runner(monkeypatch, board, device) -> None:
    api = MagicMock()
    fpga = api.DeviceAPI.return_value
    fpga.is_active = True
    fpga.fpga_transfer_data.side_effect = lambda data: data
    monkeypatch.setitem(sys.modules, "api", api)
    module = run_path(str(_get_template_path() / board / f"{board}_device.py"))
    monkeypatch.setattr("elasticai.fpga_testing.interface_handler.sleep", lambda _: None)

    dut = module[device]()
    dut.select_device_for_testing(1)
    dut.start()

    api.DeviceAPI.assert_called_once_with(host="auto", timeout=1.0)
    fpga.fpga_set_power_state.assert_called_once_with(True)
    assert [call.args[0] for call in fpga.fpga_transfer_data.call_args_list] == [
        b"\x02\x00\x02",
        b"\x01\x00\x00",
    ]
