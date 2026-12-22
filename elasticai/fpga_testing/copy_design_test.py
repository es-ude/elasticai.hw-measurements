import sys
from runpy import run_path
from shutil import copyfile, rmtree
from unittest.mock import MagicMock

import pytest

from elasticai.fpga_testing import get_path_to_project

from .copy_design import (
    TargetsSkeleton,
    _get_template_path,
    copy_design_arty7_files,
    copy_design_env5_files,
    copy_design_env6mini_files,
    copy_skeleton,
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


def test_copy_design_arty7_files(path) -> None:
    path2dst = path / "arty7"
    copy_design_arty7_files(dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.xdc",
        "test_dut.v",
        "top_module.v",
        "uart_com.v",
        "uart_fifo.v",
        "uart_middleware.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


def test_copy_design_env5_files(path) -> None:
    path2dst = path / "env5"
    copy_design_env5_files(dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.xdc",
        "test_dut.v",
        "top_module.v",
        "spi_middleware.v",
        "spi_slave_wclk.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


def test_copy_design_arty7_files_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "arty7_cocotb"
    copy_design_arty7_files(dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "arty7_test.py",
        "cocotb_funcs.py",
        "uart_echo_bench.py",
        "uart_led_bench.py",
    ]


def test_copy_design_env5_files_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "env5_cocotb"
    copy_design_env5_files(dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "cocotb_funcs.py",
        "env5_test.py",
        "spi_echo_bench.py",
        "spi_led_bench.py",
    ]


def test_copy_design_env6mini_files_copies_the_cocotb_tests(path) -> None:
    path2dst = path / "env6_mini_cocotb"
    copy_design_env6mini_files(dest=path2dst / "designs")

    files_available = sorted(file.name for file in (path2dst / "tests").iterdir())
    assert files_available == [
        "cocotb_funcs.py",
        "env6_mini_test.py",
        "spi_echo_bench.py",
        "spi_led_bench.py",
    ]


def test_copy_design_files_copies_the_cocotb_tests_into_given_folder(path) -> None:
    path2dst = path / "env5_own_tests"
    path2tests = path / "env5_own_tests_folder"
    copy_design_env5_files(dest=path2dst / "designs", dest_tests=path2tests)

    assert (path2tests / "env5_test.py").is_file()
    assert not (path2dst / "tests").exists()


@pytest.mark.parametrize(
    "copy_design, device, package",
    [
        (copy_design_arty7_files, "AMD", "xc7a100tcsg324-1"),
        (copy_design_env5_files, "AMD", "xc7s50ftgb196-1"),
        (copy_design_env6mini_files, "UP5K", "sg48"),
    ],
)
def test_copy_design_files_selects_target_in_makefile(
    path, copy_design, device: str, package: str
) -> None:
    path2project = path / f"makefile_{device}_{package}"
    path2project.mkdir(parents=True)
    copyfile(_get_template_path() / "oss_cad" / "Makefile", path2project / "Makefile")

    copy_design(dest=path2project / "designs")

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
    copyfile(_get_template_path() / "oss_cad" / "Makefile", path2makefile)
    path2makefile.write_text(path2makefile.read_text().replace("DEVICE = UP5K", "#DEVICE = UP5K"))

    copy_design_env6mini_files(dest=path2dst / "designs", makefile=path2makefile)

    assert "\nDEVICE = UP5K\n" in path2makefile.read_text()
    assert not (path2dst / "Makefile").exists()


def test_cocotb_benches_use_the_functions_of_cocotb_funcs() -> None:
    path2cocotb = _get_template_path() / "cocotb"
    benches = sorted(path2cocotb.glob("*_bench.py"))

    assert len(benches) == 4
    for bench in benches:
        assert "from cocotb_funcs import" in bench.read_text()


def test_each_board_has_its_test_runner_and_test_in_the_template_folder() -> None:
    for board in ["arty7", "env5", "env6_mini"]:
        assert (_get_template_path() / board / f"{board}_runner.py").is_file()
        assert (_get_template_path() / board / f"{board}_test.py").is_file()
    assert not list((_get_template_path() / "cocotb").glob("*_runner.py"))


def test_copy_design_env6mini_files(path) -> None:
    path2dst = path / "env6mini"
    copy_design_env6mini_files(dest=path2dst)

    files_available = [file.name for file in path2dst.rglob("*.*")]
    files_available.sort()
    files_check = [
        "io.pcf",
        "test_dut.v",
        "top_module.v",
        "spi_middleware.v",
        "spi_slave_wclk.v",
        "skeleton_echo.v",
    ]
    files_check.sort()

    assert files_available == files_check


def test_copy_skeleton_string_input(path) -> None:
    path2dst = path / "skeletons"
    with pytest.raises(AttributeError):
        copy_skeleton(name="wrong", num_id=0, dest=path2dst)


def test_copy_skeleton_not_available(path) -> None:
    path2dst = path / "skeletons"
    with pytest.raises(AttributeError):
        copy_skeleton(name=TargetsSkeleton.END, num_id=0, dest=path2dst)


def test_copy_skeleton_all(path) -> None:
    used_modules = [
        TargetsSkeleton.FILTER,
        TargetsSkeleton.MATH_MULT,
        TargetsSkeleton.MATH_MAC,
        TargetsSkeleton.RAM,
        TargetsSkeleton.ROM,
    ]

    for idx, module in enumerate(used_modules):
        path2dst = path / "skeletons" / module.value.lower()
        copy_skeleton(name=module, num_id=idx, dest=path2dst)

        files_available = [file.name for file in path2dst.rglob("*.*")]
        files_available.sort()
        files_check = [f"skeleton_{module.value.lower()}_{idx}.v"]
        files_check.sort()
        assert files_available == files_check


@pytest.mark.parametrize(
    "copy_func, board",
    [
        (copy_design_arty7_files, "arty7"),
        (copy_design_env5_files, "env5"),
        (copy_design_env6mini_files, "env6_mini"),
    ],
)
def test_copy_design_files_provides_the_host_file(path, copy_func, board) -> None:
    path2dst = path / f"{board}_host"
    rmtree(path2dst, ignore_errors=True)
    copy_func(dest=path2dst / "designs", bitwidth_adr=14, bitwidth_data=8)

    text = (path2dst / "host" / f"{board}_device.py").read_text()
    assert "BITWIDTH_ADR = 14\n" in text
    assert "BITWIDTH_DATA = 8\n" in text
    assert not list((path2dst / "designs").rglob("*.py"))


def test_copy_design_files_keeps_an_adapted_host_file(path) -> None:
    path2dst = path / "host_adapted"
    rmtree(path2dst, ignore_errors=True)
    copy_design_env6mini_files(dest=path2dst / "designs")
    file = path2dst / "host" / "env6_mini_device.py"
    file.write_text(file.read_text() + "# own change\n")

    copy_design_env6mini_files(dest=path2dst / "designs", bitwidth_adr=14, bitwidth_data=8)

    assert file.read_text().endswith("# own change\n")
    assert "BITWIDTH_ADR = 14\n" in file.read_text()


@pytest.mark.parametrize(
    "board, device, vendor",
    [("env5", "DeviceEnv5", "amd"), ("env6_mini", "DeviceEnv6Mini", "lattice")],
)
def test_host_file_hands_the_fpga_of_the_runtime_to_the_runner(
    monkeypatch, board, device, vendor
) -> None:
    api = MagicMock()
    fpga = api.FlashFPGA.return_value
    fpga.is_active = True
    fpga.transfer.side_effect = lambda data: data
    monkeypatch.setitem(sys.modules, "api", api)
    module = run_path(str(_get_template_path() / board / f"{board}_device.py"))
    monkeypatch.setitem(module[device].__init__.__globals__, "sleep", lambda _: None)

    dut = module[device]()
    dut.select_device_for_testing(1)
    answer = dut.do_inference(bytes(range(6)))

    api.FlashFPGA.assert_called_once_with(vendor=vendor, host="auto")
    fpga.set_fpga_power_state.assert_called_once_with(True)
    assert [call.args[0] for call in fpga.transfer.call_args_list] == [b"\x02\x00\x02", bytes(range(6))]
    assert answer == bytes(range(6))
