from dataclasses import dataclass
from datetime import datetime
from logging import Logger, getLogger
from os.path import splitext
from pathlib import Path
from time import sleep

import numpy as np
from tqdm import tqdm

from elasticai.hw_measurements._helper.h5 import MeasurementWriter
from elasticai.hw_measurements._helper.yaml import YamlConfigHandler
from elasticai.hw_measurements.charac.common import CharacterizationCommon
from elasticai.hw_measurements.plots import plot_transfer_function_metric, plot_transfer_function_norm
from elasticai.hw_measurements.process.data import MetricCalculator


@dataclass
class SettingsAmplifier:
    """Class with settings for testing an electrical amplifier stage (DUT)
    Attributes:
        system_id:      String with system name or ID
        vss:            Floating with minimal applied voltage
        vdd:            Floating with maximal applied voltage
        test_rang:      List with [min, max] analog ranges for amplifier (like: [-5.0, +5.0])
        daq_ovr:        Integer number for oversampling of DAQ system
        num_rpt:        Integer of completes cycles to run DAQ
        delta_steps:    Float of intermediate steps in changing values
        sleep_sec:      Sleeping seconds between each DAQ setting
    """

    system_id: str
    vss: float
    vdd: float
    test_rang: list
    daq_ovr: int
    num_rpt: int
    delta_steps: float
    sleep_sec: float

    @staticmethod
    def get_date_string() -> str:
        """Function for getting the datetime in string format"""
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def get_common_mode_voltage(self) -> float:
        """Getting the Common Mode Voltage (VCM) of the DUT"""
        return (self.vdd + self.vss) / 2

    def get_num_steps(self) -> int:
        """Function for getting the number of steps in testing"""
        assert len(self.test_rang) == 2, "Variable: test_rang - Length must be 2"
        assert self.test_rang[0] < self.test_rang[1], (
            "Variable: test_rang[0] must be smaller than test_rang[1]"
        )
        assert self.vss <= self.test_rang[0] and self.vss < self.test_rang[1], (
            "Variable: vss must be smaller than test_rang"
        )
        assert self.vdd > self.test_rang[0] and self.vdd >= self.test_rang[1], (
            "Variable: vdd must be greater than test_rang"
        )
        return int((self.test_rang[1] - self.test_rang[0]) / self.delta_steps) + 1

    def get_cycle_stimuli_input(self) -> np.ndarray:
        return np.linspace(
            start=self.test_rang[0],
            stop=self.test_rang[1],
            num=self.get_num_steps(),
            endpoint=True,
            dtype=float,
        )

    def get_cycle_empty_array(self) -> np.ndarray:
        """Function for generating an empty numpy array with right size"""
        assert self.daq_ovr > 0, "Variable: daq_ovr - Must be greater than 1"
        return np.zeros(
            shape=(self.num_rpt, self.get_cycle_stimuli_input().size, self.daq_ovr), dtype=float
        )


DefaultSettingsAmplifier = SettingsAmplifier(
    system_id="0",
    vss=0.0,
    vdd=5.0,
    test_rang=[0.0, 5.0],
    daq_ovr=1,
    num_rpt=1,
    delta_steps=0.05,
    sleep_sec=0.1,
)


class CharacterizationAmplifier(CharacterizationCommon):
    settings: SettingsAmplifier
    _input_val: float
    _logger: Logger

    def __init__(self, path2yaml: Path = Path("config")) -> None:
        """Class for handling the measurement routine for characterizing an analog amplifier
        :param path2yaml:   Path to yaml config file
        :return:            None
        """
        super().__init__()
        self._logger = getLogger(__name__)
        self.settings = YamlConfigHandler(
            yaml_template=DefaultSettingsAmplifier,
            path2yaml=path2yaml,
            yaml_name="Config_TestAmplifier",
        ).get_class(SettingsAmplifier)

    def run_test_transfer(
        self,
        chnl: int,
        func_mux,
        func_set_daq,
        func_sens,
        func_get_daq,
        func_beep,
        writer: MeasurementWriter | None = None,
    ) -> dict:
        """Function for characterizing the transfer function of the Amplifier
        :param chnl:            Integer number for testing the channel
        :param func_mux:        Function for defining the testmode of the hardware DUT with defining the channel (chnl)
        :param func_set_daq:    Function for applying selected voltage/current signal on DAQ with input params (data)
        :param func_sens:       Function for getting the applied voltage/current (sensing) from DAQ device
        :param func_get_daq:    Function for sensing the DUT-amplifier output from DAQ
        :param func_beep:       Function for do a beep in DAQ
        :param writer:          Optional MeasurementWriter for writing each measured value continuously into a HDF5 file
        :return:                Dictionary with ['stim': input test signal of one repetition, 'settings': Settings, 'rpt<X>': Test results]"""
        stimuli = self.settings.get_cycle_stimuli_input()
        results = {"stim": stimuli}

        sens_test = self.settings.get_cycle_empty_array()
        results_ch = self.settings.get_cycle_empty_array()
        if writer is not None:
            # Like in the returned dictionary, each 'rpt<X>' holds the array of all repetitions (hard links, no copies)
            writer.write_array("stim", stimuli)
            writer.create_dataset("rpt00", shape=results_ch.shape)
            for rpt_idx in range(1, self.settings.num_rpt):
                writer.link(f"rpt{rpt_idx:02d}", "rpt00")
        func_mux(chnl)
        self._logger.debug(f"Prepared Amplifier channel: {chnl}")

        for rpt_idx in range(self.settings.num_rpt):
            for val_idx, data in enumerate(
                tqdm(
                    stimuli,
                    ncols=100,
                    desc=f"Process CH{chnl} @ repetition {1 + rpt_idx}/{self.settings.num_rpt}",
                )
            ):
                self._input_val = data
                func_set_daq(data)
                sleep(self.settings.sleep_sec)
                for daq_idx in range(self.settings.daq_ovr):
                    sens_test[rpt_idx, val_idx, daq_idx] = func_sens()
                    results_ch[rpt_idx, val_idx, daq_idx] = func_get_daq()
                if writer is not None:
                    writer.write("rpt00", (rpt_idx, val_idx), results_ch[rpt_idx, val_idx])

            func_beep()
            results.update({f"rpt{rpt_idx:02d}": results_ch})
        for _ in range(4):
            sleep(0.5)
            func_beep()
        return results

    def plot_characteristic_results_direct(self, data: dict, file_name: str, path: str) -> None:
        """Function for plotting the loaded data files
        :param data:        Dictionary with measurement data ['stim', 'ch<x>', ...]
        :param path:        Path to measurement in which the figures are saved
        :param file_name:   Name of figure file to save
        :return:            None
        """
        self.__plot_characteristic(data=data, path2save=path, file_name=file_name)

    def plot_characteristic_results_from_file(self, file_name: str, path: Path) -> None:
        """Function for plotting the loaded data files
        :param path:        Path to measurement in which the figures are saved
        :param file_name:   Name of figure file to save
        :return:            None
        """
        self._logger.info("Loading the data file")
        data = MetricCalculator().load_data(path=path, file_name=file_name, load_settings=False).data
        self._logger.info("Calculating the metric")

        self.__plot_characteristic(data=data, path2save=path.as_posix(), file_name=file_name)

    def __plot_characteristic(self, data: dict, path2save: str, file_name: str) -> None:
        hndl = MetricCalculator()
        metric = hndl.process_data_direct(data)
        self._logger.info("Calculating the metric")

        file_name_wo_ext = splitext(file_name)[0]
        xtext = r"Voltage $V_{in}$ [V]"
        plot_transfer_function_norm(
            data=metric,
            path2save=path2save,
            xlabel=xtext,
            ylabel=r"Voltage $V_{out}$ [V]",
            title="",
            file_name=f"{file_name_wo_ext}_norm",
        )

        plot_transfer_function_metric(
            data=metric,
            func=hndl.calculate_gain_from_transfer,
            path2save=path2save,
            xlabel=xtext,
            ylabel="Gain [V/V]",
            title="",
            file_name=f"{file_name_wo_ext}_gain",
        )
