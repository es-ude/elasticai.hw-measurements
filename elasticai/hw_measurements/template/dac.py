from logging import Logger, getLogger
from pathlib import Path
from time import sleep

# PYTHON API OF THE DUT HAVE TO BE INCLUDED
from src import DriverDUT

from elasticai.hw_measurements import DriverPort, DriverPortIES, get_path_to_project, init_project_folder
from elasticai.hw_measurements.charac.dac import CharacterizationDAC
from elasticai.hw_measurements.driver import DriverDMM6500


class TestHandlerDAC:
    _hndl_test: CharacterizationDAC
    _hndl_dut: DriverDUT
    _hndl_daq: DriverDMM6500
    _logger: Logger = getLogger(__name__)
    _en_debug: bool = False
    _file_name: str
    _folder_name: Path
    _search_index: str = "dac"

    def __init__(
        self,
        com_dut: str,
        com_sets: DriverPort = DriverPortIES,
        en_debug: bool = False,
        only_plot: bool = False,
    ) -> None:
        """Class for handling the Analog-Digital-Converter test routine
        :param com_dut:     String with COM-Port of DUT board
        :param com_sets:    Class with COM-Ports of laboratory devices
        :param en_debug:    Boolean for enabling debugging mode (without DAQ hardware) (default=False)
        :param only_plot:   Boolean for plotting mode (default=False)
        """
        init_project_folder()
        self._hndl_test = CharacterizationDAC()
        system_id = int(self._hndl_test.settings.system_id)
        self._file_name = (
            f"{self._hndl_test.settings.get_date_string()}_{self._search_index}_charac_id-{system_id:03d}"
        )
        self._folder_name = get_path_to_project() / "runs"

        if not only_plot:
            self._hndl_dut = DriverDUT(port=com_dut, timeout=1.0)
        self._en_debug = en_debug
        if not self._en_debug and not only_plot:
            self._hndl_daq = DriverDMM6500()
            self._hndl_daq.serial_start_known_target(resource_name=com_sets.com_dmm, do_reset=True)
            self._hndl_daq.do_beep()

    def get_overview_folder(self) -> list:
        """Function to get an overview of available measurement files (HDF5)"""
        return list(self._folder_name.glob("*.h5"))

    def run_transfer_test(self, get_voltage: bool = True) -> dict:
        """Function for running the ADC test on DUT device
        :return:            Dictionary with ['stim': DAC input stream, 'settings': Settings, 'ch<X>': DAQ results with 'val' and 'std']
        """
        sleep(0.5)
        with self._hndl_test.open_results(
            file_name=self._file_name,
            settings=self._hndl_test.settings,
            folder_name=self._folder_name,
        ) as writer:
            results = self._hndl_test.run_test_dac_transfer(
                func_mux=self._hndl_dut.change_adc_mux,
                func_dac=self._hndl_test.dummy_set_daq,
                func_daq=(self._hndl_daq.get_voltage if get_voltage else self._hndl_daq.get_current)
                if not self._en_debug
                else self._hndl_test.dummy_get_daq,
                func_beep=self._hndl_daq.do_beep if not self._en_debug else self._hndl_test.dummy_beep,
                writer=writer,
            )
        return results

    def plot_results_from_measurement(self, results: dict) -> None:
        """Function for plotting the ADC test results
        :param results:     Dictionary from measurement
        :return:            None
        """
        self._hndl_test.plot_characteristic_results_direct(
            data=results, file_name=self._file_name, path=self._folder_name.as_posix()
        )

    def plot_results_from_file(self, path2file: Path) -> None:
        """Function for plotting the ADC test results
        :param path2file:   String with path to file
        :return:            None
        """
        if self._search_index in path2file:
            self._hndl_test.plot_characteristic_results_from_file(
                path=path2file.parent, file_name=path2file.name
            )


def run_test() -> None:
    bool_only_plot = False
    hndl = TestHandlerDAC(com_dut="COM7", en_debug=False, only_plot=bool_only_plot)

    if not bool_only_plot:
        data = hndl.run_transfer_test()
        hndl.plot_results_from_measurement(data)
    else:
        for file in hndl.get_overview_folder():
            hndl.plot_results_from_file(file)
