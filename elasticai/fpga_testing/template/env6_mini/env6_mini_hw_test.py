import pytest

from elasticai.fpga_testing import InterfaceRunner
from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.verilog_hash import update_skeleton_ids

ECHO_SLOT = 1


@pytest.fixture(autouse=True)
def runtime_api() -> None:
    pytest.importorskip(
        "api", reason="Package `api` of elasticai.runtime.ENv6mini is not on the PYTHONPATH"
    )


def id_bench(device: InterfaceRunner, echo_id: int) -> None:
    configs = device.get_dut_configs()
    assert list(configs) == [ECHO_SLOT]
    echo = configs[ECHO_SLOT]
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


@pytest.mark.hardware
def test_template_id(hardware_test_fixture) -> None:
    hardware_test_fixture.build()
    [echo_id] = update_skeleton_ids(hardware_test_fixture.design_dir / "00_echo").values()
    hardware_test_fixture.write({"echo_id": echo_id}).run(id_bench)


@pytest.mark.hardware
@pytest.mark.parametrize("values", [[0, 1, 0x1234, 0x7FFF, 0x8000, 0xFFFF]], ids=["corner_values"])
def test_echo(hardware_test_fixture, values: list[int]) -> None:
    hardware_test_fixture.build()
    hardware_test_fixture.run(echo_bench)
