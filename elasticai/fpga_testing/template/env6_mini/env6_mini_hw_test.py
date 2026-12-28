# The design is built in a temporary folder, it is only copied into build_hw if the test fails. Two modes:
#   1. Generate (default): design of the template of hw_measurements
#   2. Own design: hardware_test_fixture.set_design(Path("designs")) takes a copy of this project folder
# Further files can be added in both modes before build():
#   add_skeleton("ram")      further DUT in the next slot (1, 2, ...) with its own folder (01_ram)
#   add_srcs("my_bram.v")    modules of this skeleton, a file of the design with the same name is replaced
#   set_parameter("NAME", 8) parameter of top_module.v
import pytest

from elasticai.fpga_testing import InterfaceRunner
from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.on_device import HardwareTestFixture
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

pytest_plugins = ["elasticai.fpga_testing.on_device.hardware_pytest"]
pytest.importorskip("api", reason="Package `api` of the Python Client is not installed")


def id_bench(device: InterfaceRunner, echo_id: int) -> None:
    echo = device.get_dut_config(0)
    assert (echo.dut_type, echo.dut_id) == (ConfigurationID.Echo, echo_id)
    assert (echo.num_inputs, echo.num_outputs) == (1, 1)
    assert (echo.bitwidth_input, echo.bitwidth_output) == (16, 16)


def echo_bench(device: InterfaceRunner, values: list[int]) -> None:
    device.select_device_for_testing(0)
    for value in values:
        device.write_data([value])
        device.start()
        assert device.wait_until_ready().is_done
        assert device.read_data(1) == [value]
    assert device.get_status().num_results == len(values)
    assert device.get_dut_config(0).clock_cycles > 0


def reset_bench(device: InterfaceRunner) -> None:
    echo_bench(device, [0x1234])
    device.do_reset()
    status = device.get_status()
    assert (status.is_busy, status.is_done, status.num_results) == (False, False, 0)
    assert device.get_dut_config(0).clock_cycles == 0


@pytest.mark.hardware
def test_echo_id(hardware_test_fixture: HardwareTestFixture) -> None:
    hardware_test_fixture.build()
    [echo_id] = update_skeleton_ids(hardware_test_fixture.design_dir / "00_echo").values()
    hardware_test_fixture.write({"echo_id": echo_id}).run(id_bench)


@pytest.mark.hardware
@pytest.mark.parametrize("values", [[0, 1, 0x1234, 0x7FFF, 0x8000, 0xFFFF]])
def test_echo(hardware_test_fixture: HardwareTestFixture, values: list[int]) -> None:
    hardware_test_fixture.build()
    hardware_test_fixture.run(echo_bench)


@pytest.mark.hardware
def test_reset(hardware_test_fixture: HardwareTestFixture) -> None:
    hardware_test_fixture.build()
    hardware_test_fixture.run(reset_bench)
