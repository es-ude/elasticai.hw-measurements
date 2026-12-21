from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper import YamlConfigHandler
from elasticai.fpga_testing.arithmetic import FxpParams
from elasticai.fpga_testing.runner.exp_runner import ExperimentMain
from elasticai.fpga_testing.runner.interface_runner import InterfaceRunner
from elasticai.fpga_testing.runner.prepare_funcs import DataProcessor
from elasticai.hw_measurements import save_measurement
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsRxM:
    num_repetitions: int
    bitwidth_rom: int
    adrwidth_rom: int
    signed_rom: bool

    @property
    def get_num_cycles(self) -> int:
        return self.num_repetitions * (2**self.adrwidth_rom)


DefaultSettingsRxM = SettingsRxM(
    num_repetitions=10,
    bitwidth_rom=16,
    adrwidth_rom=6,
    signed_rom=False,
)


class ExperimentRxM(ExperimentMain):
    _device: InterfaceRunner
    __settings_rom: SettingsRxM
    __data_scaling_value: int

    def __init__(self, device: type[InterfaceRunner], device_id: int, use_ram: bool = False) -> None:
        """Class for running the ROM/LUT test on target device
        Args:
            device_id:  Integer value with device ID of test structure
        Returns:
            None
        """
        super().__init__(device=device)

        self.__header = self._device.get_dut_config(device_id)
        set = DefaultSettingsRxM
        set.adrwidth_rom = self.get_adrwidth_structure
        set.bitwidth_rom = self.get_bitwidth_structure
        type_device = "rom" if not use_ram else "ram"
        yaml_handler = YamlConfigHandler(
            set,
            yaml_name=f"Config_{device_id:03d}_{type_device.upper()}",
            path2yaml=get_path_to_project("config"),
        )
        self.__settings_rom = yaml_handler.get_class(SettingsRxM)
        self.__data_scaling_value = self._device._get_data_scaling_value(self.__settings_rom.bitwidth_rom)

    @property
    def get_adrwidth_structure(self) -> int:
        return int(np.ceil(np.log2(self.__header.num_outputs)))

    @property
    def get_number_adr(self) -> int:
        return int(self.__header.num_outputs)

    @property
    def get_bitwidth_structure(self) -> int:
        return self.__header.bitwidth_output

    @property
    def get_settings_func(self) -> SettingsRxM:
        return self.__settings_rom

    @property
    def get_low_bit(self) -> int:
        return FxpParams(
            total_bits=self.__settings_rom.bitwidth_rom,
            frac_bits=0,
            signed=self.__settings_rom.signed_rom,
        ).minimum_as_integer

    @property
    def get_high_bit(self) -> int:
        return FxpParams(
            total_bits=self.__settings_rom.bitwidth_rom,
            frac_bits=0,
            signed=self.__settings_rom.signed_rom,
        ).maximum_as_integer

    def preprocess_rom_data(self, num_samples: int) -> None:
        """Preprocessing the data in order to have the data stream suitable for tested device (hex and data frame)"""
        self._buffer_data_send = self._device.slice_data_for_transmission(
            DataProcessor().preparing_data_calling_architecture(num_repeat=num_samples)
        )

    def preprocess_ram_data(self, adr_start: int = 0) -> np.ndarray:
        """Preprocessing the data in order to have the data stream suitable for tested device (hex and data frame)"""
        if self.__settings_rom.adrwidth_rom > self.get_adrwidth_structure:
            raise ValueError(
                f"Selected ADRWIDTH ({self.__settings_rom.adrwidth_rom} vs. {self.get_adrwidth_structure}) is higher than on hardware implemented"
            )

        waveform_ana = np.random.randint(
            low=self.get_low_bit,
            high=self.get_high_bit,
            size=(self.get_number_adr - adr_start,),
            dtype=np.int32,
        )

        data_write_into_mem = DataProcessor().preparing_data_memory_write_architecture(
            signal=waveform_ana,
            adr_start=adr_start,
            bit_position_start=self.__data_scaling_value,
            is_signed=self.__settings_rom.signed_rom,
        )
        data_read_from_mem = DataProcessor().preparing_data_memory_read_architecture(
            signal=np.zeros_like(waveform_ana),
            adr_start=adr_start,
            bit_position_start=self.__data_scaling_value,
            is_signed=self.__settings_rom.signed_rom,
        )
        self._buffer_data_send = self._device.slice_data_for_transmission(
            data_write_into_mem + data_read_from_mem
        )
        return waveform_ana

    def postprocess_data(self) -> np.ndarray:
        """Post-processing the data from device to have in readable format and numpy format"""
        data_return = self._device.slice_data_from_transmission(
            data=self._buffer_data_get, is_signed=self.__settings_rom.signed_rom
        )
        return np.asarray(data_return) / self.__data_scaling_value


def run_rom_test_on_target(
    device: type[InterfaceRunner], device_id: int, block_plot: bool = False
) -> Path:
    """Function for testing the ROM on target device (incl. call and plot results)
    :param device:      Device class with InterfaceRunner interface
    :param device_id:   Integer value with device ID of test structure
    :param block_plot:  If true, plot blocks instead of lines
    :return: None
    """
    # --- Preparing Test
    exp0 = ExperimentRxM(device=device, device_id=device_id, use_ram=False)
    settings_rom = exp0.get_settings_func

    # Control Routine
    data_dut = {"process_time": [], "data_out": []}

    exp0.init_experiment(f"rom_{device_id:02d}")
    exp0.preprocess_rom_data(settings_rom.get_num_cycles)
    time_run = exp0.do_inference(device_id)
    data_out = exp0.postprocess_data()

    # Saving results
    data_dut["process_time"].append(time_run)
    data_dut["data_out"].append(data_out)

    save_measurement(exp0.get_path2run / "results_rom.h5", data_dut, settings=settings_rom)
    plot_call(x_in=data_out, x_out=data_out, path=exp0.get_path2run.as_posix(), block_plot=block_plot)
    return exp0.get_path2run


def run_ram_test_on_target(
    device: type[InterfaceRunner], device_id: int, block_plot: bool = False
) -> Path:
    """Function for testing the RAM on target device (incl. call and plot results)
    :param device:      Device class with InterfaceRunner interface
    :param device_id:   Integer value with device ID of test structure
    :param block_plot:  If true, plot blocks instead of lines
    :return: None
    """
    # --- Preparing Test
    exp0 = ExperimentRxM(device=device, device_id=device_id, use_ram=True)

    # Control Routine
    data_dut = {"process_time": [], "data_in": [], "data_out": []}

    exp0.init_experiment(f"ram_{device_id:02d}")
    data_in = exp0.preprocess_ram_data(0)
    time_run = exp0.do_inference(device_id)
    data_out = exp0.postprocess_data()

    # Saving results
    data_dut["process_time"].append(time_run)
    data_dut["data_in"].append(data_in)
    data_dut["data_out"].append(data_out)

    save_measurement(exp0.get_path2run / "results_ram.h5", data_dut, settings=exp0.get_settings_func)
    plot_call(data_in, data_out, exp0.get_path2run.as_posix(), block_plot=block_plot)
    return exp0.get_path2run


def plot_call(x_in: np.ndarray, x_out: np.ndarray, path: str = "", block_plot: bool = False) -> None:
    """Plotting the signals from calling the DUT
    Args:
        x_in:           Numpy array with data to store in memory
        x_out:          Numpy array with data read from memory after writing
        path:           Path for saving the results
        block_plot:     Blocking and showing plot
    Returns:
        None
    """
    start_pos = x_in.size + 1
    plt.figure()
    plt.plot(x_in, marker=".", markersize=4, color=get_plot_color(0), label="Write")
    plt.plot(x_out[start_pos:], marker="o", markersize=4, color=get_plot_color(1), label="Read")

    plt.xlim([0, x_in.size])
    plt.xlabel("Call Iteration")
    plt.ylabel(r"X_${out}$")

    plt.grid()
    plt.legend()
    plt.tight_layout(pad=0.5)
    if path:
        save_figure(plt, path, "call_lut")
    if block_plot:
        plt.show(block=True)
