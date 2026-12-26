import re
from dataclasses import dataclass
from enum import Enum, StrEnum
from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns

import elasticai.fpga_testing as dut
from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper.structure import set_makefile_target


def _get_template_path() -> Path:
    return Path(dut.__file__).parent / "template"


def _get_basic_path() -> Path:
    return get_path_to_project() / "designs"


class TargetsDevice(StrEnum):
    """Boards with a design in the template (name of the folder)"""

    ENV5 = "env5"
    ENV6_MINI = "env6_mini"
    ARTY7 = "arty7"


class TargetsSkeleton(Enum):
    """Skeletons of the template, used for HardwareTestFixture.add_skeleton()"""

    RAM = "ram"
    MULT = "mult"
    MAC = "mac"


@dataclass(frozen=True)
class _Target:
    """Interface of the design (selects its Verilog files and the testbenches) and the FPGA of a board for the Makefile"""

    interface: str
    device: str
    package: str


_TARGETS = {
    TargetsDevice.ENV5: _Target("spi", "AMD", "xc7s50ftgb196-1"),
    TargetsDevice.ENV6_MINI: _Target("spi", "UP5K", "sg48"),
    TargetsDevice.ARTY7: _Target("uart", "AMD", "xc7a100tcsg324-1"),
}

DEFAULT_BITWIDTH_ADR = 6
DEFAULT_BITWIDTH_DATA = 16


def _check_bitwidths(bitwidth_adr: int, bitwidth_data: int) -> None:
    if bitwidth_adr < 5:
        raise ValueError("The address needs at least 5 bits for the control register")
    if bitwidth_data not in (8, 16):
        raise ValueError(
            "Only a data bitwidth of 8 or 16 is supported (the header stores bitwidths with 5 bits)"
        )


def _replace_in_file(file: Path, pattern: str, value: str) -> None:
    text, count = re.subn(pattern, rf"\g<1>{value}", file.read_text())
    if not count:
        raise ValueError(f"Setting {pattern} not found in {file}")
    file.write_text(text)


def _set_bitwidths(dest: Path, adr: int, data: int) -> None:
    """Writing the bitwidths into the copied top module, the testbenches read them from there"""
    for name, value in (("TEST_ENV_ADR_WIDTH", adr), ("TEST_ENV_DATA_BITWIDTH", data)):
        _replace_in_file(dest / "top_module.v", rf"({name} = )\d+", str(value))


def _copy_cocotb_files(board: str, interface: str, dest_tests: Path) -> None:
    path2cocotb = _get_template_path() / "cocotb"
    dest_tests.mkdir(parents=True, exist_ok=True)
    files = ["cocotb_funcs.py", f"{interface}_echo_bench.py", f"{interface}_led_bench.py"]
    for file in files:
        copyfile(src=path2cocotb / file, dst=dest_tests / file)
    runner = dest_tests / f"{board}_test.py"
    copyfile(src=path2cocotb / "board_runner.py", dst=runner)
    _replace_in_file(runner, r'(INTERFACE = )"\w+"', f'"{interface}"')


def _copy_hardware_test(board: str, dest_tests: Path) -> None:
    """Copying the tests on the device (marker hardware), if there are some for this board"""
    file = f"{board}_hw_test.py"
    if (_get_template_path() / board / file).is_file():
        copyfile(src=_get_template_path() / board / file, dst=dest_tests / file)


def _copy_host_file(board: str, dest_host: Path, adr: int, data: int) -> None:
    """Copying the python file for the interaction with the design. An existing file is kept, as it may be
    adapted to the own board, only the bitwidths are updated"""
    dest_host.mkdir(parents=True, exist_ok=True)
    file = dest_host / f"{board}_device.py"
    if not file.exists():
        copyfile(src=_get_template_path() / board / file.name, dst=file)
    for name, value in (("bitwidth_adr", adr), ("bitwidth_data", data)):
        _replace_in_file(file, rf"({name}: int = )\d+", str(value))


def _select_target_in_makefile(
    makefile: Path | None, dest: Path, device: str, package: str | None
) -> None:
    path2makefile = makefile if makefile is not None else dest.parent / "Makefile"
    if path2makefile.is_file():
        set_makefile_target(path2makefile, device=device, package=package)


def _copy_folder(src: Path, dest: Path) -> None:
    # The host file (`*_device.py`) is copied separately
    copytree(src, dest, dirs_exist_ok=True, ignore=ignore_patterns("*.py", "__pycache__"))


def _copy_template(board: TargetsDevice, dest: Path) -> None:
    """Copying the design of a board: common files, files of its interface and its own files"""
    for folder in ("common", _TARGETS[board].interface, board):
        _copy_folder(_get_template_path() / folder, dest)


def copy_design_files(
    device: TargetsDevice | str,
    dest: Path = _get_basic_path(),
    dest_tests: Path | None = None,
    makefile: Path | None = None,
    bitwidth_adr: int = DEFAULT_BITWIDTH_ADR,
    bitwidth_data: int = DEFAULT_BITWIDTH_DATA,
    dest_host: Path | None = None,
) -> None:
    """Copying the design files, the cocotb tests, the hardware tests and the host file for a board
    :param device:          Board, e.g. TargetsDevice.ENV5 or "env5"
    :param dest:            Path with destination folder to copy all design files into
    :param dest_tests:      Path with destination folder to copy the cocotb tests (testbenches, runner `<board>_test.py` and `cocotb_funcs.py`)
                            and the hardware tests (`<board>_hw_test.py`, only for the elasticAI.env6-mini) into
                            [Default: folder `tests` next to the destination folder of the design files]
    :param makefile:        Path to the Makefile, in which DEVICE and PACKAGE of the board are selected
                            [Default: file `Makefile` next to the destination folder of the design files, skipped if it does not exist]
    :param bitwidth_adr:    Number of bits of the address field of a frame (at least 5)
    :param bitwidth_data:   Number of bits of the data field of a frame (8 or 16)
    :param dest_host:       Path with destination folder for the python file which runs the tests on the device
                            [Default: folder next to the destination folder of the design files]
    :return:                None
    :raises ValueError:     If the board is unknown or a bitwidth is not supported
    """
    board = TargetsDevice(device)
    target = _TARGETS[board]
    _check_bitwidths(bitwidth_adr, bitwidth_data)
    dest_tests = dest_tests if dest_tests is not None else dest.parent / "tests"
    dest_host = dest_host if dest_host is not None else dest.parent

    _copy_template(board, dest)
    _copy_cocotb_files(board=board, interface=target.interface, dest_tests=dest_tests)
    _copy_hardware_test(board, dest_tests)
    _set_bitwidths(dest, bitwidth_adr, bitwidth_data)
    _copy_host_file(board, dest_host, bitwidth_adr, bitwidth_data)
    _select_target_in_makefile(makefile=makefile, dest=dest, device=target.device, package=target.package)
