from copy import deepcopy

import numpy as np
import pytest

from elasticai.fpga_testing.runner.interface_runner_test import DummyRunner

from .echo import DefaultSettingsEcho, EchoCase, SettingsEcho


@pytest.fixture(scope="module", autouse=True)
def path(isolated_project) -> None:
    """Own project folder in temp_test for the settings files"""


def test_settings_waveform() -> None:
    sets: SettingsEcho = deepcopy(DefaultSettingsEcho)
    waveform = sets.get_data_in

    assert waveform.shape == (200,)
    assert waveform.min() == 1640
    assert waveform.max() == 63895


def test_echo_init_uses_header_without_changing_defaults() -> None:
    case = EchoCase(device=DummyRunner(), slot=1)
    assert case.header.bitwidth_output == 8
    assert case.default_settings().bitwidth_data == 8
    assert DefaultSettingsEcho.bitwidth_data == 16


def test_echo_evaluate_skips_the_delay_of_the_dut() -> None:
    case = EchoCase(device=DummyRunner(), slot=1)
    data_in = case.settings.get_data_in
    # Answers of the design: two empty frames, then each value twice (write and trigger)
    answers = [0, 0] + [int(value) * case._scaling for value in data_in for _ in range(2)]

    result = case.evaluate([answers], [1])

    np.testing.assert_array_equal(result["data_out"], data_in)
