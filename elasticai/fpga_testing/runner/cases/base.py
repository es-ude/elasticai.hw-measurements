from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from time import time_ns

from tqdm import tqdm

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper import YamlConfigHandler
from elasticai.fpga_testing.definitions import ConfigurationDUT
from elasticai.fpga_testing.runner.interface_runner import InterfaceRunner
from elasticai.fpga_testing.runner.prepare_funcs import DataProcessor
from elasticai.hw_measurements import save_measurement


class ExperimentCase[Settings](ABC):
    """Common interface of all test cases. A test case only describes its settings, the frames which are sent to
    the DUT, the evaluation of the answers and the plot. The procedure itself is the same for all cases (run)

    Attributes:
        name:           Name of the case (used for the result folder and the result file)
        config_label:   Name of the case in the file name of its settings
    """

    name: str
    config_label: str
    device: InterfaceRunner
    slot: int
    header: ConfigurationDUT
    frames: DataProcessor
    settings: Settings

    def __init__(self, device: InterfaceRunner, slot: int) -> None:
        """Reading the header of the DUT and loading the settings of the case
        :param device:  Device with InterfaceRunner interface
        :param slot:    Slot of the DUT in TEST_ENVIRONMENT (Verilog)
        """
        self.device = device
        self.slot = slot
        self.header = device.get_dut_config(slot)
        self.frames = DataProcessor(
            bitwidth_data=device.protocol.bitwidth_data, bitwidth_adr=device.protocol.bitwidth_adr
        )
        default = self.default_settings()
        self.settings = YamlConfigHandler(
            default,
            path2yaml=get_path_to_project("config"),
            yaml_name=f"Config_{slot:03d}_{self.config_label}",
        ).get_class(type(default))

    @property
    def is_signed(self) -> bool:
        """True if the data of the DUT is signed"""
        return False

    @abstractmethod
    def default_settings(self) -> Settings:
        """Settings (dataclass), which are used if there is no settings file yet. They depend on the header
        :return:    Object with the default settings
        """
        ...

    @abstractmethod
    def stimuli(self) -> list[bytes]:
        """Building the frames which are sent to the DUT
        :return:    List with the frame streams, each one is one transmission run
        """
        ...

    @abstractmethod
    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        """Evaluating the answers of the DUT
        :param answers:     Data fields of the received frames of each run (without the delayed ones)
        :param durations:   Duration of each run in ns
        :return:            Data which is saved and plotted
        """
        ...

    @abstractmethod
    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        """Plotting the results
        :param result:      Return value of evaluate()
        :param path:        Folder for saving the figures
        :param block_plot:  Blocking and showing plot
        """
        ...

    def run(self, block_plot: bool = False) -> Path:
        """Running the test case on the device, saving and plotting the results
        :param block_plot:  Blocking and showing plot
        :return:            Folder with the results
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = get_path_to_project("runs") / f"{timestamp}_{self.name}_{self.slot:02d}"
        path.mkdir(parents=True, exist_ok=True)

        answers, durations = self._transmit(self.stimuli())
        result = self.evaluate(answers, durations)
        save_measurement(path / f"results_{self.name}.h5", result, settings=self.settings)
        self.plot(result, path, block_plot)
        return path

    def _transmit(self, streams: list[bytes]) -> tuple[list[list[int]], list[int]]:
        answers, durations = list(), list()
        self.device.open_serial()
        try:
            if not self.device.is_active:
                raise RuntimeError("Device not open - Please check communication!")
            self.device.select_device_for_testing(self.slot)
            self.device.set_led_fpga(True)
            for stream in tqdm(streams, desc=f"Processing {self.name}"):
                packets = self.device.slice_data_for_transmission(stream)
                start = time_ns()
                received = b"".join(self.device.do_inference(packet) for packet in packets)
                durations.append(time_ns() - start)
                # --- Delay for getting last samples
                received += self.device.do_inference_empty(self.device.get_slicing_position)
                answers.append(self.device.slice_data_from_transmission(received, self.is_signed))
            self.device.set_led_fpga(False)
        finally:
            self.device.close_serial()
        return answers, durations
