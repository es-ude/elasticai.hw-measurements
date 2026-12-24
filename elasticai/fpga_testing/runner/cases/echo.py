from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt

from elasticai.fpga_testing._helper.signal_generator import generate_sinusoidal_waveform
from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsEcho:
    sampling_rate: float
    freq_signal: float
    num_periods: int
    signed_data: bool

    def get_data_in(self, bitwidth: int) -> np.ndarray:
        return generate_sinusoidal_waveform(
            f_sig=self.freq_signal,
            fs=self.sampling_rate,
            no_periods=self.num_periods,
            bitwidth=bitwidth,
            signed_out=self.signed_data,
        )[1]


DefaultSettingsEcho = SettingsEcho(
    sampling_rate=5e2,
    freq_signal=1e1,
    num_periods=4,
    signed_data=False,
)


class EchoCase(ExperimentCase[SettingsEcho]):
    """Sending a sinusoidal waveform and getting it back"""

    name = "echo"
    config_label = "Echo"

    def default_settings(self) -> SettingsEcho:
        return DefaultSettingsEcho

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_data

    @property
    def _scaling(self) -> int:
        return self.frames.get_data_scaling_value(self.header.bitwidth_output)

    @property
    def _data_in(self) -> np.ndarray:
        return self.settings.get_data_in(self.header.bitwidth_output)

    def stimuli(self) -> list[bytes]:
        return [self._stream_values(self._data_in, self._scaling)]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        # Each value needs two frames (write, trigger) and the DUT answers two frames later
        data_out = np.asarray(answers[0][2::2]) / self._scaling
        return {"process_time": durations[0], "data_in": self._data_in, "data_out": data_out}

    def check(self, result: dict) -> bool:
        return np.array_equal(result["data_out"], result["data_in"])

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        num_samples = result["data_in"].shape[0]
        plot_transient(
            t0=np.arange(num_samples) / self.settings.sampling_rate,
            xin=result["data_in"],
            xout=result["data_out"],
            path=path.as_posix(),
            block_plot=block_plot,
            is_echo_test=True,
        )


def plot_transient(
    t0: np.ndarray,
    xin: np.ndarray,
    xout: np.ndarray,
    path: str = "",
    fsig: float = 0.0,
    block_plot: bool = False,
    is_echo_test: bool = False,
) -> None:
    """Plotting the transient signals
    Args:
        t0:             Numpy array with transient timestamp
        xin:            Numpy array with transient signal which is transferred to device
        xout:           Numpy array with transient signal which returns from device
        path:           Path for saving the results
        fsig:           Signal frequency
        block_plot:     Blocking and showing plot
        is_echo_test:   Echo test
    Returns:
        None
    """
    plt.figure()

    if fsig:
        xpos0 = np.argwhere(t0 >= 1 / fsig).flatten()[0]
        xpos1 = np.argwhere(t0 >= 5 / fsig).flatten()[0]

        plt.plot(
            t0[xpos0:xpos1],
            xin[xpos0:xpos1],
            marker=".",
            markersize=4,
            color=get_plot_color(0),
            label="Input",
        )
        plt.plot(
            t0[xpos0:xpos1],
            xout[xpos0:xpos1],
            marker=".",
            markersize=4,
            color=get_plot_color(1),
            label="Output",
        )
    else:
        plt.plot(t0, xin, marker=".", markersize=4, color=get_plot_color(0), label="Input")
        plt.plot(t0, xout, marker=".", markersize=4, color=get_plot_color(1), label="Output")

    plt.xlabel("Time / s")
    plt.ylabel("X_y")
    if is_echo_test:
        plt.title(f"MAE of Echo Test: {np.sum(np.abs(xin - xout))}")
    plt.legend(loc="upper left")

    plt.grid()
    plt.tight_layout(pad=0.5)
    if path:
        save_figure(plt, path, f"transient_{int(fsig)}Hz")
    if block_plot:
        plt.show(block=True)
