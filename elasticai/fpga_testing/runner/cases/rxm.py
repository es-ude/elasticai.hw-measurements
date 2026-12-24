from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing.arithmetic import FxpParams
from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsRxM:
    num_repetitions: int
    signed_rom: bool


DefaultSettingsRxM = SettingsRxM(num_repetitions=10, signed_rom=False)


class RxmCase(ExperimentCase[SettingsRxM]):
    """Common part of the ROM and RAM test"""

    def default_settings(self) -> SettingsRxM:
        return DefaultSettingsRxM

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_rom

    @property
    def _scaling(self) -> int:
        return self.frames.get_data_scaling_value(self.header.bitwidth_output)


class RomCase(RxmCase):
    """Calling the ROM/LUT and reading the values"""

    name = "rom"
    config_label = "ROM"

    def stimuli(self) -> list[bytes]:
        p = self.frames
        num_cycles = self.settings.num_repetitions * self.header.num_outputs
        return [p.write(0, 1) + num_cycles * p.trigger() + 2 * p.empty()]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        return {"process_time": durations, "data_out": [np.asarray(answers[0]) / self._scaling]}

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_call(None, result["data_out"][0], path=path.as_posix(), block_plot=block_plot)


class RamCase(RxmCase):
    """Writing random values into the RAM and reading them back"""

    name = "ram"
    config_label = "RAM"
    _data_written: np.ndarray

    def stimuli(self) -> list[bytes]:
        limits = FxpParams(total_bits=self.header.bitwidth_output, frac_bits=0, signed=self.is_signed)
        self._data_written = np.random.randint(
            low=limits.minimum_as_integer,
            high=limits.maximum_as_integer,
            size=(self.header.num_outputs,),
            dtype=np.int32,
        )
        p = self.frames
        write = [
            p.write(adr, int(value) * self._scaling, self.is_signed)
            for adr, value in enumerate(self._data_written)
        ]
        read = [p.read(adr) for adr in range(len(self._data_written))]
        return [b"".join(write + read) + p.empty()]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        return {
            "process_time": durations,
            "data_in": [self._data_written],
            "data_out": [np.asarray(answers[0]) / self._scaling],
        }

    def check(self, result: dict) -> bool:
        written, answers = result["data_in"][0], result["data_out"][0]
        # The answers to the write frames are in front
        return np.array_equal(answers[written.size : 2 * written.size], written)

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_call(result["data_in"][0], result["data_out"][0], path.as_posix(), block_plot=block_plot)


def plot_call(
    x_in: np.ndarray | None, x_out: np.ndarray, path: str = "", block_plot: bool = False
) -> None:
    """Plotting the signals from calling the DUT
    Args:
        x_in:           Numpy array with data to store in memory (None, if only reading)
        x_out:          Numpy array with data read from memory after writing
        path:           Path for saving the results
        block_plot:     Blocking and showing plot
    Returns:
        None
    """
    plt.figure()
    if x_in is None:
        plt.plot(x_out, marker=".", markersize=4, color=get_plot_color(1), label="Read")
    else:
        start_pos = x_in.size  # The answers to the write frames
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
