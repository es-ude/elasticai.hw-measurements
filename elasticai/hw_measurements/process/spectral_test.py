import numpy as np
import pytest

from elasticai.hw_measurements.process.spectral import (
    find_peaks,
    gaussian_window,
    power_spectral_density,
)


@pytest.mark.parametrize("window_size, std", [(32, 5), (33, 5)])
def test_gaussian_window(window_size, std):
    window = gaussian_window(window_size, std)
    pos = np.arange(window_size) - (window_size - 1) / 2
    assert window.size == window_size
    np.testing.assert_allclose(window, np.exp(-0.5 * (pos / std) ** 2))
    np.testing.assert_array_equal(window, window[::-1])


@pytest.mark.parametrize(
    "data, peaks",
    [
        ([], []),
        ([0, 1], []),
        ([1, 1, 1, 1], []),
        ([3, 1, 2], []),
        ([0, 1, 0], [1]),
        ([0, 2, 2, 2, 0], [2]),
        ([0, 2, 2, 0], [1]),
        ([0, 2, 2, 3], []),
    ],
)
def test_find_peaks(data, peaks):
    assert find_peaks(np.array(data)).tolist() == peaks


@pytest.mark.parametrize(
    "distance, peaks",
    [(1, [1, 3, 6, 8, 10]), (2, [1, 3, 6, 8, 10]), (2.5, [3, 8]), (3, [3, 8]), (4, [3, 8]), (20, [8])],
)
def test_find_peaks_with_distance_keeps_the_highest(distance, peaks):
    data = np.array([0, 3, 1, 5, 5, 2, 4, 0, 6, 1, 2, 1])
    assert find_peaks(data, distance).tolist() == peaks


def test_find_peaks_wrong_distance():
    with pytest.raises(ValueError):
        find_peaks(np.array([0, 1, 0]), distance=0)


# Reference values of the method of Welch (Hann window, 50 % overlap, segments without offset)
@pytest.mark.parametrize(
    "num_samples, power_ref",
    [
        (4, [0.06666666666666668, 1.1516666666666666, 0.53]),
        (5, [0.09802545817778159, 0.5458359213500126, 1.896667481263817]),
        (
            20,  # more than the available data
            [
                0.1225213754294078,
                0.46181629467251994,
                0.6736860279185584,
                0.9623220427624712,
                3.273151642183368,
                2.167528329231674,
                0.5223076211353314,
            ],
        ),
    ],
)
def test_power_spectral_density_reference_values(num_samples, power_ref):
    data = np.array([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8], dtype=float)
    freq, power = power_spectral_density(data, fs=10.0, num_samples=num_samples)
    np.testing.assert_allclose(freq, np.arange(len(power_ref)) * 10.0 / min(num_samples, data.size))
    np.testing.assert_allclose(power, power_ref)


@pytest.mark.parametrize("num_samples", [200, 201])
def test_power_spectral_density_of_white_noise(num_samples):
    data = 3.0 + np.random.default_rng(0).normal(scale=0.5, size=200_000)
    freq, power = power_spectral_density(data, fs=2e3, num_samples=num_samples)
    # The power of the noise is equally distributed from 0 to fs/2, the offset is removed
    assert np.mean(power[2:-2]) == pytest.approx(0.5**2 / 1e3, rel=0.02)


def test_power_spectral_density_of_sine():
    fs, num_samples = 1e3, 500
    data = 2.0 * np.sin(2 * np.pi * 100.0 * np.arange(5000) / fs)
    freq, power = power_spectral_density(data, fs=fs, num_samples=num_samples)
    assert freq[np.argmax(power)] == 100.0
    assert np.sum(power) * freq[1] == pytest.approx(2.0**2 / 2)
