from dataclasses import dataclass
from datetime import datetime
from logging import Logger, getLogger
from os.path import splitext
from pathlib import Path
from time import sleep

import numpy as np
from tqdm import tqdm

from elasticai.hw_measurements._helper.h5 import MeasurementWriter
from elasticai.hw_measurements._helper.json import JsonHandler
from elasticai.hw_measurements.charac.common import CharacterizationCommon
from elasticai.hw_measurements.plots import plot_transfer_function_metric, plot_transfer_function_norm
from elasticai.hw_measurements.process.data import MetricCalculator


@dataclass
class SettingsDAC:
    """Class with settings for testing the DUT of Digital-Analog-Converter (DAC)
    Attributes:
        system_id:      String with system name or ID
        dac_reso:   Integer with bit resolution of DAC
        dac_chnl:   List with DAC channel IDs to test (like: [idx for idx in range (16)])
        dac_rang:   List with [min, max] digital ranges for testing the N-bit DAC (like: [0, 65535])
        daq_ovr:    Integer number for oversampling of DAQ system
        num_rpt:    Integer of completes cycles to run DAQ
        num_steps:  Integer of intermediate steps in ramping
        sleep_sec:  Sleeping seconds between each DAQ setting
    """

    system_id: str
    dac_reso: int
    dac_chnl: list
    dac_rang: list
    daq_ovr: int
    num_rpt: int
    num_steps: int
    sleep_sec: float

    @staticmethod
    def get_date_string() -> str:
        """Function for getting the datetime in string format"""
        return datetime.now().strftime("%Y%m%d-%H%M%S")

    def get_num_steps(self) -> int:
        """Function for getting the number of steps in testing"""
        assert len(self.dac_rang) == 2, "Variable: adc_rang - Length must be 2"
        assert self.dac_rang[0] < self.dac_rang[1], (
            "Variable: adc_rang[0] must be smaller than adc_rang[1]"
        )
        return int((self.dac_rang[1] - self.dac_rang[0]) / self.num_steps) + 1

    def get_cycle_stimuli_input(self) -> np.ndarray:
        """Getting the numpy array with a stimuli with sawtooth waveform"""
        return np.linspace(
            start=self.dac_rang[0],
            stop=self.dac_rang[1],
            num=self.get_num_steps(),
            endpoint=True,
            dtype=int,
        )

    def get_cycle_empty_array(self) -> np.ndarray:
        """Function for generating an empty numpy array with right size"""
        assert self.daq_ovr > 0, "Variable: adc_ovr - Must be greater than 1"
        return np.zeros(shape=(self.num_rpt, self.get_num_steps(), self.daq_ovr), dtype=float)


DefaultSettingsDAC = SettingsDAC(
    system_id="0",
    dac_reso=16,
    dac_chnl=[idx for idx in range(16)],
    dac_rang=[0, 2**16 - 1],
    daq_ovr=1,
    num_rpt=1,
    num_steps=1,
    sleep_sec=0.1,
)


class CharacterizationDAC(CharacterizationCommon):
    settings: SettingsDAC
    _input_val: int
    _logger: Logger

    def __init__(self, path2config: Path = Path("config")) -> None:
        """Class for handling the measurement routine for characterizing a Digital-Analog-Converter (DAC)
        :param path2config: Path to the folder with the settings file (JSON)
        :return:            None
        """
        super().__init__()
        self._logger = getLogger(__name__)
        self.settings = JsonHandler(
            template=DefaultSettingsDAC, path=path2config, file_name="Config_TestDAC"
        ).get_class(SettingsDAC)

    def run_test_dac_transfer(
        self, func_mux, func_dac, func_daq, func_beep, writer: MeasurementWriter | None = None
    ) -> dict:
        """Function for characterizing the transfer function of the DAC
        :param func_mux:    Function for defining the pre-processing part of the hardware DUT, setting the DAC channel with inputs (chnl)
        :param func_dac:    Function for applying selected channel and data on DUT-DAC with input params (chnl, data)
        :param func_daq:    Function for sensing the DAC output with external multimeter device
        :param func_beep:   Function for do a beep in DAQ
        :param writer:      Optional MeasurementWriter for writing each measured value continuously into a HDF5 file
        :return:            Dictionary with ['stim': input test signal of one repetition, 'settings': Settings, 'ch<X>': DAQ results with 'val' and 'std']"""
        stimuli = self.settings.get_cycle_stimuli_input()

        results = {"stim": stimuli}
        if writer is not None:
            writer.write_array("stim", stimuli)
        for chnl in self.settings.dac_chnl:
            results_ch = self.settings.get_cycle_empty_array()
            if writer is not None:
                writer.create_dataset(f"ch{chnl:02d}", shape=results_ch.shape)
            func_mux(chnl)
            self._logger.debug(f"Prepared DAC channel: {chnl}")

            for rpt_idx in range(self.settings.num_rpt):
                for val_idx, data in enumerate(
                    tqdm(
                        stimuli,
                        ncols=100,
                        desc=f"Process CH{chnl} @ repetition {1 + rpt_idx}/{self.settings.num_rpt}",
                    )
                ):
                    self._input_val = data
                    func_dac(chnl, data)
                    sleep(self.settings.sleep_sec)
                    for ovr_idx in range(self.settings.daq_ovr):
                        results_ch[rpt_idx, val_idx, ovr_idx] = func_daq()
                    if writer is not None:
                        writer.write(f"ch{chnl:02d}", (rpt_idx, val_idx), results_ch[rpt_idx, val_idx])
                self._logger.debug(f"Sweep DAC channel: {chnl}")

                func_beep()
            results.update({f"ch{chnl:02d}": results_ch})
        for _ in range(4):
            sleep(0.5)
            func_beep()

        return results

    def plot_characteristic_results_from_file(self, path: Path, file_name: str) -> None:
        """Function for plotting the loaded data files
        :param path:        Path to the numpy files with DAQ results
        :param file_name:   Name of numpy array with DAQ results to load
        :return:            None
        """
        hndl = MetricCalculator()
        self._logger.info("Loading the data file")
        data = hndl.load_data(path=path, file_name=file_name, load_settings=False).data
        self._logger.info("Calculating the metric")
        metric = hndl.process_data_direct(data)

        self.__plot_characteristic(metric=metric, path2save=path.as_posix(), file_name=file_name)

    def plot_characteristic_results_direct(self, data: dict, file_name: str, path: str) -> None:
        """Function for plotting the loaded data files
        :param data:        Dictionary with measurement data ['stim', 'ch<x>', ...]
        :param path:        Path to measurement in which the figures are saved
        :param file_name:   Name of figure file to save
        :return:            None
        """
        hndl = MetricCalculator()
        self._logger.info("Calculating the metric")
        metric = hndl.process_data_direct(data)
        self.__plot_characteristic(metric=metric, path2save=path, file_name=file_name)

    def __plot_characteristic(self, metric: dict, path2save: str, file_name: str) -> None:
        self._logger.info("Plotting the signals")
        hndl = MetricCalculator()
        file_name_wo_ext = splitext(file_name)[0]

        plot_transfer_function_norm(
            data=metric,
            path2save=path2save,
            xlabel="Applied DAC data",
            ylabel="DAC Output Voltage [V]",
            title="",
            file_name=f"{file_name_wo_ext}_norm",
        )
        plot_transfer_function_metric(
            data=metric,
            func=hndl.calculate_lsb,
            path2save=path2save,
            xlabel="Applied DAC data",
            ylabel="DAC Output LSB [V]",
            title="",
            file_name=f"{file_name_wo_ext}_lsb",
        )
        plot_transfer_function_metric(
            data=metric,
            func=hndl.calculate_dnl,
            path2save=path2save,
            xlabel="Applied DAC data",
            ylabel="DAC DNL",
            title="",
            file_name=f"{file_name_wo_ext}_dnl",
        )
