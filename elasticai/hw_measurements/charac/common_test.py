import shutil

import numpy as np
import pytest

from elasticai.hw_measurements import get_path_to_project
from elasticai.hw_measurements._helper.h5 import read_measurement
from elasticai.hw_measurements.charac.common import CharacterizationCommon, get_num_steps_in_range

pytestmark = pytest.mark.slow


class Settings:
    lr = 0.01
    batch_size = 32


class TestCommon:
    @pytest.fixture(autouse=True)
    def tmp_path(self):
        tmp_path = get_path_to_project("temp_test/files")
        if tmp_path.exists():
            shutil.rmtree(tmp_path)
        tmp_path.mkdir(parents=True, exist_ok=True)
        yield tmp_path

    def test_common_charac_func_random_voltage_float(self):
        hndl = CharacterizationCommon()
        result = hndl.dummy_get_daq()
        assert type(result) == float

    def test_common_beep(self):
        CharacterizationCommon().dummy_beep()

    def test_common_reset(self):
        CharacterizationCommon().dummy_reset()

    def test_get_val(self):
        hndl = CharacterizationCommon()
        hndl._input_val = 4.0
        assert hndl.dummy_get_stim_value() == 4.0

    def test_common_charac_func_random_voltage_array(self):
        hndl = CharacterizationCommon()
        result = np.array([hndl.dummy_get_daq() for _ in range(100)])
        assert result.shape == (100,)
        assert result.min() >= -1.0
        assert result.max() <= 1.0

    def test_common_charac_func_dut_adc(self):
        hndl = CharacterizationCommon()
        result = np.array([hndl.dummy_get_dut_adc(0) for _ in range(100)])
        assert result.shape == (100,)
        assert result.min() >= 0.0
        assert result.max() <= 2**16 - 1

    def test_save_results_creates_h5_file(self, tmp_path):
        saver = CharacterizationCommon()
        data = {"a": np.array([1, 2, 3])}
        saver.save_results(file_name="result", settings=Settings(), data=data, folder_name=tmp_path)
        assert (tmp_path / "result.h5").exists()

    def test_save_results_can_be_loaded_with_correct_settings(self, tmp_path):
        saver = CharacterizationCommon()
        data = {"a": np.array([1, 2, 3]), "b": 5}
        saver.save_results(file_name="result", settings=Settings(), data=data, folder_name=tmp_path)

        loaded_data, loaded_settings = read_measurement(tmp_path / "result.h5", load_settings=True)

        assert loaded_data["b"] == 5
        np.testing.assert_array_equal(loaded_data["a"], data["a"])
        assert loaded_settings["lr"] == 0.01
        assert loaded_settings["batch_size"] == 32

    def test_open_results_writes_into_h5_file(self, tmp_path):
        hndl = CharacterizationCommon()
        with hndl.open_results(file_name="result", settings=Settings(), folder_name=tmp_path) as writer:
            writer.write_array("stim", np.arange(4.0))
        loaded_data, loaded_settings = read_measurement(tmp_path / "result.h5", load_settings=True)
        np.testing.assert_array_equal(loaded_data["stim"], np.arange(4.0))
        assert loaded_settings["lr"] == 0.01


@pytest.mark.parametrize(
    "start, stop, step, check",
    [
        (0.0, 5.0, 0.05, 101),
        (0.0, 0.3, 0.1, 4),  # 0.3 / 0.1 = 2.9999999999999996
        (0.0, 3.3, 0.1, 34),
        (0.7, 1.4, 0.1, 8),
        (-5.0, 5.0, 2.5, 5),
        (0.0, 65535, 1, 65536),
        (0.0, 1.0, 0.3, 4),  # range is no multiple of the step: last incomplete step is cut off
    ],
)
def test_get_num_steps_in_range(start, stop, step, check):
    assert get_num_steps_in_range(start, stop, step) == check
