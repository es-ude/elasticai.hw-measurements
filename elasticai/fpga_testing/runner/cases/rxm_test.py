import pytest

from elasticai.fpga_testing.definitions import ConfigurationDUT, ConfigurationID
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol

from .rxm import DefaultSettingsRxM, RamCase, RomCase, RxmCase


def make_case(case_class: type[RxmCase], num_outputs: int) -> RxmCase:
    case = object.__new__(case_class)
    case.settings = DefaultSettingsRxM
    case.frames = VerilogProtocol()
    case.header = ConfigurationDUT(12, 12, ConfigurationID.RAM, 1, num_outputs, num_outputs)
    return case


def test_rom_is_read_completely_several_times() -> None:
    [stream] = make_case(RomCase, 21).stimuli()
    assert len(stream) == (1 + 10 * 21 + 2) * 3


@pytest.mark.parametrize("error", [0, 1])
def test_ram_compares_the_read_values(error: int) -> None:
    case = make_case(RamCase, 60)
    case.stimuli()
    written = [int(value) * 16 for value in case._data_written]
    read = [written[0] ^ (error << 15), *written[1:]]
    # Answers: to the write frames (not relevant), to the read frames and to the empty frame
    result = case.evaluate([[0] * 60 + read + [0]], [1])
    assert case.check(result) is not bool(error)
