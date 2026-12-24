from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib import pyplot as plt
from scipy.signal import find_peaks, firwin, freqs, freqz, iirfilter

from elasticai.fpga_testing._helper.signal_generator import generate_noise, generate_sinusoidal_waveform
from elasticai.fpga_testing.runner.cases.base import ExperimentCase
from elasticai.hw_measurements.plots import get_plot_color, save_figure


@dataclass
class SettingsBode:
    # Parameters for Sweep
    sampling_rate: float
    freq_start: float
    freq_stop: float
    total_steps: int
    num_iterations_period: int
    signed_data: bool
    # Parameters for Reference Filter Design
    ref_filter_order: int
    ref_filter_iir: bool
    ref_filter_corner: list
    ref_filter_ftype: str
    ref_filter_btype: str

    @property
    def get_frequency_range_log(self) -> list:
        return [float(np.log10(self.freq_start)), float(np.log10(self.freq_stop))]


DefaultSettingsBode = SettingsBode(
    sampling_rate=2e3,
    freq_start=1e1,
    freq_stop=1e3,
    total_steps=11,
    num_iterations_period=10,
    signed_data=True,
    ref_filter_order=2,
    ref_filter_iir=True,
    ref_filter_corner=[100],
    ref_filter_ftype="butter",
    ref_filter_btype="low",
)


class FilterCase(ExperimentCase[SettingsBode]):
    """Extracting the Bode diagram of filter/amplifier circuits with a frequency sweep"""

    name = "filter"
    config_label = "Bode"
    _waveforms: list[np.ndarray]

    def default_settings(self) -> SettingsBode:
        return DefaultSettingsBode

    @property
    def is_signed(self) -> bool:
        return self.settings.signed_data

    @property
    def _scaling(self) -> int:
        return self.frames.get_data_scaling_value(self.header.bitwidth_output)

    def generate_sinusoidal_signal(
        self, f_sig: float, no_periods: int = 10, sigma_noise=0.0
    ) -> tuple[np.ndarray, np.ndarray]:
        """Generating a Numpy array with sinusoidal waveform and time vector for testing
        Args:
            f_sig:          Target frequency
            no_periods:     Number of periods for testing
            sigma_noise:    Noise distribution (if 0.0 then disabled)
        Return:
            Two numpy arrays (time and signal)
        """
        discrete_time, data_signal = generate_sinusoidal_waveform(
            f_sig=f_sig,
            fs=self.settings.sampling_rate,
            no_periods=no_periods,
            bitwidth=self.header.bitwidth_output,
            signed_out=self.settings.signed_data,
        )
        if sigma_noise > 0.0:
            data_signal += generate_noise(
                time=discrete_time, sigma=sigma_noise, bit=self.header.bitwidth_output
            )
        return discrete_time, data_signal

    def stimuli(self) -> list[bytes]:
        f_sig, _ = self.generate_func_variables()
        self._waveforms = [
            self.generate_sinusoidal_signal(f, self.settings.num_iterations_period)[1] for f in f_sig
        ]
        return [self._stream_values(waveform, self._scaling) for waveform in self._waveforms]

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        f_sig, bode_ref = self.generate_func_variables()
        # Each value needs two frames (write, trigger) and the DUT answers two frames later
        data_out = [np.asarray(answer[2::2]) / self._scaling for answer in answers]
        bode = [
            self.extract_gain_phase(f_sig=f, xin=xin, xout=xout)
            for f, xin, xout in zip(f_sig, self._waveforms, data_out)
        ]
        return {
            "process_time": durations,
            "data_in": self._waveforms,
            "data_out": data_out,
            "gain_dut": [gain for gain, _ in bode],
            "phase_dut": [phase for _, phase in bode],
            "gain_emu": bode_ref["gain"],
            "phase_emu": bode_ref["phase"],
            "f_sig": f_sig,
            "f_smp": self.settings.sampling_rate,
        }

    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        plot_bode(result["f_sig"], result, path.as_posix(), block_plot=block_plot)

    def extract_gain_phase(
        self, f_sig: float, xin: np.ndarray, xout: np.ndarray, start_period=3
    ) -> tuple[float, float]:
        """Extracting Gain und Phase from two transient signal (original and feedback from device)
        Args:
            f_sig:          Frequency of target waveform
            xin:            Transient signal from original input
            xout:           Transient signal get from device
            start_period:   Number of period to start processing
        Return:
            Two floating values with Gain (dB) and Phase (°)
        """
        # --- Cutting signals to specific time range
        start_look = round(start_period * self.settings.sampling_rate / f_sig) - 1
        end_look = round(self.settings.sampling_rate / f_sig) - 1
        xin0 = xin[start_look:-end_look]
        xout0 = xout[start_look:-end_look]

        # --- Calculation of total amplitudes
        in_max = np.max(xin0)
        in_min = np.min(xin0)
        out_max = np.max(xout0)
        out_min = np.min(xout0)

        # --- Calculation of total delay
        dly0 = []
        period_length = round(0.5 * self.settings.sampling_rate / f_sig)
        x0 = find_peaks(xin0, distance=period_length)[0]
        x1 = find_peaks(xout0, distance=period_length)[0]
        try:
            for idx, (val0, val1) in enumerate(zip(x0, x1)):
                dt = val0 - val1
                dly0.append(dt)
        except:
            dly0 = [0, 0]

        # Converting signals to metric
        dly = np.mean(np.array(dly0))
        phase = float(360 * dly * f_sig / self.settings.sampling_rate)
        gain = float(20 * np.log10((out_max - out_min) / (in_max - in_min)))

        return gain, phase

    def generate_func_variables(self) -> tuple[np.ndarray, dict]:
        """Generating the reference design variables for run sweep (from YAML settings)"""
        f_sig = np.logspace(
            start=self.settings.get_frequency_range_log[0],
            stop=self.settings.get_frequency_range_log[1],
            num=self.settings.total_steps,
            endpoint=True,
        )
        return f_sig, filter_response(f_sig, self.settings)


def filter_response(freq: np.ndarray, settings: SettingsBode) -> dict:
    """Gain and phase of the reference filter
    Args:
        freq:           Numpy array with frequencies
        settings:       Settings with the reference filter
    Return:
        Dictionary with the gain and the phase (°) for each frequency
    """
    order, corner = settings.ref_filter_order, np.array(settings.ref_filter_corner, dtype=float)
    btype = {"low": "lowpass", "high": "highpass"}.get(
        settings.ref_filter_btype, settings.ref_filter_btype
    )
    if settings.ref_filter_iir:
        coeff_b, coeff_a = iirfilter(
            N=order, Wn=np.squeeze(corner), btype=btype, ftype=settings.ref_filter_ftype, analog=True
        )
        response = freqs(coeff_b, coeff_a, worN=freq)[1]
    else:
        if btype == "all":  # Only a delay
            coeff_b = np.eye(order + 1)[order]
        else:
            coeff_b = firwin(order, cutoff=corner, fs=settings.sampling_rate, pass_zero=btype)
        response = freqz(coeff_b, fs=settings.sampling_rate, worN=freq)[1]
    return {"gain": np.abs(response), "phase": np.angle(response, deg=True)}


def plot_bode(f_sig: np.ndarray, data_dut: dict, path: str = "", block_plot: bool = False) -> None:
    """Plotting the bode diagram of selected device under test
    Args:
        f_sig:          Numpy array with signal frequencies
        data_dut:       Dictionary with results
        path:           Path for saving the figure
        block_plot:     Blocking and showing plot
    Return:
        None
    """
    gain_dut = np.array(data_dut["gain_dut"])
    phase_dut = np.array(data_dut["phase_dut"])

    # --- Configure plot
    plt.figure()
    ax0 = plt.subplot(211)
    ax1 = plt.subplot(212)

    # --- Plot: DUT
    ax0.semilogx(f_sig, gain_dut, marker=".", markersize=4, color=get_plot_color(0), label="DUT")
    ax0.set_ylabel("Gain (dB)")
    ax0.grid(True)

    ax1.semilogx(f_sig, phase_dut, marker=".", markersize=4, color=get_plot_color(0))
    ax1.set_ylabel("Phase (°)")
    ax1.set_xlabel("Sampling frequency f_s (Hz)")
    ax1.grid(True)

    ax1.set_ylim(-180, 180)
    ax1.set_yticks(range(-180, 180, 45))

    # --- Plot: EMU
    ax0.semilogx(
        f_sig,
        20 * np.log10(data_dut["gain_emu"]),
        marker=".",
        markersize=4,
        color=get_plot_color(1),
        label="Emulation",
    )
    ax1.semilogx(f_sig, data_dut["phase_emu"], marker=".", markersize=4, color=get_plot_color(1))

    ax0.legend()
    plt.tight_layout(pad=0.5)
    if path:
        save_figure(plt, path, "bode_plot")
    if block_plot:
        plt.show(block=True)
