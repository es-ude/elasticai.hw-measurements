from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing.arithmetic import FxpParams
from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsRam:
    signed_data: bool


DefaultSettingsRam = SettingsRam(signed_data=False)


class RamCase(ExperimentCase[SettingsRam]):
    """Writing random values into the RAM and reading them back"""

    name = "ram"
    config_label = "RAM"
    _data_written: np.ndarray

    def default_settings(self) -> SettingsRam:
        return DefaultSettingsRam

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_data

    @property
    def _scaling(self) -> int:
        return self.frames.get_data_scaling_value(self.header.bitwidth_output)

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
        plot_memory(result["data_in"][0], result["data_out"][0], path.as_posix(), block_plot=block_plot)


def plot_memory(x_in: np.ndarray, x_out: np.ndarray, path: str = "", block_plot: bool = False) -> None:
    """Plotting the written and the read values
    Args:
        x_in:           Numpy array with data to store in memory
        x_out:          Numpy array with the answers to the write and the read frames
        path:           Path for saving the results
        block_plot:     Blocking and showing plot
    Returns:
        None
    """
    plt.figure()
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
        save_figure(plt, path, "memory")
    if block_plot:
        plt.show(block=True)
