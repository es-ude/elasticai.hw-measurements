from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class TransientData:
    rawdata: np.ndarray
    timestamps: np.ndarray
    channels: list
    sampling_rate: float

    @property
    def size(self) -> int:
        return self.rawdata.shape[-1]

    @property
    def num_channels(self) -> int:
        return self.rawdata.shape[0]


@dataclass(frozen=True)
class TransformSpectrum:
    freq: np.ndarray
    spec: np.ndarray
    sampling_rate: float


@dataclass(frozen=True)
class FrequencyResponse:
    freq: np.ndarray
    gain: np.ndarray
    phase: np.ndarray


@dataclass(frozen=True)
class FilterCharacteristics:
    """Characteristics of a filter, extracted from its frequency response
    Attributes:
        filter_type:        One of 'lowpass', 'highpass', 'bandpass', 'bandstop', 'allpass'
        gain_passband:      Reference gain of the passband [dB]
        corner_freqs:       Corner frequencies [Hz] (gain is level_db below the passband), ascending
        bandwidth:          Bandwidth [Hz]: corner frequency (lowpass), distance of the two corners (bandpass, bandstop); None else
        center_freq:        Geometric mean of the two corners [Hz] (bandpass, bandstop), None else
        quality:            Quality factor (center frequency / bandwidth) (bandpass, bandstop), None else
        slope_low:          Slope below the lowest corner [dB/decade] (highpass, bandpass), None if not available
        slope_high:         Slope above the highest corner [dB/decade] (lowpass, bandpass), None if not available
        order:              Estimated filter order from the steepest slope (20 dB/decade per order), None if not available
    """

    filter_type: str
    gain_passband: float
    corner_freqs: tuple[float, ...]
    bandwidth: float | None
    center_freq: float | None
    quality: float | None
    slope_low: float | None
    slope_high: float | None
    order: float | None


@dataclass(frozen=True)
class TransientNoiseSpectrum:
    freq: np.ndarray
    spec: np.ndarray
    chan: list


@dataclass(frozen=True)
class MetricNoise:
    offset_mean: np.ndarray
    offset_mead: np.ndarray
    peak_peak: np.ndarray
    sampling_rate: float


@dataclass(frozen=True)
class LoadedData:
    data: dict
    settings: dict
