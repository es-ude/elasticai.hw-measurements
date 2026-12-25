import sys
from pathlib import Path

import pytest

from elasticai.fpga_testing.simulation.cocotb_runner import run_cocotb_sim

PATH_TESTS = Path(__file__).parent
PATH_DESIGNS = PATH_TESTS.parent / "designs"
INTERFACE = "spi"  # Set by copy_design_files()
# Higher baud rate for a shorter simulation
PARAMS = {"UART_CNT_BAUDRATE": 27} if INTERFACE == "uart" else {}


def _run_bench(bench: str) -> None:
    sys.path.insert(0, PATH_TESTS.as_posix())
    run_cocotb_sim(
        src_files=sorted(PATH_DESIGNS.rglob("*.v")),
        top_module_name="TOP_MODULE",
        cocotb_test_module=f"{INTERFACE}_{bench}",
        params=PARAMS,
        defines={"SIMULATION": 1},
    )


@pytest.mark.simulation
def test_echo() -> None:
    _run_bench("echo_bench")


@pytest.mark.simulation
def test_led() -> None:
    _run_bench("led_bench")
