from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper import YamlConfigHandler
from elasticai.fpga_testing.definitions import ConfigurationID
from elasticai.fpga_testing.runner.cases import (
    EchoCase,
    ExperimentCase,
    FilterCase,
    MathCase,
    RamCase,
    RomCase,
)
from elasticai.fpga_testing.runner.interface_runner import InterfaceRunner

CASES: dict[ConfigurationID, type[ExperimentCase]] = {
    ConfigurationID.Echo: EchoCase,
    ConfigurationID.ROM_LUT: RomCase,
    ConfigurationID.RAM: RamCase,
    ConfigurationID.Math: MathCase,
    ConfigurationID.Filters: FilterCase,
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
    selected_dut=[1, 2],
)


def run_embedded_test(
    device: Callable[..., InterfaceRunner],
    settings: ExperimentSettings = DefaultSettingsExp,
    show_plots: bool = True,
) -> list[Path]:
    """Function for running the on-device test cases of all DUTs on the device with a selected type
    :param device:              Device class (or function), which is called with host and returns the device
    :param settings:            ExperimentSettings object (used, if there is no settings file yet)
    :param show_plots:          If true, showing and blocking the results
    :return:                    List with Path to actual test saving folder
    """
    settings = YamlConfigHandler(
        yaml_template=settings,
        path2yaml=get_path_to_project("config"),
        yaml_name="Config_Exp",
    ).get_class(ExperimentSettings)
    dut = device(host=settings.host)

    # The slot selects the skeleton in Verilog, its type (from the header) selects the test case
    selected = [
        (slot, config.dut_type)
        for slot, config in dut.get_dut_configs().items()
        if config.dut_type in settings.selected_dut
    ]
    for _, dut_type in selected:
        if dut_type == ConfigurationID.Nothing:
            raise ValueError("This testcase uses no structure - It is just disabling the environment")
        if dut_type not in CASES:
            raise NotImplementedError(f"No test case for DUT type {dut_type} available")

    list_paths = list()
    for idx, (slot, dut_type) in enumerate(selected):
        case = CASES[ConfigurationID(dut_type)](device=dut, slot=slot)
        list_paths.append(case.run(block_plot=show_plots and idx == len(selected) - 1))
    return list_paths
