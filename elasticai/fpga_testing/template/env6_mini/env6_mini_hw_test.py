"""Tests on a real elasticAI.env6-mini. The fixture builds the bitstream of the design, writes it into the flash of the FPGA
and runs a testbench with the InterfaceRunner of the board. copy_design_files() copies this file into the folder `tests` of a
project. In a runtime it can be moved to `2_api`, which has the package `api`. It tests the design of the project"""

from pathlib import Path

import pytest

from elasticai.fpga_testing import InterfaceRunner
from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]
pytestmark = pytest.mark.hardware

PATH_PROJECT = Path(__file__).parent.parent
PATHS_DESIGNS = (PATH_PROJECT / "designs", PATH_PROJECT / "1_fpga" / "designs")
ECHO_SLOT = 0


@pytest.fixture(autouse=True)
def runtime_api() -> None:
    pytest.importorskip("api", reason="Package `api` of the runtime (folder 2_api) is not installed")


@pytest.fixture
def hardware_test_fixture(hardware_test_fixture):
    """Design of the project, without one (in the package itself) the template is used"""
    for path in PATHS_DESIGNS:
        if path.is_dir():
            return hardware_test_fixture.set_design(path)
    return hardware_test_fixture


def id_bench(device: InterfaceRunner, echo_id: int) -> None:
    echo = device.get_dut_configs()[ECHO_SLOT]
    assert echo.dut_type == ConfigurationID.Echo
    assert echo.dut_id == echo_id
    assert (echo.num_inputs, echo.num_outputs) == (1, 1)
    assert (echo.bitwidth_input, echo.bitwidth_output) == (16, 16)


def echo_bench(device: InterfaceRunner, values: list[int]) -> None:
    device.select_device_for_testing(ECHO_SLOT)
    received = []
    for value in values:
        device.write_data([value])
        device.start()
        assert device.wait_until_ready().is_done
        received += device.read_data(1)
    assert received == values
    assert device.get_status().num_results == len(values)
    assert device.get_dut_config(ECHO_SLOT).clock_cycles > 0


def reset_bench(device: InterfaceRunner) -> None:
    device.select_device_for_testing(ECHO_SLOT)
    device.write_data([0x1234])
    device.start()
    assert device.wait_until_ready().is_done

    device.do_reset()
    device.select_device_for_testing(ECHO_SLOT)
    status = device.get_status()
    assert (status.is_busy, status.is_done, status.num_results) == (False, False, 0)
    assert device.get_dut_config(ECHO_SLOT).clock_cycles == 0


def test_echo_id(hardware_test_fixture) -> None:
    hardware_test_fixture.build()
    [echo_id] = update_skeleton_ids(hardware_test_fixture.design_dir / "00_echo").values()
    hardware_test_fixture.write({"echo_id": echo_id}).run(id_bench)


@pytest.mark.parametrize("values", [[0, 1, 0x1234, 0x7FFF, 0x8000, 0xFFFF]], ids=["corner_values"])
def test_echo(hardware_test_fixture, values: list[int]) -> None:
    hardware_test_fixture.build()
    hardware_test_fixture.run(echo_bench)


def test_reset(hardware_test_fixture) -> None:
    hardware_test_fixture.build()
    hardware_test_fixture.run(reset_bench)
