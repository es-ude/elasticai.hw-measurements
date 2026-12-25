from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper import YamlConfigHandler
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


@dataclass(frozen=True)
class ExperimentSettings:
    """Class for handling the experiment
    Attributes:
        host:           Name of the host (e.g. COM port), "auto" searches the device
        selected_dut:   List with the DUT types (ConfigurationID) for testing
    """

    host: str
    selected_dut: list


DefaultSettingsExp = ExperimentSettings(
    host="auto",
    selected_dut=[int(dut_type) for dut_type in CASES],
)


def run_embedded_test(
    device: Callable[..., InterfaceRunner],
    settings: ExperimentSettings = DefaultSettingsExp,
    show_plots: bool = True,
    cases: Mapping[int, Callable[..., ExperimentCase]] | None = None,
) -> list[Path]:
    """Function for running the on-device test cases of all DUTs on the device with a selected type
    :param device:              Device class (or function), which is called with host and returns the device
    :param settings:            ExperimentSettings object (used, if there is no settings file yet)
    :param show_plots:          If true, showing and blocking the results
    :param cases:               Own test cases for DUT types (class or function, called with device and slot). They are
                                always run and replace the case of this package for the same type
    :return:                    List with Path to actual test saving folder
    """
    settings = YamlConfigHandler(
        yaml_template=settings,
        path2yaml=get_path_to_project("config"),
        yaml_name="Config_Exp",
    ).get_class(ExperimentSettings)
    dut = device(host=settings.host)

    cases = dict(cases or {})
    available: dict[int, Callable[..., ExperimentCase]] = {**CASES, **cases}
    # The slot selects the skeleton in Verilog, its type (from the header) selects the test case
    selected = [
        (slot, config.dut_type)
        for slot, config in dut.get_dut_configs().items()
        if config.dut_type in settings.selected_dut or config.dut_type in cases
    ]
    for _, dut_type in selected:
        if dut_type == ConfigurationID.Nothing:
            raise ValueError("This testcase uses no structure - It is just disabling the environment")
        if dut_type not in available:
            raise NotImplementedError(
                f"No test case for DUT type {dut_type} ({ConfigurationID(dut_type).name}) available, add it with cases"
            )

    list_paths = list()
    for idx, (slot, dut_type) in enumerate(selected):
        case = available[dut_type](device=dut, slot=slot)
        list_paths.append(case.run(block_plot=show_plots and idx == len(selected) - 1))
    return list_paths
