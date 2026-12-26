import unittest

import numpy as np
import pytest

from elasticai.hw_measurements import FrequencyResponse, get_path_to_project
from elasticai.hw_measurements.process.data import (
    MetricCalculator,
    do_fft,
    window_method,
)


def butterworth_response(
    freq: np.ndarray, btype: str, corner: tuple[float, ...], order: int
) -> np.ndarray:
    """Complex frequency response of an ideal Butterworth filter with the corner frequencies [Hz]"""
    if btype in ("low", "high"):
        s_low = 1j * freq / corner[0]
    else:
        s_low = 1j * (freq**2 - corner[0] * corner[1]) / (freq * (corner[1] - corner[0]))
    if btype in ("high", "bandstop"):
        with np.errstate(divide="ignore", invalid="ignore"):
            s_low = 1 / s_low
    poles = np.exp(1j * np.pi * (2 * np.arange(1, order + 1) + order - 1) / (2 * order))
    return 1 / np.prod(s_low[:, np.newaxis] - poles, axis=1)


@pytest.mark.parametrize(
    "method",
    ["hamming", "hanning", "bartlett", "blackman", "gaussian"],
)
def test_output_length_matches_window_size(method):
    window = window_method(64, method)
    assert isinstance(window, np.ndarray)
    assert len(window) == 64


def test_default_method_is_hamming():
    np.testing.assert_array_equal(window_method(50), np.hamming(50))


def test_hamming_matches_numpy_reference():
    np.testing.assert_array_equal(window_method(32, "hamming"), np.hamming(32))


def test_gaussian_is_symmetric_with_maximum_in_the_middle():
    window = window_method(33, "gaussian")
    assert window[16] == 1.0
    assert window[16 + 5] == pytest.approx(np.exp(-0.5))  # Standard deviation: int(0.16 * 33) = 5
    np.testing.assert_array_equal(window, window[::-1])


def test_invalid_method_raises_value_error():
    with pytest.raises(ValueError, match="not available"):
        window_method(10, "not_a_real_method")


class TestDataAnalysis(unittest.TestCase):
    path2data = get_path_to_project(new_folder="test_data")
    hndl = MetricCalculator()
    ovr = hndl.get_data_overview(path=path2data, acronym="dac")
    trns = hndl.process_data_from_file(path=path2data.as_posix(), file_name=ovr[0])

    def test_get_data_overview(self):
        self.assertTrue(len(self.ovr) > 0)

    def test_get_data_length(self):
        self.assertTrue(
            self.trns["stim"].size == self.trns["ch00"]["mean"].size == self.trns["ch00"]["std"].size
        )

    def test_get_data_mean_value(self):
        np.testing.assert_array_equal(self.trns["stim"], self.trns["ch00"]["mean"])

    def test_get_data_std_value(self):
        np.testing.assert_array_equal(self.trns["ch00"]["std"], np.zeros_like(self.trns["ch00"]["mean"]))

    def test_lsb_constructor_size(self):
        rslt = self.hndl.calculate_lsb(stim_input=self.trns["stim"], daq_output=self.trns["ch00"]["mean"])
        self.assertTrue(rslt.size == self.trns["stim"].size - 1)

    def test_lsb_constructor_value(self):
        rslt = self.hndl.calculate_lsb(stim_input=self.trns["stim"], daq_output=self.trns["ch00"]["mean"])
        np.testing.assert_array_equal(rslt, np.ones_like(rslt))

    def test_lsb_constructor_float(self):
        rslt = self.hndl.calculate_lsb_mean(
            stim_input=self.trns["stim"], daq_output=self.trns["ch00"]["mean"]
        )
        self.assertEqual(rslt, 1.0)

    def test_dnl_constructor_size(self):
        rslt = self.hndl.calculate_dnl(stim_input=self.trns["stim"], daq_output=self.trns["ch00"]["mean"])
        self.assertTrue(rslt.size == self.trns["stim"].size - 1)

    def test_dnl_constructor_value(self):
        rslt = self.hndl.calculate_dnl(stim_input=self.trns["stim"], daq_output=self.trns["ch00"]["mean"])
        np.testing.assert_array_equal(rslt, np.zeros_like(rslt))

    def test_lsb_mean_is_slope_of_end_points_also_for_not_equidistant_stimulus(self):
        stim_input = np.array([0.0, 1.0, 4.0, 5.0])
        daq_output = np.array([1.0, 3.0, 9.0, 11.0])
        assert self.hndl.calculate_lsb_mean(stim_input, daq_output) == 2.0

    def test_lsb_mean_of_equal_stimulus_raises(self):
        with pytest.raises(ValueError):
            self.hndl.calculate_lsb_mean(np.array([1.0, 1.0, 2.0]), np.array([0.0, 1.0, 2.0]))

    def test_dnl_of_known_transfer_function(self):
        stim_input = np.arange(5, dtype=float)
        daq_output = 1e-3 * np.array([0.0, 1.0, 2.5, 3.0, 4.0])
        dnl = self.hndl.calculate_dnl(stim_input, daq_output)
        np.testing.assert_allclose(dnl, [0.0, 0.5, -0.5, 0.0], atol=1e-12)

    def test_dnl_sum_is_zero(self):
        stim_input = np.arange(8, dtype=float)
        daq_output = np.cumsum(np.array([0.0, 1.0, 1.2, 0.7, 1.1, 0.9, 1.3, 0.8]))
        assert abs(np.sum(self.hndl.calculate_dnl(stim_input, daq_output))) < 1e-12

    def test_inl_is_zero_for_perfectly_linear_data_through_origin(self):
        stim_input = np.arange(0, 10, dtype=float)
        daq_output = 2.0 * stim_input
        inl = self.hndl.calculate_inl(stim_input, daq_output)
        np.testing.assert_allclose(inl, np.zeros_like(stim_input), atol=1e-9)

    def test_inl_is_zero_for_linear_data_with_offset(self):
        stim_input = np.arange(1, 10, dtype=float)
        daq_output = 2.0 * stim_input + 5.0
        inl = self.hndl.calculate_inl(stim_input, daq_output)
        np.testing.assert_allclose(inl, np.zeros_like(stim_input), atol=1e-9)

    def test_inl_of_known_transfer_function_in_lsb(self):
        stim_input = np.arange(5, dtype=float)
        daq_output = 1e-3 * np.array([0.0, 1.0, 2.5, 3.0, 4.0])
        inl = self.hndl.calculate_inl(stim_input, daq_output)
        np.testing.assert_allclose(inl, [0.0, 0.0, 0.5, 0.0, 0.0], atol=1e-12)

    def test_inl_with_given_lsb(self):
        stim_input = np.arange(5, dtype=float)
        daq_output = 1e-3 * np.array([0.0, 1.0, 2.5, 3.0, 4.0])
        inl = self.hndl.calculate_inl(stim_input, daq_output, lsb=0.5e-3)
        np.testing.assert_allclose(inl, [0.0, 0.0, 1.0, 0.0, 0.0], atol=1e-12)

    def test_inl_is_zero_at_end_points_and_independent_of_offset_and_gain(self):
        stim_input = np.arange(6, dtype=float)
        base = np.array([0.0, 1.0, 2.4, 2.9, 4.2, 5.0])
        inl_base = self.hndl.calculate_inl(stim_input, base)
        inl_other = self.hndl.calculate_inl(stim_input, 3.0 * base + 7.0)
        assert inl_base[0] == 0.0 and abs(inl_base[-1]) < 1e-12
        np.testing.assert_allclose(inl_base, inl_other, atol=1e-12)

    @staticmethod
    def _filter_response(
        btype: str, corner: tuple[float, ...], order: int = 2, noise_db: float = 0.0
    ) -> FrequencyResponse:
        freq = np.logspace(0, 5, 501)
        h = butterworth_response(freq, btype, corner, order)
        gain = 20 * np.log10(np.abs(h))
        if noise_db:
            gain = gain + np.random.default_rng(1).normal(0.0, noise_db, gain.size)
        return FrequencyResponse(freq=freq, gain=gain, phase=np.rad2deg(np.angle(h)))

    def test_filter_lowpass(self):
        feat = self.hndl.calculate_filter_characteristics(self._filter_response("low", (1e3,), order=2))
        assert feat.filter_type == "lowpass"
        assert feat.gain_passband == pytest.approx(0.0, abs=0.01)
        assert feat.corner_freqs == pytest.approx((1e3,), rel=0.01)
        assert feat.bandwidth == pytest.approx(1e3, rel=0.01)
        assert feat.slope_low is None
        assert feat.slope_high == pytest.approx(-40.0, abs=1.0)
        assert feat.order == pytest.approx(2.0, abs=0.1)

    def test_filter_highpass(self):
        feat = self.hndl.calculate_filter_characteristics(self._filter_response("high", (1e3,), order=3))
        assert feat.filter_type == "highpass"
        assert feat.corner_freqs == pytest.approx((1e3,), rel=0.01)
        assert feat.bandwidth is None
        assert feat.slope_high is None
        assert feat.slope_low == pytest.approx(60.0, abs=1.5)
        assert feat.order == pytest.approx(3.0, abs=0.1)

    def test_filter_bandpass(self):
        feat = self.hndl.calculate_filter_characteristics(
            self._filter_response("band", (1e3, 4e3), order=2)
        )
        assert feat.filter_type == "bandpass"
        assert feat.corner_freqs == pytest.approx((1e3, 4e3), rel=0.02)
        assert feat.bandwidth == pytest.approx(3e3, rel=0.02)
        assert feat.center_freq == pytest.approx(2e3, rel=0.02)
        assert feat.quality == pytest.approx(2e3 / 3e3, rel=0.03)
        assert feat.slope_low > 0.0 > feat.slope_high

    def test_filter_bandstop(self):
        feat = self.hndl.calculate_filter_characteristics(
            self._filter_response("bandstop", (1e3, 4e3), order=2)
        )
        assert feat.filter_type == "bandstop"
        assert feat.corner_freqs == pytest.approx((1e3, 4e3), rel=0.02)
        assert feat.slope_low is None and feat.slope_high is None

    def test_filter_allpass_has_no_corner(self):
        freq = np.logspace(0, 3, 50)
        feat = self.hndl.calculate_filter_characteristics(
            FrequencyResponse(freq=freq, gain=np.zeros_like(freq), phase=np.zeros_like(freq))
        )
        assert feat.filter_type == "allpass"
        assert feat.corner_freqs == ()

    def test_filter_lowpass_with_noise_and_reference_gain(self):
        data = self._filter_response("low", (1e3,), order=2, noise_db=0.1)
        feat = self.hndl.calculate_filter_characteristics(data, gain_passband=0.0)
        assert feat.corner_freqs == pytest.approx((1e3,), rel=0.03)
        assert feat.order == pytest.approx(2.0, abs=0.2)

    def test_filter_gain_passband_of_amplifying_filter(self):
        data = self._filter_response("low", (1e3,), order=2)
        data = FrequencyResponse(freq=data.freq, gain=data.gain + 20.0, phase=data.phase)
        feat = self.hndl.calculate_filter_characteristics(data)
        assert feat.gain_passband == pytest.approx(20.0, abs=0.01)
        assert feat.corner_freqs == pytest.approx((1e3,), rel=0.01)

    def test_filter_sweep_without_stopband_is_allpass(self):
        freq = np.logspace(0, 2, 50)
        h = butterworth_response(freq, "low", (1e3,), order=2)
        data = FrequencyResponse(freq=freq, gain=20 * np.log10(np.abs(h)), phase=np.angle(h, deg=True))
        assert self.hndl.calculate_filter_characteristics(data).filter_type == "allpass"

    def test_phase_unwrapped(self):
        phase = np.array([-170.0, -175.0, 180.0, 175.0, 170.0])
        np.testing.assert_allclose(
            self.hndl.calculate_phase_unwrapped(phase),
            [-170.0, -175.0, -180.0, -185.0, -190.0],
            atol=1e-9,
        )

    def test_metric_mbe_float(self):
        rslt = self.hndl.calculate_error_mbe(
            y_pred=2.0,
            y_true=-2.0,
        )
        chck = type(rslt) == float and rslt == 4.0
        self.assertTrue(chck)

    def test_metric_mbe_numpy(self):
        rslt = self.hndl.calculate_error_mbe(
            y_pred=np.linspace(1.0, 5.0, endpoint=True, num=10),
            y_true=np.linspace(2.0, 6.0, endpoint=True, num=10),
        )
        chck = type(rslt) == float and rslt == -1.0
        self.assertTrue(chck)

    def test_metric_mae_float(self):
        rslt = self.hndl.calculate_error_mae(
            y_pred=2.0,
            y_true=-2.0,
        )
        chck = type(rslt) == float and rslt == 4.0
        self.assertTrue(chck)

    def test_metric_mae_numpy(self):
        rslt = self.hndl.calculate_error_mae(
            y_pred=np.linspace(1.0, 5.0, endpoint=True, num=10),
            y_true=np.linspace(2.0, 6.0, endpoint=True, num=10),
        )
        chck = type(rslt) == float and rslt == 1.0
        self.assertTrue(chck)

    def test_metric_mse_float(self):
        rslt = self.hndl.calculate_error_mse(
            y_pred=2.0,
            y_true=-2.0,
        )
        chck = type(rslt) == float and rslt == 16.0
        self.assertTrue(chck)

    def test_metric_mse_numpy(self):
        rslt = self.hndl.calculate_error_mse(
            y_pred=np.linspace(1.0, 5.0, endpoint=True, num=10),
            y_true=np.linspace(2.0, 6.0, endpoint=True, num=10),
        )
        chck = type(rslt) == float and rslt == 1.0
        self.assertTrue(chck)

    def test_metric_mape_float(self):
        rslt = self.hndl.calculate_error_mape(
            y_pred=2.0,
            y_true=-2.0,
        )
        chck = type(rslt) == float and rslt == 2.0
        self.assertTrue(chck)

    def test_metric_mape_numpy(self):
        rslt = self.hndl.calculate_error_mape(
            y_pred=np.linspace(1.0, 5.0, endpoint=True, num=10),
            y_true=np.linspace(2.0, 6.0, endpoint=True, num=10),
        )
        chck = type(rslt) == float and rslt == 0.28133972977262783
        self.assertTrue(chck)

    def test_metric_thd_one_harmonic(self):
        sampling_rate = 1000
        t = np.linspace(start=0, stop=1, num=int(sampling_rate), endpoint=True)
        signal = (
            np.sin(2 * np.pi * 50 * t)
            + 0.1 * np.sin(2 * np.pi * 100 * t)
            + 0.05 * np.sin(2 * np.pi * 150 * t)
        )

        rslt = self.hndl.calculate_total_harmonics_distortion_from_transient(
            signal=signal, fs=sampling_rate, num_harmonics=1
        )
        self.assertAlmostEqual(rslt, -20.21920586821124, places=9)

    def test_metric_thd_two_harmonic(self):
        sampling_rate = 1000.0
        t = np.linspace(start=0, stop=1.0, num=int(sampling_rate), endpoint=True)
        signal = (
            np.sin(2 * np.pi * 50 * t)
            + 0.1 * np.sin(2 * np.pi * 100 * t)
            + 0.05 * np.sin(2 * np.pi * 150 * t)
        )

        rslt = self.hndl.calculate_total_harmonics_distortion_from_transient(
            signal=signal, fs=sampling_rate, num_harmonics=2
        )
        self.assertAlmostEqual(rslt, -19.300251257175265, delta=1e-6)

    def test_calculate_cosine_match(self):
        t = np.linspace(0, 1, 1000, endpoint=True)
        rslt = self.hndl.calculate_cosine_similarity(
            y_pred=np.sin(2 * np.pi * 50 * t),
            y_true=np.sin(2 * np.pi * 50 * t),
        )
        self.assertAlmostEqual(rslt, 1.0, places=9)

    def test_calculate_cosine_half(self):
        t = np.linspace(0, 1, 1000, endpoint=True)
        rslt = self.hndl.calculate_cosine_similarity(
            y_pred=np.sin(2 * np.pi * 50 * t),
            y_true=np.sin(2 * np.pi * 100 * t),
        )
        self.assertAlmostEqual(rslt, -4.439780764141639e-17, delta=1e-18)

    def test_metric_thd_one_harmonic_spec(self):
        sampling_rate = 1000.0
        t = np.linspace(start=0.0, stop=1.0, num=int(sampling_rate), endpoint=True)
        signal = (
            np.sin(2 * np.pi * 50 * t)
            + 0.1 * np.sin(2 * np.pi * 100 * t)
            + 0.05 * np.sin(2 * np.pi * 150 * t)
        )

        spectrum = do_fft(
            y=signal,
            fs=sampling_rate,
        )
        rslt = self.hndl.calculate_total_harmonics_distortion_from_spec(signal=spectrum, num_harmonics=2)
        self.assertAlmostEqual(rslt, -19.300251257175265, places=9)

    def test_metric_thd_one_harmonic_spec_with_window(self):
        sampling_rate = 1000.0
        t = np.linspace(start=0.0, stop=1.0, num=int(sampling_rate), endpoint=True)
        signal = (
            np.sin(2 * np.pi * 50 * t)
            + 0.1 * np.sin(2 * np.pi * 100 * t)
            + 0.05 * np.sin(2 * np.pi * 150 * t)
        )

        spectrum = do_fft(
            y=signal,
            fs=sampling_rate,
            method_window="hamming",
        )
        rslt = self.hndl.calculate_total_harmonics_distortion_from_spec(signal=spectrum, num_harmonics=2)
        self.assertAlmostEqual(rslt, -19.11810872201894, places=9)

    def test_fft_amplitude_of_sine_and_offset(self):
        fs = 1000.0
        t = np.arange(1000) / fs
        signal = 2.0 * np.sin(2 * np.pi * 50 * t) + 0.5

        spectrum = do_fft(y=signal, fs=fs)
        self.assertAlmostEqual(spectrum.spec[np.argmin(np.abs(spectrum.freq - 50))], 2.0, places=9)
        self.assertAlmostEqual(spectrum.spec[0], 0.5, places=9)
        self.assertAlmostEqual(spectrum.spec[np.argmin(np.abs(spectrum.freq - 120))], 0.0, places=9)

    def test_fft_amplitude_with_window(self):
        fs = 1000.0
        t = np.arange(1000) / fs
        signal = 2.0 * np.sin(2 * np.pi * 50 * t)

        for method in ["hamming", "hanning", "blackman", "bartlett"]:
            spectrum = do_fft(y=signal, fs=fs, method_window=method)
            self.assertAlmostEqual(spectrum.spec.max(), 2.0, delta=0.03, msg=method)

    def test_fft_amplitude_odd_number_of_samples(self):
        fs = 999.0
        t = np.arange(999) / fs
        spectrum = do_fft(y=1.5 * np.sin(2 * np.pi * 100 * t), fs=fs)
        self.assertAlmostEqual(spectrum.spec[np.argmin(np.abs(spectrum.freq - 100))], 1.5, places=9)

    def test_metric_thd_with_large_offset(self):
        fs = 10000.0
        t = np.arange(10000) / fs
        for offset in [0.0, 0.3, 2.0, 50.0]:
            signal = 0.5 * np.sin(2 * np.pi * 100 * t) + 0.005 * np.sin(2 * np.pi * 200 * t) + offset
            rslt = self.hndl.calculate_total_harmonics_distortion_from_transient(
                signal=signal, fs=fs, num_harmonics=2
            )
            self.assertAlmostEqual(rslt, -40.0, places=6, msg=f"offset {offset}")

    def test_metric_thd_from_spec_with_large_offset(self):
        fs = 10000.0
        t = np.arange(10000) / fs
        signal = 0.5 * np.sin(2 * np.pi * 100 * t) + 0.005 * np.sin(2 * np.pi * 200 * t) + 3.0
        spectrum = do_fft(y=signal, fs=fs)
        rslt = self.hndl.calculate_total_harmonics_distortion_from_spec(signal=spectrum, num_harmonics=2)
        self.assertAlmostEqual(rslt, -40.0, places=6)

    def test_gain_transfer_one(self):
        amp_input = np.linspace(start=-1.0, stop=1.0, num=101, endpoint=True)
        amp_output = np.linspace(start=-2.0, stop=2.0, num=101, endpoint=True)

        rslt = self.hndl.calculate_gain_from_transfer(
            stim_input=amp_input,
            src_output=amp_output,
        )
        self.assertTrue(rslt.shape == (100,))
        self.assertEqual(rslt.mean(), 2.0)
