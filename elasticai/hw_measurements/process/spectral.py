import numpy as np


def gaussian_window(window_size: int, std: float) -> np.ndarray:
    """Generating a symmetric gaussian window with a maximum of 1
    :param window_size:     Integer number with size of the window
    :param std:             Standard deviation of the window in samples
    :return:                Numpy array with window
    """
    pos = np.arange(window_size) - (window_size - 1) / 2
    return np.exp(-(pos**2) / (2 * std**2))


def find_peaks(data: np.ndarray, distance: float = 1) -> np.ndarray:
    """Finding all local maxima in the data. The first and last value are no peaks, a flat peak returns its middle
    :param data:        Numpy array with data (one-dimensional)
    :param distance:    Minimum number of samples between two peaks (smaller peaks are removed first)
    :return:            Numpy array with the positions of the peaks (sorted)
    """
    if distance < 1:
        raise ValueError("Distance between two peaks must be greater or equal to 1")
    if data.size < 3:
        return np.array([], dtype=int)

    # --- Merging equal neighbours to one value, so a flat peak is also larger than both neighbours
    start = np.flatnonzero(np.concatenate(([True], data[1:] != data[:-1])))
    stop = np.append(start[1:], data.size) - 1
    values = data[start]
    is_peak = (values[1:-1] > values[:-2]) & (values[1:-1] > values[2:])
    peaks = (start[1:-1][is_peak] + stop[1:-1][is_peak]) // 2

    # --- Removing the smaller peaks around each peak, starting with the highest one
    keep = np.ones(peaks.size, dtype=bool)
    for idx in np.argsort(data[peaks])[::-1]:
        if keep[idx]:
            first = np.searchsorted(peaks, peaks[idx] - distance, side="right")
            last = np.searchsorted(peaks, peaks[idx] + distance, side="left")
            keep[first:last] = False
            keep[idx] = True
    return peaks[keep]


def power_spectral_density(
    data: np.ndarray, fs: float, num_samples: int
) -> tuple[np.ndarray, np.ndarray]:
    """Calculating the single-sided power spectral density with the method of Welch (mean of segments with
    Hann window, 50 % overlap and without offset)
    :param data:            Numpy array with transient signal (one-dimensional)
    :param fs:              Sampling rate [Hz]
    :param num_samples:     Number of samples in each segment (limited to the size of data)
    :return:                Two numpy arrays with frequency [Hz] and power spectral density [unit of data^2 / Hz]
    """
    num_samples = min(num_samples, data.size)
    window = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(num_samples) / num_samples)
    step = num_samples - num_samples // 2

    starts = range(0, data.size - num_samples + 1, step)
    power = np.zeros(num_samples // 2 + 1)
    for start in starts:
        segment = data[start : start + num_samples]
        power += np.abs(np.fft.rfft(window * (segment - np.mean(segment)))) ** 2
    power /= len(starts) * fs * np.sum(window**2)

    # --- Adding the power of the negative frequencies (DC and fs/2 exist only once)
    power[1 : (num_samples + 1) // 2] *= 2
    return np.fft.rfftfreq(num_samples, d=1 / fs), power
