from logging import Logger, getLogger

import numpy as np

from elasticai.hw_measurements import FilterCharacteristics, FrequencyResponse, TransformSpectrum
from elasticai.hw_measurements.process.common import ProcessCommon
from elasticai.hw_measurements.process.spectral import find_peaks, gaussian_window


def window_method(window_size: int, method: str = "hamming") -> np.ndarray:
    """Generating window for smoothing transformation method.
    :param window_size:     Integer number with size of the window
    :param method:          Selection of window method ['': None, 'Hamming', 'gaussian', 'bartlett', 'blackman']
    :return:                Numpy array with window
    """
    methods_avai = {
        "hamming": np.hamming(window_size),
        "gaussian": gaussian_window(window_size, std=max(1, int(0.16 * window_size))),
        "hanning": np.hanning(window_size),
        "bartlett": np.bartlett(window_size),
        "blackman": np.blackman(window_size),
    }
    if method.lower() not in list(methods_avai.keys()):
        raise ValueError(f"Method {method} is not available")

    window = np.ones(window_size)
    for key in methods_avai.keys():
        if method.lower() == key:
            window = methods_avai[key]
    return window


def do_fft(y: np.ndarray, fs: float, method_window: str = "") -> TransformSpectrum:
    """Performing the Discrete Fast Fourier Transformation.
    :param y:   Transient input signal
    :param fs:  Sampling rate [Hz]
    :param method_window:   Selected window ['': None, 'Hamming', 'guassian', 'bartlett', 'blackman']
    :return:    Dataclass TransformSpectrum with the single-sided amplitude spectrum (same unit as y, for a
                sine with amplitude A the peak is A, the DC bin is the mean value)
    """
    fft_in = y
    gain_window = 1.0
    if method_window:
        window = window_method(window_size=y.size, method=method_window)
        fft_in = window * y
        gain_window = float(np.mean(window))  # Coherent gain of the window, so amplitudes stay correct
    # Single-sided amplitude spectrum: A * size / 2 is the peak of a sine with amplitude A
    fft_out = 2 / (y.size * gain_window) * np.abs(np.fft.fft(fft_in))
    fft_out[0] = fft_out[0] / 2
    freq = fs * np.fft.fftfreq(fft_out.size)

    # Taking positive range
    xsel = np.where(freq >= 0)
    fft_out = fft_out[xsel]
    freq = freq[xsel]
    return TransformSpectrum(freq=freq, spec=fft_out, sampling_rate=fs)


class MetricCalculator(ProcessCommon):
    _logger: Logger = getLogger(__name__)

    def __init__(self) -> None:
        """Class with constructors for processing the measurement results for extracting device-specific metrics"""
        super().__init__()

    def calculate_lsb_mean(self, stim_input: np.ndarray, daq_output: np.ndarray) -> float:
        """Function for calculating the mean Least Significant Bit (LSB) as the slope of the straight line through the end points
        :param stim_input:  Numpy array with stimulus input (strictly monotonic)
        :param daq_output:  Numpy array with DAQ output
        :return:            Float with mean LSB (unit: output per input, e.g. V per code of a DAC)
        """
        self._check_transfer(stim_input, daq_output)
        return float((daq_output[-1] - daq_output[0]) / (stim_input[-1] - stim_input[0]))

    @staticmethod
    def _check_transfer(stim_input: np.ndarray, daq_output: np.ndarray) -> None:
        assert daq_output.shape == stim_input.shape, "Dimension / shape mismatch"
        assert stim_input.ndim == 1 and stim_input.size > 1, "At least two points are needed"
        if np.any(np.diff(stim_input) == 0):
            raise ValueError("Stimulus input must not have two equal values in a row")

    @staticmethod
    def calculate_gain_from_transfer(stim_input: np.ndarray, src_output: np.ndarray) -> np.ndarray:
        """Function for extracting the gain of an electrical circuit using the transfer function test
        :param stim_input:  Numpy array with stimulus input
        :param src_output:  Numpy array with DAQ output (should have same unit like stim_input)
        :return:            Numpy array with gain value
        """
        assert src_output.shape == stim_input.shape, "Dimension / shape mismatch"
        return np.diff(src_output) / np.diff(stim_input)

    @staticmethod
    def calculate_lsb(stim_input: np.ndarray, daq_output: np.ndarray) -> np.ndarray:
        """Function for calculating the local Least Significant Bit (LSB) of each step of the transfer function
        :param stim_input:  Numpy array with stimulus input
        :param daq_output:  Numpy array with DAQ output
        :return:            Numpy array with LSB of each step (size: N-1; unit: output per input, e.g. V per code of a DAC)
        """
        assert daq_output.shape == stim_input.shape, "Dimension / shape mismatch"
        return np.diff(daq_output) / np.diff(stim_input)

    def calculate_dnl(self, stim_input: np.ndarray, daq_output: np.ndarray) -> np.ndarray:
        """Calculating the Differential Non-Linearity (DNL) of a transfer function from DAC/ADC
        The DNL of each step is the deviation of the local LSB from the mean LSB, related to the mean LSB.
        :param stim_input:  Numpy array with stimulus input
        :param daq_output:  Numpy array with DAQ output
        :return:            Numpy array with DNL of each step in LSB (size: N-1)
        """
        lsb_mean = self.calculate_lsb_mean(stim_input, daq_output)
        if lsb_mean == 0.0:
            raise ValueError("Mean LSB is zero, DNL is not defined")
        return self.calculate_lsb(stim_input, daq_output) / lsb_mean - 1

    def calculate_inl(
        self, stim_input: np.ndarray, daq_output: np.ndarray, lsb: float | None = None
    ) -> np.ndarray:
        """Calculating the Integral Non-Linearity (INL) of a transfer function from DAC/ADC
        The INL is the deviation of the output from the straight line through the end points of the transfer
        function (so offset and gain error are not part of it), related to the size of one LSB.
        :param stim_input:  Numpy array with stimulus input
        :param daq_output:  Numpy array with DAQ output
        :param lsb:         Size of one LSB in the unit of the output. If None, the mean output step of the
                            transfer function is used (valid, if the stimulus changes by one LSB per step)
        :return:            Numpy array with INL of each point in LSB (size: N), is zero at the end points
        """
        lsb_mean = self.calculate_lsb_mean(stim_input, daq_output)
        ideal = daq_output[0] + lsb_mean * (stim_input - stim_input[0])
        if lsb is None:
            lsb = lsb_mean * (stim_input[-1] - stim_input[0]) / (stim_input.size - 1)
        if lsb == 0.0:
            raise ValueError("LSB is zero, INL is not defined")
        return (daq_output - ideal) / abs(lsb)

    @staticmethod
    def calculate_phase_unwrapped(phase: np.ndarray) -> np.ndarray:
        """Removing the jumps of 360° from the phase of a frequency response
        :param phase:   Numpy array with phase [°], e.g. wrapped to the range of [-180, +180]
        :return:        Numpy array with continuous phase [°]
        """
        return np.rad2deg(np.unwrap(np.deg2rad(phase)))

    @staticmethod
    def _find_corner_frequencies(freq: np.ndarray, gain: np.ndarray, threshold: float) -> list[float]:
        """Frequencies where the gain crosses the threshold, interpolated linearly in dB over log10(f)"""
        diff = gain - threshold
        corners = []
        for idx in np.flatnonzero(np.sign(diff[:-1]) * np.sign(diff[1:]) < 0):
            frac = diff[idx] / (diff[idx] - diff[idx + 1])
            corners.append(
                float(10 ** (np.log10(freq[idx]) + frac * np.log10(freq[idx + 1] / freq[idx])))
            )
        corners.extend(float(freq[idx]) for idx in np.flatnonzero(diff == 0.0))
        return sorted(corners)

    @staticmethod
    def _slope_db_per_decade(freq: np.ndarray, gain: np.ndarray, mask: np.ndarray) -> float | None:
        if np.count_nonzero(mask) < 2 or np.ptp(freq[mask]) == 0:
            return None
        return float(np.polyfit(np.log10(freq[mask]), gain[mask], deg=1)[0])

    def calculate_filter_characteristics(
        self,
        data: FrequencyResponse,
        level_db: float = -3.0,
        max_attenuation: float = 40.0,
        gain_passband: float | None = None,
    ) -> FilterCharacteristics:
        """Extracting the characteristics of a filter from its frequency response
        The passband is the range in which the gain is not more than level_db below the passband gain. Filter type
        and number of corner frequencies follow from this range. Corner frequencies are interpolated between the
        measurement points. The slopes are fitted on the points beyond a factor of 2 from the corner frequency
        and not more than max_attenuation below the passband (to exclude the noise floor).
        The sweep has to reach into the stopband(s) on both sides, else the filter type is not detectable.
        :param data:            Dataclass with frequency (ascending, > 0), gain [dB] and phase [°] of the filter
        :param level_db:        Level relative to the passband, at which the corner frequency is defined (default: -3 dB)
        :param max_attenuation: Maximum attenuation relative to the passband [dB] of points used for the slope fit
        :param gain_passband:   Gain of the passband [dB]; if None, the maximum of the gain is used
        :return:                Dataclass with characteristics of the filter
        """
        freq = np.asarray(data.freq, dtype=float)
        gain = np.asarray(data.gain, dtype=float)
        assert freq.shape == gain.shape and freq.ndim == 1 and freq.size > 2, "Dimension / shape mismatch"
        assert np.all(freq > 0) and np.all(np.diff(freq) > 0), "Frequency must be positive and ascending"
        assert level_db < 0, "level_db must be negative (relative to the passband)"

        ref = float(np.max(gain)) if gain_passband is None else float(gain_passband)
        threshold = ref + level_db
        in_pass = gain >= threshold
        corners = self._find_corner_frequencies(freq, gain, threshold)

        if np.all(in_pass):
            filter_type = "allpass"
        elif in_pass[0] and not in_pass[-1]:
            filter_type = "lowpass"
        elif not in_pass[0] and in_pass[-1]:
            filter_type = "highpass"
        elif in_pass[0] and in_pass[-1]:
            filter_type = "bandstop"
        else:
            filter_type = "bandpass"

        # --- Corner frequencies per type (noise at the threshold can make extra crossings)
        match filter_type:
            case "lowpass":
                corners = corners[:1]
            case "highpass":
                corners = corners[-1:]
            case "bandpass" | "bandstop":
                corners = [corners[0], corners[-1]] if len(corners) >= 2 else []
            case _:
                corners = []
        if filter_type not in ("allpass",) and not corners:
            raise ValueError("No corner frequency found, extend the frequency range of the sweep")

        # --- Bandwidth, center frequency and quality
        bandwidth = center = quality = None
        if filter_type == "lowpass":
            bandwidth = corners[0]
        elif filter_type in ("bandpass", "bandstop"):
            bandwidth = corners[1] - corners[0]
            center = float(np.sqrt(corners[0] * corners[1]))
            quality = center / bandwidth

        # --- Slopes next to the passband
        valid = gain >= ref - max_attenuation
        slope_low = slope_high = None
        if filter_type in ("highpass", "bandpass"):
            slope_low = self._slope_db_per_decade(freq, gain, (freq <= corners[0] / 2) & valid)
        if filter_type in ("lowpass", "bandpass"):
            slope_high = self._slope_db_per_decade(freq, gain, (freq >= corners[-1] * 2) & valid)
        slopes = [abs(val) for val in (slope_low, slope_high) if val is not None]
        order = max(slopes) / 20.0 if slopes else None

        return FilterCharacteristics(
            filter_type=filter_type,
            gain_passband=ref,
            corner_freqs=tuple(corners),
            bandwidth=bandwidth,
            center_freq=center,
            quality=quality,
            slope_low=slope_low,
            slope_high=slope_high,
            order=order,
        )

    @staticmethod
    def calculate_error_mbe(y_pred: float | np.ndarray, y_true: float | np.ndarray) -> float:
        """Calculating the distance-based metric with mean bias error
        :param y_pred:      Numpy array or float value from prediction
        :param y_true:      Numpy array or float value from true label
        :return:            Float value with error
        """
        if isinstance(y_true, np.ndarray):
            assert y_pred.shape == y_true.shape, "Dimension / shape mismatch"
            return float(np.sum(y_pred - y_true) / y_pred.size)
        else:
            return y_pred - y_true

    @staticmethod
    def calculate_error_mae(y_pred: np.ndarray | float, y_true: np.ndarray | float) -> float:
        """Calculating the distance-based metric with mean absolute error
        :param y_pred:      Numpy array or float value from prediction
        :param y_true:      Numpy array or float value from true label
        :return:            Float value with error
        """
        if isinstance(y_true, np.ndarray):
            assert y_pred.shape == y_true.shape, "Dimension / shape mismatch"
            return float(np.sum(np.abs(y_pred - y_true)) / y_pred.size)
        else:
            return float(np.abs(y_pred - y_true))

    @staticmethod
    def calculate_error_mse(y_pred: np.ndarray | float, y_true: np.ndarray | float) -> float:
        """Calculating the distance-based metric with mean squared error
        :param y_pred:      Numpy array or float value from prediction
        :param y_true:      Numpy array or float value from true label
        :return:            Float value with error
        """
        if isinstance(y_true, np.ndarray):
            assert y_pred.shape == y_true.shape, "Dimension / shape mismatch"
            return float(np.sum((y_pred - y_true) ** 2) / y_pred.size)
        else:
            return float(y_pred - y_true) ** 2

    @staticmethod
    def calculate_error_mape(y_pred: np.ndarray | float, y_true: np.ndarray | float) -> float:
        """Calculating the distance-based metric with mean absolute percentage error
        :param y_pred:  Numpy array or float value from prediction
        :param y_true:  Numpy array or float value from true label
        :return:        Float value with error
        """
        if isinstance(y_true, np.ndarray):
            assert y_pred.shape == y_true.shape, "Dimension / shape mismatch"
            return float(np.sum(np.abs(y_true - y_pred) / np.abs(y_true)) / float(y_true.size))
        else:
            return float(abs(y_true - y_pred) / abs(y_true))

    @staticmethod
    def calculate_total_harmonics_distortion_from_spec(
        signal: TransformSpectrum, num_harmonics: int
    ) -> float:
        """Calculating the Total Harmonics Distortion (THD) of spectral input
        :param signal:          Dataclass TransformSpectrum with data
        :param num_harmonics:   Number of used harmonics for calculating THD
        :return:                THD value (in dB)
        """
        # --- Limiting the search space (the DC bin is no fundamental, even if the offset is larger)
        idx_dc = 1 if signal.freq[0] == 0.0 else 0
        fsine = float(signal.freq[idx_dc + np.argmax(signal.spec[idx_dc:])])
        pos_x0 = np.argwhere(signal.freq >= 0.5 * fsine).flatten()[0]
        pos_x1 = np.argwhere(signal.freq >= (num_harmonics + 1.5) * fsine).flatten()[0]
        search_y = signal.spec[pos_x0:pos_x1]

        # --- Getting peaks values
        df = np.mean(np.diff(signal.freq))
        xpos = find_peaks(search_y, distance=max(1, int(0.8 * fsine / df)))
        peaks_y = search_y[xpos]

        return 20 * np.log10(np.sqrt(np.sum(np.power(peaks_y[1:], 2))) / peaks_y[0])

    def calculate_total_harmonics_distortion_from_transient(
        self, signal: np.ndarray, fs: float, num_harmonics: int = 4
    ) -> float:
        """Calculating the Total Harmonics Distortion (THD) from transient input
        :param signal:          Array with frequency values for spectral analysis
        :param fs:              Sampling rate [Hz]
        :param num_harmonics:   Number of used harmonics for calculating THD
        :return:                THD value (in dB)
        """
        # The offset (DC) is no part of the distortion, and its leakage would hide the fundamental
        spectrum: TransformSpectrum = do_fft(y=signal - np.mean(signal), fs=fs)
        return self.calculate_total_harmonics_distortion_from_spec(
            signal=spectrum, num_harmonics=num_harmonics
        )

    @staticmethod
    def calculate_cosine_similarity(y_pred: np.ndarray, y_true: np.ndarray) -> float:
        """Calculating the Cosine Similarity of two different inputs (same size)
        :param y_pred:      Numpy array or float value from prediction
        :param y_true:      Numpy array or float value from true label
        :return:            Float value with error
        """
        assert y_pred.shape == y_true.shape, "Shape of input is not identical"
        return float(np.dot(y_pred, y_true) / (np.linalg.norm(y_pred) * np.linalg.norm(y_true)))
