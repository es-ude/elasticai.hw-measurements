import unittest
from copy import deepcopy
from unittest.mock import patch

import numpy as np
import pytest

from elasticai.hw_measurements import get_path_to_project

from .device import CharacterizationDevice, SettingsDevice

settings = SettingsDevice(
    system_id="0",
    vss=-5.0,
    vdd=5.0,
    test_rang=[0.0, 5.0],
    daq_ovr=4,
    num_rpt=1,
    delta_steps=0.05,
    sleep_sec=0.1,
)


pytestmark = pytest.mark.slow


class TestDevice(unittest.TestCase):
    def test_settings_date(self):
        date = settings.get_date_string()
        check = len(date.split("-")[0]) == 8 and len(date.split("-")[1]) == 6
        self.assertTrue(check)

    def test_settings_num_steps(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]

        points_result = []
        points_check = [201, 101, 21, 11, 5]
        delta_list = [0.05, 0.1, 0.5, 1, 2.5]
        for step in delta_list:
            set0.delta_steps = step
            points_result.append(set0.get_num_steps())
        np.testing.assert_array_equal(points_result, points_check)

    def test_settings_vcm(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]

        self.assertEqual(set0.get_common_mode_voltage(), 0.0)

    def test_settings_stimuli_sawtooth_one_step(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]
        set0.delta_steps = 1.0

        stimuli = set0.get_cycle_stimuli_input_sawtooth()
        check = np.array([-5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
        np.testing.assert_array_equal(stimuli, check)

    def test_settings_stimuli_sawtooth_half_step(self):
        set0 = deepcopy(settings)
        set0.test_rang = [0.0, 5.0]
        set0.delta_steps = 0.5

        stimuli = set0.get_cycle_stimuli_input_sawtooth()
        check = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0])
        np.testing.assert_array_almost_equal(stimuli, check, decimal=1)

    def test_settings_stimuli_sinusoidal_one_step(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]
        set0.delta_steps = 1.0

        stimuli = set0.get_cycle_stimuli_input_sinusoidal()
        check = np.array(
            [
                0.0,
                2.5,
                4.33012702,
                5.0,
                4.33012702,
                2.5,
                0.0,
                -2.5,
                -4.33012702,
                -5.0,
                -4.33012702,
                -2.5,
                0.0,
            ]
        )
        np.testing.assert_array_almost_equal(stimuli, check, decimal=4)

    def test_settings_stimuli_triangular_one_step(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]
        set0.delta_steps = 1.0

        stimuli = set0.get_cycle_stimuli_input_triangular()
        check = np.array(
            [
                0.0,
                1.66666667,
                3.33333333,
                5.0,
                3.33333333,
                1.66666667,
                0.0,
                -1.66666667,
                -3.33333333,
                -5.0,
                -3.33333333,
                -1.66666667,
                0.0,
            ]
        )
        np.testing.assert_array_almost_equal(stimuli, check, decimal=4)

    def test_settings_result_array(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]
        set0.delta_steps = 0.5
        set0.num_rpt = 10

        result_shape = set0.get_cycle_empty_array().shape
        check_shape = (set0.num_rpt, set0.get_num_steps(), set0.daq_ovr)
        np.testing.assert_equal(result_shape, check_shape)

    def test_run_transfer_wo_ovr(self):
        set0 = deepcopy(settings)
        set0.test_rang = [-5.0, 5.0]
        set0.delta_steps = 0.5
        set0.num_rpt = 2

        path2config = get_path_to_project("temp_test/charac_config") / "dev"
        hndl = CharacterizationDevice(path2config=path2config)
        self.assertTrue(path2config.exists())
        self.assertTrue((path2config / "Config_TestDevice.json").exists())

        hndl.settings = set0
        results = hndl.run_test_transfer(
            func_stim=set0.get_cycle_stimuli_input_sawtooth,
            func_daq=hndl.dummy_set_daq,
            func_sens=hndl.dummy_get_daq,
            func_resp=hndl.dummy_get_daq,
            func_beep=hndl.dummy_beep,
        )
        self.assertTrue(len(results) == 1 + set0.num_rpt)

    def test_settings_num_steps_with_rounding_error(self):
        set0 = deepcopy(settings)
        set0.vss, set0.vdd = -1.0, 5.0
        for rang, step, check in [([0.0, 0.3], 0.1, 4), ([0.0, 3.3], 0.1, 34), ([0.7, 1.4], 0.1, 8)]:
            set0.test_rang = rang
            set0.delta_steps = step
            self.assertEqual(set0.get_num_steps(), check)
            self.assertEqual(set0.get_cycle_stimuli_input_sawtooth().size, check)

    def test_run_transfer_stores_all_points_of_each_stimulus(self):
        # Sinusoidal and triangular stimuli can have more points than get_num_steps (e.g. +2 for the FPGA)
        for num_steps_delta in [1.0, 0.05, 0.3, 0.7]:
            set0 = deepcopy(settings)
            set0.test_rang = [0.0, 5.0]
            set0.delta_steps = num_steps_delta
            set0.daq_ovr = 2
            set0.num_rpt = 2
            set0.sleep_sec = 0.0
            hndl = CharacterizationDevice(
                path2config=get_path_to_project("temp_test/charac_config") / "dev"
            )
            hndl.settings = set0

            for func_stim in [
                set0.get_cycle_stimuli_input_sawtooth,
                set0.get_cycle_stimuli_input_sinusoidal,
                set0.get_cycle_stimuli_input_triangular,
            ]:
                counter = iter(range(1_000_000))
                with patch("elasticai.hw_measurements.charac.device.sleep"):
                    rslt = hndl.run_test_transfer(
                        func_stim=func_stim,
                        func_daq=lambda value: None,
                        func_sens=lambda: 0.0,
                        func_resp=lambda: float(next(counter)),
                        func_beep=lambda: None,
                    )
                size = rslt["stim"].size
                data = [rslt[f"rpt{idx:02d}"] for idx in range(2)]
                for rpt in data:
                    self.assertEqual(rpt.shape, (1, size, 2))
                # every point of every repetition is written exactly once (no zero left, no value twice)
                values = np.sort(np.concatenate([rpt.flatten() for rpt in data]))
                np.testing.assert_array_equal(values, np.arange(2 * size * 2, dtype=float))
                self.assertFalse(np.array_equal(data[0], data[1]))


if __name__ == "__main__":
    unittest.main()
