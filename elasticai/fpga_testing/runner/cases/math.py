from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsMult:
    input_size: int
    bitwidth_data: int
    step_size: int
    signed_data: bool

    @property
    def generate_data_unsigned(self) -> np.ndarray:
        return np.linspace(
            start=0,
            stop=(2**self.bitwidth_data) - 1,
            num=int((2**self.bitwidth_data) / self.step_size),
            endpoint=True,
            dtype=int,
        )

    @property
    def generate_data_signed(self) -> np.ndarray:
        return self.generate_data_unsigned - 2 ** (self.bitwidth_data - 1)

    @property
    def get_data(self) -> np.ndarray:
        return self.generate_data_signed if self.signed_data else self.generate_data_unsigned


DefaultSettingsMult = SettingsMult(input_size=2, bitwidth_data=8, step_size=8, signed_data=True)


class MathCase(ExperimentCase[SettingsMult]):
    """Testing arithmetic operations (e.g. multiplication) with all input combinations"""

    name = "math"
    config_label = "Math"

    def default_settings(self) -> SettingsMult:
        return replace(
            DefaultSettingsMult,
            input_size=self.header.num_inputs,
            bitwidth_data=self.header.bitwidth_input,
        )

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_data

    def get_data_input(self, data: np.ndarray) -> np.ndarray:
        match self.header.num_inputs:
            case 1:
                data_asym = [[x] for x in data]
            case 2:
                data_asym = [[x, y] for x in data for y in data]
            case _:
                data_asym = list()
        return np.array(data_asym, dtype=int)

    def get_data_output_reference(self, data: np.ndarray) -> np.ndarray:
        match self.header.num_inputs:
            case 1:
                data_asym = data.tolist()
            case 2:
                data_asym = [x for val in data for x in (val * data)]
            case _:
                data_asym = list()
        return np.array(data_asym, dtype=int)

    def stimuli(self) -> list[bytes]:
        return [
            self.frames.preparing_data_arithmetic_architecture(
                signal=self.get_data_input(self.settings.get_data).tolist(),
                bit_position_start=self.device.get_data_scaling_value(self.header.bitwidth_input),
                is_signed=self.is_signed,
            )
        ]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        step = 1 + self.header.num_inputs
        scaling = self.device.get_data_scaling_value(self.header.bitwidth_output)
        data_used = self.settings.get_data
        return {
            "process_time": durations,
            "data_in": [data_used],
            "data_out": [np.asarray(answers[0][step::step]) / scaling],
            "data_ref": [self.get_data_output_reference(data_used)],
        }

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_mult_arithmetic(
            result["data_out"][0], result["data_ref"][0], path2save=path.as_posix(), block_plot=block_plot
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
