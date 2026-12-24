from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsMult:
    num_values: int  # Different values of each input
    signed_data: bool

    def get_data(self, bitwidth: int) -> np.ndarray:
        num = min(self.num_values, 2**bitwidth)
        data = np.linspace(start=0, stop=2**bitwidth - 1, num=num, dtype=int)
        return data - 2 ** (bitwidth - 1) if self.signed_data else data


DefaultSettingsMult = SettingsMult(num_values=32, signed_data=True)


class MultCase(ExperimentCase[SettingsMult]):
    """Testing SKELETON_MULT with all input combinations"""

    name = "mult"
    config_label = "Mult"

    def default_settings(self) -> SettingsMult:
        return DefaultSettingsMult

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_data

    @property
    def _data(self) -> np.ndarray:
        return self.settings.get_data(self.header.bitwidth_input)

    def get_data_input(self, data: np.ndarray) -> np.ndarray:
        return np.array([[x, y] for x in data for y in data], dtype=int)

    def get_data_output_reference(self, data: np.ndarray) -> np.ndarray:
        # The device transmits only the upper bits, if the result does not fit into the data field
        shift = max(0, 2 * self.header.bitwidth_input - self.header.bitwidth_output)
        return np.outer(data, data).flatten() >> shift

    def stimuli(self) -> list[bytes]:
        p = self.frames
        scaling = p.get_data_scaling_value(self.header.bitwidth_input)
        frames = [
            b"".join(p.write(adr, int(x) * scaling, self.is_signed) for adr, x in enumerate(inputs))
            + p.trigger()
            for inputs in self.get_data_input(self._data)
        ]
        return [b"".join(frames) + p.empty()]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        step = 1 + self.header.num_inputs
        scaling = self.frames.get_data_scaling_value(self.header.bitwidth_output)
        return {
            "process_time": durations,
            "data_in": [self._data],
            "data_out": [np.asarray(answers[0][step::step]) / scaling],
            "data_ref": [self.get_data_output_reference(self._data)],
        }

    def check(self, result: dict) -> bool:
        return np.array_equal(result["data_out"][0], result["data_ref"][0])

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_mult_arithmetic(
            result["data_out"][0], result["data_ref"][0], path2save=path.as_posix(), block_plot=block_plot
        )


@dataclass
class SettingsMac:
    num_runs: int  # Random input vectors
    bits_scale_bias: int  # Parameters of SKELETON_MAC, they are not part of the header
    bits_scale_dout: int


DefaultSettingsMac = SettingsMac(num_runs=50, bits_scale_bias=0, bits_scale_dout=0)


class MacCase(ExperimentCase[SettingsMac]):
    """Testing SKELETON_MAC with random values. Its inputs are the bias, the data and the weights"""

    name = "mac"
    config_label = "MAC"

    def default_settings(self) -> SettingsMac:
        return DefaultSettingsMac

    @property
    def is_signed(self) -> bool:
        return True

    def measure(self) -> dict:
        data_in = self.get_data_input()
        scaling_in = self.frames.get_data_scaling_value(self.header.bitwidth_input)
        scaling_out = self.frames.get_data_scaling_value(self.header.bitwidth_output)
        data_out = list()
        for inputs in data_in:
            self.device.write_data([int(x) * scaling_in for x in inputs], is_signed=True)
            self.device.start()
            self.device.wait_until_ready()
            data_out += self.device.read_data(1, is_signed=True)
        return {
            "data_in": data_in,
            "data_out": np.array(data_out) // scaling_out,
            "data_ref": self.get_data_output_reference(data_in),
        }

    def get_data_input(self) -> np.ndarray:
        limit = 2 ** (self.header.bitwidth_input - 1)
        data = np.random.randint(-limit, limit, size=(self.settings.num_runs, self.header.num_inputs))
        # Smaller values in the first half, otherwise most of the results are clamped
        small = max(1, round(np.sqrt(limit / (self.header.num_inputs // 2))))
        half = self.settings.num_runs // 2
        data[:half, 1:] = np.random.randint(-small, small + 1, size=data[:half, 1:].shape)
        return data

    def get_data_output_reference(self, data_in: np.ndarray) -> np.ndarray:
        num_params = self.header.num_inputs // 2
        bias, data, weights = np.split(data_in.astype(np.int64), [1, 1 + num_params], axis=1)
        total = (bias[:, 0] << self.settings.bits_scale_bias) + (data * weights).sum(axis=1)
        shift = self.settings.bits_scale_dout
        limit = 2 ** (self.header.bitwidth_output - 1)
        # MAC_CORE rounds half up and clamps the result
        return np.clip((total + ((1 << shift) >> 1)) >> shift, -limit, limit - 1)

    def check(self, result: dict) -> bool:
        return np.array_equal(result["data_out"], result["data_ref"])

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_mult_arithmetic(
            result["data_out"], result["data_ref"], path2save=path.as_posix(), block_plot=block_plot
        )


def plot_mult_arithmetic(
    data_out: np.ndarray, data_ref: np.ndarray, path2save: str = "", block_plot: bool = False
) -> None:
    """Function for plotting the arithmetic test results
    :param data_out:    Numpy array with output values
    :param data_ref:    Numpy array with reference values
    :param path2save:   Path for saving the results
    :param block_plot:  Blocking and showing plot
    :return:            None
    """
    plt.figure()
    plt.plot(data_ref, data_out, marker=".", linestyle="None", color=get_plot_color(0))
    plt.xlabel(r"Digital Input $x$")
    plt.ylabel(r"Digital Output $y$")

    mae = np.sum(np.abs(data_out - data_ref)) / data_ref.size
    plt.title(f"MAE = {mae:.4f}")

    plt.grid(True)
    plt.tight_layout(pad=0.5)
    if path2save:
        save_figure(plt, path2save, "arith_test")
    if block_plot:
        plt.show(block=True)
