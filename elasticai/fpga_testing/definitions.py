from dataclasses import dataclass
from enum import IntEnum


class ProtocolRegisterID(IntEnum):
    Control = 0
    Write = 1
    Read = 2
    Header = 3


class ConfigurationID(IntEnum):
    """Types of the DUTs (4 bit in the header, see DATA_HEAD of the skeletons in Verilog)"""

    Nothing = 0
    Echo = 1
    ROM_LUT = 2
    RAM = 3
    MULT = 4
    Filters = 5
    EventWindower = 6
    NeuralNetworks = 7
    Preprocessor = 8
    MAC = 9
    UNKNOWN = 15

    @classmethod
    def _missing_(cls, value: object) -> "ConfigurationID":
        """All types which are not in the list are UNKNOWN"""
        return cls.UNKNOWN


@dataclass
class ConfigurationDUT:
    """Dataclass with information from the active DUT structure
    Attributes:
        bitwidth_input:     Integer with bitwidth of input
        bitwidth_output:    Integer with bitwidth of output
        dut_type:           DUT ID of active selected structure
        num_duts:           Number of DUTs implemented on the device
        num_outputs:        number of output samples
        num_inputs:         number of input samples
        dut_id:             64 bit ID of the skeleton
        clock_cycles:       Clock cycles of the last run (0: no result yet or not measurable, 2**20 - 1: overflow)
    """

    bitwidth_input: int
    bitwidth_output: int
    dut_type: int
    num_duts: int
    num_outputs: int
    num_inputs: int
    dut_id: int = 0
    clock_cycles: int = 0

    @property
    def get_dut_name(self) -> str:
        return ConfigurationID(self.dut_type).name


@dataclass(frozen=True)
class StatusDUT:
    """Dataclass with the status of the selected DUT
    Attributes:
        is_busy:        True as long as a new start is not possible
        is_done:        True if the last run has a result
        is_overflow:    True if the last run was longer than the cycle counter
        is_mod_ready:   MOD_RDY of the DUT, e.g. True if the first layer of a network can take a new run
        num_results:    Number of results since the DUT was selected or stopped (modulo 65536)
    """

    is_busy: bool
    is_done: bool
    is_overflow: bool
    is_mod_ready: bool
    num_results: int
