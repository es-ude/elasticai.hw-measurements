from collections.abc import Callable, Collection, Mapping
from pathlib import Path

from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.runner.cases import (
    EchoCase,
    ExperimentCase,
    MacCase,
    MultCase,
    RamCase,
)
from elasticai.fpga_testing.runner.interface_runner import InterfaceRunner

# Cases for the types of elasticAI.creator (ROM_LUT, NeuralNetworks) and elasticAI.preprocessor (Filters,
# Preprocessor) are in these repos, they are handed over with the argument `cases` of run_embedded_test()
CASES: dict[ConfigurationID, type[ExperimentCase]] = {
    ConfigurationID.Echo: EchoCase,
    ConfigurationID.RAM: RamCase,
    ConfigurationID.MULT: MultCase,
    ConfigurationID.MAC: MacCase,
}


def run_embedded_test(
    device: Callable[..., InterfaceRunner],
    host: str = "auto",
    selected_dut: Collection[int] | None = None,
    show_plots: bool = True,
    cases: Mapping[int, Callable[..., ExperimentCase]] | None = None,
) -> list[Path]:
    """Function for running the on-device test cases of the DUTs on the device
    :param device:              Device class (or function), which is called with host and returns the device
    :param host:                Name of the host (e.g. COM port), "auto" searches the device
    :param selected_dut:        DUT types (ConfigurationID) for testing. None tests all DUTs with a test case, the others are
                                skipped with a message
    :param show_plots:          If true, showing and blocking the results
    :param cases:               Own test cases for DUT types (class or function, called with device and slot). They are
                                always run and replace the case of this package for the same type
    :return:                    List with Path to actual test saving folder
    """
    dut = device(host=host)

    cases = dict(cases or {})
    available: dict[int, Callable[..., ExperimentCase]] = {**CASES, **cases}
    # The slot selects the skeleton in Verilog, its type (from the header) selects the test case
    selected = list()
    for slot, config in dut.get_dut_configs().items():
        dut_type = config.dut_type
        if selected_dut is not None and dut_type not in selected_dut and dut_type not in cases:
            continue
        if dut_type in available:
            selected.append((slot, dut_type))
            continue

        message = (
            f"No test case for DUT type {dut_type} ({ConfigurationID(dut_type).name}) in slot {slot}"
        )
        if selected_dut is not None:
            raise NotImplementedError(f"{message}, add it with cases")
        print(f"{message}, it is skipped")

    list_paths = list()
    for idx, (slot, dut_type) in enumerate(selected):
        case = available[dut_type](device=dut, slot=slot)
        list_paths.append(case.run(block_plot=show_plots and idx == len(selected) - 1))
    return list_paths
