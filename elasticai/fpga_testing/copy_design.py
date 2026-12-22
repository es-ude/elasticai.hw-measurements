import re
from enum import Enum
from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns

import elasticai.fpga_testing as dut
from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper.structure import set_makefile_target


def _get_template_path() -> Path:
    return Path(dut.__file__).parent / "template"


def _get_basic_path() -> Path:
    return get_path_to_project() / "designs"


DEFAULT_BITWIDTH_ADR = 6
DEFAULT_BITWIDTH_DATA = 16


def _check_bitwidths(bitwidth_adr: int, bitwidth_data: int) -> None:
    if bitwidth_adr < 4:
        raise ValueError("The address needs at least 4 bits for the control register")
    if bitwidth_data not in (8, 16):
        raise ValueError(
            "Only a data bitwidth of 8 or 16 is supported (the header stores bitwidths with 5 bits)"
        )


def _replace_in_file(file: Path, pattern: str, value: str) -> None:
    text, count = re.subn(pattern, rf"\g<1>{value}", file.read_text())
    if not count:
        raise ValueError(f"Setting {pattern} not found in {file}")
    file.write_text(text)


def _set_bitwidths(dest: Path, dest_tests: Path, board: str, interface: str, adr: int, data: int) -> None:
    """Writing the bitwidths into the copied top module, test runner and testbenches"""
    for name, value in (("TEST_ENV_ADR_WIDTH", adr), ("TEST_ENV_DATA_BITWIDTH", data)):
        _replace_in_file(dest / "top_module.v", rf"({name} = )\d+", str(value))
        _replace_in_file(dest_tests / f"{board}_test.py", rf'("{name}": )\d+', str(value))
    for bench in (f"{interface}_echo_bench.py", f"{interface}_led_bench.py"):
        _replace_in_file(dest_tests / bench, r"(BITS = )\(2, \d+, \d+\)", f"(2, {adr}, {data})")


def _copy_cocotb_files(board: str, interface: str, dest_tests: Path) -> None:
    path2cocotb = _get_template_path() / "cocotb"
    dest_tests.mkdir(parents=True, exist_ok=True)
    files = ["cocotb_funcs.py", f"{interface}_echo_bench.py", f"{interface}_led_bench.py"]
    for file in files:
        copyfile(src=path2cocotb / file, dst=dest_tests / file)
    copyfile(src=_get_template_path() / board / f"{board}_runner.py", dst=dest_tests / f"{board}_test.py")


def _copy_host_file(board: str, dest_host: Path, adr: int, data: int) -> None:
    """Copying the python file for the interaction with the design. An existing file is kept, as it may be
    adapted to the own board, only the bitwidths are updated"""
    dest_host.mkdir(parents=True, exist_ok=True)
    file = dest_host / f"{board}_device.py"
    if not file.exists():
        copyfile(src=_get_template_path() / board / file.name, dst=file)
    for name, value in (("BITWIDTH_ADR", adr), ("BITWIDTH_DATA", data)):
        _replace_in_file(file, rf"(?m)^({name} = )\d+", str(value))


def _select_target_in_makefile(
    makefile: Path | None, dest: Path, device: str, package: str | None
) -> None:
    path2makefile = makefile if makefile is not None else dest.parent / "Makefile"
    if path2makefile.is_file():
        set_makefile_target(path2makefile, device=device, package=package)


def _copy_design_files(src_device: Path, src_common: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    # The test runner (`*_runner.py`) of a board lies next to its design files, but is copied into the test folder.
    # Its own test (`*_test.py`) checks the template in this repo and is not copied
    skip = ignore_patterns("*_runner.py", "*_test.py", "*_device.py", "__pycache__")
    if not src_common == Path("."):
        copytree(src=src_common, dst=dest, dirs_exist_ok=True, ignore=skip)
    if not src_device == Path("."):
        copytree(src=src_device, dst=dest, dirs_exist_ok=True, ignore=skip)


def copy_design_arty7_files(
    dest: Path = _get_basic_path(),
    dest_tests: Path | None = None,
    makefile: Path | None = None,
    bitwidth_adr: int = DEFAULT_BITWIDTH_ADR,
    bitwidth_data: int = DEFAULT_BITWIDTH_DATA,
    dest_host: Path | None = None,
) -> None:
    """Function for copying the design files and the cocotb tests to test structures on FPGA (here: DevBoard Digilent Arty A7)
    :param dest:        Path with destination folder to copy all design files into
    :param dest_tests:  Path with destination folder to copy the cocotb tests (testbenches, runner `arty7_test.py` and `cocotb_funcs.py`) into
                        [Default: folder `tests` next to the destination folder of the design files]
    :param makefile:    Path to the Makefile, in which DEVICE and PACKAGE of the board are selected
                        [Default: file `Makefile` next to the destination folder of the design files, skipped if it does not exist]
    :param bitwidth_adr:    Number of bits of the address field of a frame (at least 4)
    :param bitwidth_data:   Number of bits of the data field of a frame (8 or 16)
    :param dest_host:       Path with destination folder for the python file which runs the tests on the device
                            [Default: folder `host` next to the destination folder of the design files]
    :return:            None
    """
    _check_bitwidths(bitwidth_adr, bitwidth_data)
    dest_tests = dest_tests if dest_tests is not None else dest.parent / "tests"
    path2device = _get_template_path() / "arty7"
    path2common = _get_template_path() / "common"
    _copy_design_files(
        src_device=path2device,
        src_common=path2common,
        dest=dest,
    )
    _copy_cocotb_files(
        board="arty7",
        interface="uart",
        dest_tests=dest_tests,
    )
    _set_bitwidths(dest, dest_tests, "arty7", "uart", bitwidth_adr, bitwidth_data)
    dest_host = dest_host if dest_host is not None else dest.parent / "host"
    _copy_host_file("arty7", dest_host, bitwidth_adr, bitwidth_data)
    _select_target_in_makefile(makefile=makefile, dest=dest, device="AMD", package="xc7a100tcsg324-1")


def copy_design_env5_files(
    dest: Path = _get_basic_path(),
    dest_tests: Path | None = None,
    makefile: Path | None = None,
    bitwidth_adr: int = DEFAULT_BITWIDTH_ADR,
    bitwidth_data: int = DEFAULT_BITWIDTH_DATA,
    dest_host: Path | None = None,
) -> None:
    """Function for copying the design files and the cocotb tests to test structures on FPGA (here: elasticAI.env5)
    :param dest:        Path with destination folder to copy all design files into
    :param dest_tests:  Path with destination folder to copy the cocotb tests (testbenches, runner `env5_test.py` and `cocotb_funcs.py`) into
                        [Default: folder `tests` next to the destination folder of the design files]
    :param makefile:    Path to the Makefile, in which DEVICE and PACKAGE of the board are selected
                        [Default: file `Makefile` next to the destination folder of the design files, skipped if it does not exist]
    :param bitwidth_adr:    Number of bits of the address field of a frame (at least 4)
    :param bitwidth_data:   Number of bits of the data field of a frame (8 or 16)
    :param dest_host:       Path with destination folder for the python file which runs the tests on the device
                            [Default: folder `host` next to the destination folder of the design files]
    :return:            None
    """
    _check_bitwidths(bitwidth_adr, bitwidth_data)
    dest_tests = dest_tests if dest_tests is not None else dest.parent / "tests"
    path2device = _get_template_path() / "env5"
    path2common = _get_template_path() / "common"
    _copy_design_files(
        src_device=path2device,
        src_common=path2common,
        dest=dest,
    )
    _copy_cocotb_files(
        board="env5",
        interface="spi",
        dest_tests=dest_tests,
    )
    _set_bitwidths(dest, dest_tests, "env5", "spi", bitwidth_adr, bitwidth_data)
    dest_host = dest_host if dest_host is not None else dest.parent / "host"
    _copy_host_file("env5", dest_host, bitwidth_adr, bitwidth_data)
    _select_target_in_makefile(makefile=makefile, dest=dest, device="AMD", package="xc7s50ftgb196-1")


def copy_design_env6mini_files(
    dest: Path = _get_basic_path(),
    dest_tests: Path | None = None,
    makefile: Path | None = None,
    bitwidth_adr: int = DEFAULT_BITWIDTH_ADR,
    bitwidth_data: int = DEFAULT_BITWIDTH_DATA,
    dest_host: Path | None = None,
) -> None:
    """Function for copying the design files and the cocotb tests to test structures on FPGA (here: elasticAI.env6-mini)
    :param dest:        Path with destination folder to copy all design files into
    :param dest_tests:  Path with destination folder to copy the cocotb tests (testbenches, runner `env6_mini_test.py` and `cocotb_funcs.py`) into
                        [Default: folder `tests` next to the destination folder of the design files]
    :param makefile:    Path to the Makefile, in which DEVICE and PACKAGE of the board are selected
                        [Default: file `Makefile` next to the destination folder of the design files, skipped if it does not exist]
    :param bitwidth_adr:    Number of bits of the address field of a frame (at least 4)
    :param bitwidth_data:   Number of bits of the data field of a frame (8 or 16)
    :param dest_host:       Path with destination folder for the python file which runs the tests on the device
                            [Default: folder `host` next to the destination folder of the design files]
    :return:            None
    """
    _check_bitwidths(bitwidth_adr, bitwidth_data)
    dest_tests = dest_tests if dest_tests is not None else dest.parent / "tests"
    path2device = _get_template_path() / "env6_mini"
    path2common = _get_template_path() / "common"
    _copy_design_files(
        src_device=path2device,
        src_common=path2common,
        dest=dest,
    )
    _copy_cocotb_files(
        board="env6_mini",
        interface="spi",
        dest_tests=dest_tests,
    )
    _set_bitwidths(dest, dest_tests, "env6_mini", "spi", bitwidth_adr, bitwidth_data)
    dest_host = dest_host if dest_host is not None else dest.parent / "host"
    _copy_host_file("env6_mini", dest_host, bitwidth_adr, bitwidth_data)
    _select_target_in_makefile(makefile=makefile, dest=dest, device="UP5K", package="sg48")


class TargetsSkeleton(Enum):
    FILTER = "filter"
    ROM = "rom"
    RAM = "ram"
    MATH_MULT = "math_mult"
    MATH_MAC = "math_mac"


def copy_skeleton(name: TargetsSkeleton, num_id: int, dest: Path) -> None:
    """Function for copying a skeleton to test structures on FPGAs
    :param name:    Name of skeleton file [filter, math_mult, math_mac, ram, rom]
    :param num_id:  ID number of skeleton
    :param dest:    Path with destination folder to copy all files into
    :return:        None
    """
    if name.value.lower() not in [t.value for t in TargetsSkeleton]:
        raise ValueError(f"{name.value} is not a valid skeleton name")

    path2design = _get_template_path() / "skeleton"
    dest.mkdir(parents=True, exist_ok=True)
    copyfile(
        src=path2design / f"skeleton_{name.value}.v".lower(),
        dst=dest / f"skeleton_{name.value}_{num_id}.v".lower(),
    )
