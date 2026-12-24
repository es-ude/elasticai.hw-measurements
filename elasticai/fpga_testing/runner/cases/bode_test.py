from dataclasses import replace

import numpy as np
import pytest

from elasticai.fpga_testing.definitions import ConfigurationDUT, ConfigurationID
from elasticai.fpga_testing.runner.cases.bode import DefaultSettingsBode, FilterCase, filter_response
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol


def test_ideal_filter_has_no_gain_and_no_phase() -> None:
    case = FilterCase.__new__(FilterCase)
    case.settings = DefaultSettingsBode
    case.frames = VerilogProtocol(bitwidth_data=16)
    case.header = ConfigurationDUT(16, 16, ConfigurationID.Filters, 1, 1, 1)
    num_frames = [len(stream) // case.frames.num_bytes for stream in case.stimuli()]
    # The output is the input, each value is the answer to two frames and is delayed by two frames
    answers = [
        [0, 0] + [int(value) for value in waveform for _ in range(2)] for waveform in case._waveforms
    ]
    assert [len(answer) for answer in answers] == num_frames
    result = case.evaluate(answers, [0] * len(answers))
    # Without the last one: a sine at half of the sampling rate has only zeros
    for xin, xout in zip(result["data_in"], result["data_out"], strict=True):
        np.testing.assert_array_equal(xout, xin)
    assert result["gain_dut"][:-1] == pytest.approx([0.0] * (len(answers) - 1))
    assert result["phase_dut"][:-1] == pytest.approx([0.0] * (len(answers) - 1))


@pytest.mark.parametrize("iir, order", [(True, 2), (False, 31)])
@pytest.mark.parametrize(
    "btype, corner", [("low", [100.0]), ("high", [100.0]), ("bandpass", [50.0, 200.0])]
)
def test_filter_response(iir: bool, order: int, btype: str, corner: list[float]) -> None:
    settings = replace(
        DefaultSettingsBode,
        ref_filter_iir=iir,
        ref_filter_order=order,
        ref_filter_btype=btype,
        ref_filter_corner=corner,
    )
    gain = filter_response(np.array([1.0, 100.0, 990.0]), settings)["gain"]
    passed = {"low": 0, "high": 2, "bandpass": 1}[btype]
    assert np.argmax(gain) == passed
    assert gain[passed] == pytest.approx(1.0, abs=0.1)


def test_filter_response_at_the_corner_of_a_butterworth_filter() -> None:
    result = filter_response(np.array([100.0]), DefaultSettingsBode)
    assert result["gain"] == pytest.approx([2**-0.5])
    assert result["phase"] == pytest.approx([-90.0])


def test_filter_response_of_a_delay() -> None:
    settings = replace(DefaultSettingsBode, ref_filter_iir=False, ref_filter_btype="all")
    result = filter_response(np.array([100.0]), settings)
    assert result["gain"] == pytest.approx([1.0])
    assert result["phase"] == pytest.approx([-2 * 360 * 100 / 2000])
