from logging import Logger, getLogger
from math import floor
from pathlib import Path
from random import randint, random

from elasticai.hw_measurements._helper.h5 import FILE_SUFFIX, MeasurementWriter, save_measurement


def get_num_steps_in_range(start: float, stop: float, step: float) -> int:
    """Number of points of a sweep from start to stop (both included) with the step size step
    A tiny tolerance avoids that a rounding error of the division (e.g. 0.3 / 0.1 = 2.9999999999999996) cuts the last step.
    If the range is not a multiple of the step, the last incomplete step is cut off
    :param start:   Start value of the sweep
    :param stop:    Stop value of the sweep
    :param step:    Step size
    :return:        Number of points
    """
    return floor((stop - start) / step + 1e-9) + 1


class CharacterizationCommon:
    _input_val: float | int
    _logger: Logger

    def __init__(self) -> None:
        """Common class with functions used in all characterization methods"""
        self._logger = getLogger(__name__)

    @staticmethod
    def dummy_beep() -> None:
        """Function for bypassing the beep on DAQ device
        :return:        None
        """
        pass

    @staticmethod
    def dummy_reset() -> None:
        """Function for bypassing the device reset
        :return:        None
        """
        pass

    def dummy_get_stim_value(self) -> float | int:
        """Function for getting the input stimulation value"""
        return self._input_val

    @staticmethod
    def dummy_set_mux(chnl: int) -> None:
        """Function for bypassing the definition of the multiplexer stage
        :param chnl:    Integer with MUX number
        :return:        None
        """
        pass

    @staticmethod
    def dummy_set_dut_dac(chnl: int, data: int) -> None:
        """Function for bypassing the definition of the DAC output
        :param chnl:    Integer with DAC number
        :param data:    Integer with DAC data
        :return:        None
        """
        pass

    @staticmethod
    def dummy_get_dut_adc(chnl: int) -> int:
        """Function for bypassing the definition of the ADC output
        :param chnl:    Integer with DAC number
        :return:        None
        """
        return chnl + randint(a=0, b=(2**16) - 1)

    @staticmethod
    def dummy_get_daq() -> float:
        """Function for bypassing the definition of the DAQ measurement device
        :return:        Floating value in range of [-1, +1]
        """
        return 2 * (0.5 - random())

    @staticmethod
    def dummy_set_daq(val: float) -> None:
        """Function for bypassing the definition of the DAQ measurement device
        :return:        Floating value in range of [-1, +1]
        """
        pass

    def open_results(self, file_name: str, settings: object, folder_name: Path) -> MeasurementWriter:
        """Function for opening the file for writing the results continuously during the measurement in HDF5 format
        :param file_name:   Name of file to save (without extension)
        :param settings:    Class with settings
        :param folder_name: Name of folder where results will be saved
        :return:            MeasurementWriter (use it with 'with' and give it to the run_test function)
        """
        path2save = folder_name / f"{file_name}{FILE_SUFFIX}"
        self._logger.debug(f"Writing results continuously into: {path2save}")
        return MeasurementWriter(path=path2save, settings=settings)

    def save_results(self, file_name: str, settings: object, data: dict, folder_name: Path) -> None:
        """Function for saving the measured data in HDF5 format after the measurement (all data in memory)
        :param file_name:   Name of file to save (without extension)
        :param settings:    Class with settings
        :param data:        Dictionary with results from measurement
        :param folder_name: Name of folder where results will be saved
        :return:            None
        """
        path2save = save_measurement(
            path=folder_name / f"{file_name}{FILE_SUFFIX}", data=data, settings=settings
        )
        self._logger.debug(f"Saved results in file: {path2save}")
        self._logger.debug(f"Saved measured with {len(data)} entries")
