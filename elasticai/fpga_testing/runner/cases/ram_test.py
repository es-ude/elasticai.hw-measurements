import pytest

from elasticai.fpga_testing.definitions import ConfigurationDUT, ConfigurationID
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol

from .ram import DefaultSettingsRam, RamCase


@pytest.mark.parametrize("error", [0, 1])
def test_ram_compares_the_read_values(error: int) -> None:
    case = object.__new__(RamCase)
    case.settings = DefaultSettingsRam
    case.frames = VerilogProtocol()
    case.header = ConfigurationDUT(12, 12, ConfigurationID.RAM, 1, 60, 60)
    case.stimuli()
    written = [int(value) * 16 for value in case._data_written]
    read = [written[0] ^ (error << 15), *written[1:]]
    # Answers: to the write frames (not relevant), to the read frames and to the empty frame
    result = case.evaluate([[0] * 60 + read + [0]], [1])
    assert case.check(result) is not bool(error)
