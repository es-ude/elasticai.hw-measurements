import numpy as np
import pytest

from elasticai.fpga_testing.definitions import ConfigurationDUT, ConfigurationID

from .math import (
    DefaultSettingsMac,
    DefaultSettingsMult,
    MacCase,
    MultCase,
    SettingsMac,
)


@pytest.mark.parametrize("bits_in, bits_out, shift", [(8, 16, 0), (16, 16, 16), (8, 8, 8)])
def test_reference_uses_transmitted_bits(bits_in: int, bits_out: int, shift: int) -> None:
    case = object.__new__(MultCase)
    case.header = ConfigurationDUT(
        bitwidth_input=bits_in,
        bitwidth_output=bits_out,
        dut_type=ConfigurationID.MULT,
        num_duts=1,
        num_outputs=1,
        num_inputs=2,
    )
    data = np.array([-(2 ** (bits_in - 1)), -3, 2 ** (bits_in - 1) - 1])

    rslt = case.get_data_output_reference(data)

    assert rslt.tolist() == [(int(x) * int(y)) >> shift for x in data for y in data]


def test_values_cover_the_range_of_the_bitwidth() -> None:
    assert DefaultSettingsMult.get_data(8).tolist()[::31] == [-128, 127]
    assert DefaultSettingsMult.get_data(16).tolist()[::31] == [-(2**15), 2**15 - 1]
    assert len(DefaultSettingsMult.get_data(4)) == 16


def make_mac(settings: SettingsMac) -> MacCase:
    case = object.__new__(MacCase)
    case.settings = settings
    case.header = ConfigurationDUT(8, 8, ConfigurationID.MAC, 1, 1, 5)
    return case


def test_mac_reference() -> None:
    inputs = np.array([[1, 2, -3, 4, 5], [0, 127, 127, 127, 127], [0, -128, 0, 127, 0]])
    assert make_mac(DefaultSettingsMac).get_data_output_reference(inputs).tolist() == [-6, 127, -128]
    # Bias 1.0 + (2 * 4 - 3 * 5) / 16 = 0.5625 -> 9 / 16, rounded half up
    inputs = np.array([[1, 2, -3, 4, 5], [0, 1, 0, 8, 0], [0, 1, 0, -8, 0]])
    assert make_mac(SettingsMac(1, 4, 4)).get_data_output_reference(inputs).tolist() == [1, 1, 0]


def test_mac_input_has_results_which_are_not_clamped() -> None:
    case = make_mac(SettingsMac(num_runs=50, bits_scale_bias=0, bits_scale_dout=0))
    inputs = case.get_data_input()
    assert inputs.shape == (50, 5)
    assert inputs.min() >= -128 and inputs.max() <= 127
    reference = case.get_data_output_reference(inputs)
    assert np.sum((reference > -128) & (reference < 127)) > 10
