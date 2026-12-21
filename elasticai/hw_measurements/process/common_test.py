import unittest

import numpy as np
import pytest

from elasticai.hw_measurements import get_path_to_project
from elasticai.hw_measurements._helper.h5 import save_measurement
from elasticai.hw_measurements.process.common import LoadedData, ProcessCommon


class TestDataAnalysis(unittest.TestCase):
    path2data = get_path_to_project(new_folder="test_data")

    def test_get_data_overview(self):
        ovr = ProcessCommon().get_data_overview(path=self.path2data, acronym="dac")
        self.assertTrue(len(ovr) > 0)
        self.assertTrue(ovr[0].name == "dac_charac.npz")

    def test_load_data_from_file_wrong_path(self):
        hndl = ProcessCommon()
        try:
            hndl.load_data(path=self.path2data, file_name="dac.npz", load_settings=False)
        except FileNotFoundError:
            self.assertTrue(True)
        else:
            self.assertTrue(False)

    def test_load_data_from_file_wo_settings(self):
        hndl = ProcessCommon()
        file = hndl.get_data_overview(path=self.path2data, acronym="dac")[0]
        data = hndl.load_data(path=file.parent, file_name=file.name, load_settings=False)

        self.assertTrue(type(data) == LoadedData)
        self.assertTrue(len(data.data) == 17)
        self.assertTrue(len(data.settings) == 0)

    @pytest.mark.xfail(reason="Error due to settings loading")
    def test_load_data_from_file_with_settings(self):
        hndl = ProcessCommon()
        file = hndl.get_data_overview(path=self.path2data, acronym="dac")[0]
        data = hndl.load_data(path=file.parent, file_name=file.name, load_settings=True)

        self.assertTrue(type(data) == LoadedData)
        self.assertTrue(len(data.data) == 17)
        self.assertTrue(len(data.settings) == 0)

    def test_load_data_from_h5_file(self):
        path2folder = get_path_to_project("temp_test/files") / "process_h5"
        data = {"stim": np.arange(3.0), "ch00": np.ones((2, 3, 4))}
        save_measurement(path2folder / "dac_charac.h5", data=data, settings={"num_rpt": 2})

        hndl = ProcessCommon()
        loaded = hndl.load_data(path=path2folder, file_name="dac_charac.h5", load_settings=True)
        self.assertTrue(type(loaded) == LoadedData)
        np.testing.assert_array_equal(loaded.data["ch00"], data["ch00"])
        self.assertEqual(loaded.settings, {"num_rpt": 2})
        self.assertEqual(len(hndl.load_data(path=path2folder, file_name="dac_charac.h5").settings), 0)

    def test_process_data_from_h5_file(self):
        path2folder = get_path_to_project("temp_test/files") / "process_h5"
        data = {"stim": np.arange(3.0), "ch00": np.ones((2, 3, 4))}
        save_measurement(path2folder / "dac_charac.h5", data=data)

        rslt = ProcessCommon().process_data_from_file(path=path2folder, file_name="dac_charac.h5")
        np.testing.assert_array_equal(rslt["ch00"]["mean"], np.ones(3))

    def test_process_data_direct(self):
        hndl = ProcessCommon()
        file = hndl.get_data_overview(path=self.path2data, acronym="dac")[0]
        data = hndl.load_data(path=file.parent, file_name=file.name, load_settings=False)

        data_new = hndl.process_data_direct(data.data)
        self.assertTrue(len(data_new) == len(data.data))
        self.assertTrue(len(data_new["ch00"]) == 2)

    def test_process_data_from_file(self):
        hndl = ProcessCommon()
        file = hndl.get_data_overview(path=self.path2data, acronym="dac")[0]

        data_new = hndl.process_data_from_file(path=file.parent, file_name=file.name, load_settings=False)
        self.assertTrue(len(data_new["ch00"]) == 2)

    def test_process_data_direct_std_over_repetitions(self):
        data = np.random.default_rng(0).normal(size=(5, 10, 1))

        rslt = ProcessCommon().process_data_direct({"stim": np.arange(10.0), "ch00": data})
        np.testing.assert_allclose(rslt["ch00"]["mean"], data.mean(axis=0)[:, 0])
        np.testing.assert_allclose(rslt["ch00"]["std"], data.std(axis=0)[:, 0])
        assert np.all(rslt["ch00"]["std"] > 0.0)

    def test_process_data_direct_std_over_repetitions_and_oversampling(self):
        data = np.random.default_rng(1).normal(size=(3, 8, 4))

        rslt = ProcessCommon().process_data_direct({"stim": np.arange(8.0), "ch00": data})
        np.testing.assert_allclose(rslt["ch00"]["mean"], data.mean(axis=(0, 2)))
        np.testing.assert_allclose(rslt["ch00"]["std"], data.std(axis=(0, 2)))

    def test_process_data_direct_std_of_constant_data_is_zero(self):
        data = np.full((4, 6, 3), 2.5)

        rslt = ProcessCommon().process_data_direct({"stim": np.arange(6.0), "ch00": data})
        np.testing.assert_array_equal(rslt["ch00"]["std"], np.zeros(6))

    def test_get_data_overview_checks_only_the_file_name(self):
        path = get_path_to_project("temp_test/files") / "dac_overview"
        path.mkdir(parents=True, exist_ok=True)
        for name in ["adc_run.h5", "dac_run.h5", "dac_run2.h5"]:
            (path / name).write_bytes(b"")

        self.assertEqual(
            [file.name for file in ProcessCommon.get_data_overview(path, "dac")],
            ["dac_run.h5", "dac_run2.h5"],
        )
        self.assertEqual(
            [file.name for file in ProcessCommon.get_data_overview(path, "adc")], ["adc_run.h5"]
        )

    def test_load_data_from_legacy_npy_file_of_the_test_cases(self):
        path2folder = get_path_to_project("temp_test/files") / "process_npy"
        path2folder.mkdir(parents=True, exist_ok=True)
        data = {"process_time": [5], "data_out": [np.arange(3.0)]}
        np.save((path2folder / "results_echo.npy").as_posix(), data, allow_pickle=True)

        loaded = ProcessCommon().load_data(path=path2folder, file_name="results_echo.npy")
        self.assertEqual(loaded.data["process_time"], [5])
        np.testing.assert_array_equal(loaded.data["data_out"][0], np.arange(3.0))
