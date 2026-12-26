import unittest
from copy import deepcopy

import numpy as np
import pytest

from elasticai.hw_measurements import get_path_to_project
from elasticai.hw_measurements._helper.h5 import read_measurement

from .adc import CharacterizationADC, SettingsADC

settings = SettingsADC(
    system_id="0",
    voltage_min=-5.0,
    voltage_max=5.0,
    adc_reso=16,
    adc_chnl=[idx for idx in range(4)],
    adc_rang=[0.0, 5.0],
    daq_ovr=4,
    num_rpt=1,
    delta_steps=0.05,
    sleep_sec=0.01,
)


pytestmark = pytest.mark.slow


class TestADC(unittest.TestCase):
    def test_settings_date(self):
        date = settings.get_date_string()
        check = len(date.split("-")[0]) == 8 and len(date.split("-")[1]) == 6
        self.assertTrue(check)

    def test_settings_num_steps(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]

        points_result = []
        points_check = [201, 101, 21, 11, 5]
        delta_list = [0.05, 0.1, 0.5, 1, 2.5]
        for step in delta_list:
            set0.delta_steps = step
            points_result.append(set0.get_num_steps())
        np.testing.assert_array_equal(points_result, points_check)

    def test_settings_vcm(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]

        self.assertEqual(set0.get_common_mode_voltage(), 0.0)

    def test_settings_stimuli_one_step(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]
        set0.delta_steps = 1.0

        stimuli = set0.get_cycle_stimuli_input()
        check = np.array([-5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0])
        np.testing.assert_array_equal(stimuli, check)

    def test_settings_stimuli_half_step(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [0.0, 5.0]
        set0.delta_steps = 0.5

        stimuli = set0.get_cycle_stimuli_input()
        check = np.array([0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 5.0, 4.5, 5.0])
        np.testing.assert_array_almost_equal(stimuli, check, decimal=-1)

    def test_settings_result_array(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]
        set0.delta_steps = 0.5
        set0.num_rpt = 10

        result_shape = set0.get_cycle_empty_array().shape
        check_shape = (set0.num_rpt, set0.get_num_steps(), set0.daq_ovr)
        np.testing.assert_equal(result_shape, check_shape)

    def test_run_transfer_wo_ovr(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]
        set0.delta_steps = 0.5
        set0.num_rpt = 2

        path2config = get_path_to_project("temp_test/charac_config") / "adc"
        hndl = CharacterizationADC(path2config=path2config)
        self.assertTrue(path2config.exists())
        self.assertTrue((path2config / "Config_TestADC.json").exists())

        hndl.settings = set0
        results = hndl.run_test_transfer(
            func_mux=hndl.dummy_set_mux,
            func_daq=hndl.dummy_set_daq,
            func_sens=hndl.dummy_get_daq,
            func_dut=hndl.dummy_get_dut_adc,
            func_beep=hndl.dummy_beep,
        )
        self.assertTrue(len(results) == 1 + len(set0.adc_chnl))

    def test_run_transfer_with_writer_saves_same_data(self):
        set0 = deepcopy(settings)
        set0.adc_rang = [-5.0, 5.0]
        set0.delta_steps = 0.5
        set0.num_rpt = 2
        set0.adc_chnl = [0, 1]
        set0.daq_ovr = 3

        hndl = CharacterizationADC(path2config=get_path_to_project("temp_test/charac_config") / "adc")
        hndl.settings = set0
        path2folder = get_path_to_project("temp_test/files") / "adc_writer"
        with hndl.open_results(file_name="adc", settings=set0, folder_name=path2folder) as writer:
            results = hndl.run_test_transfer(
                func_mux=hndl.dummy_set_mux,
                func_daq=hndl.dummy_set_daq,
                func_sens=hndl.dummy_get_daq,
                func_dut=hndl.dummy_get_dut_adc,
                func_beep=hndl.dummy_beep,
                writer=writer,
            )
        data, loaded = read_measurement(path2folder / "adc.h5", load_settings=True)
        self.assertEqual(sorted(data), sorted(results))
        for key, value in results.items():
            np.testing.assert_array_equal(data[key], value)
        self.assertEqual(loaded["adc_chnl"], [0, 1])


if __name__ == "__main__":
    unittest.main()
