from abc import ABC, abstractmethod
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from tqdm import tqdm

from elasticai.fpga_testing import get_path_to_project
from elasticai.fpga_testing._helper import YamlConfigHandler
from elasticai.fpga_testing.definitions import ConfigurationDUT
from elasticai.fpga_testing.runner.interface_runner import InterfaceRunner
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol
from elasticai.hw_measurements import save_measurement


class ExperimentCase[Settings](ABC):
    """Common interface of all test cases. A test case only describes its settings, the frames which are sent to
    the DUT, the evaluation of the answers and the plot. The procedure itself is the same for all cases (run)

    Attributes:
        name:           Name of the case (used for the result folder and the result file)
        config_label:   Name of the case in the file name of its settings
        passed:         Result of check() after run(), None if the case has no reference
    """

    name: str
    config_label: str
    device: InterfaceRunner
    slot: int
    header: ConfigurationDUT
    frames: VerilogProtocol
    settings: Settings
    passed: bool | None = None

    def __init__(self, device: InterfaceRunner, slot: int) -> None:
        """Reading the header of the DUT and loading the settings of the case
        :param device:  Device with InterfaceRunner interface
        :param slot:    Slot of the DUT in TEST_ENVIRONMENT (Verilog)
        """
        self.device = device
        self.slot = slot
        self.header = device.get_dut_config(slot)
        self.frames = device._protocol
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
        """Settings (dataclass), which are used if there is no settings file yet. Properties of the DUT do not
        belong to them, they are read from the header of the running design
        :return:    Object with the default settings
        """
        ...

    def stimuli(self) -> list[bytes]:
        """Building the frames which are sent to the DUT
        :return:    List with the frame streams, each one is one transmission run
        """
        raise NotImplementedError("stimuli() is needed, if measure() is not overridden")

    def evaluate(self, answers: list[list[int]], durations: list[int]) -> dict:
        """Evaluating the answers of the DUT
        :param answers:     Data fields of the received frames of each run (without the delayed ones)
        :param durations:   Duration of each run in ns
        :return:            Data which is saved and plotted
        """
        raise NotImplementedError("evaluate() is needed, if measure() is not overridden")

    def check(self, result: dict) -> bool | None:
        """Comparing the answers of the DUT with the expected values
        :param result:      Return value of evaluate()
        :return:            True if the DUT works as expected, None if the case has no reference
        """
        return None

    @abstractmethod
    def plot(self, result: dict, path: Path, block_plot: bool) -> None:
        """Plotting the results
        :param result:      Return value of evaluate()
        :param path:        Folder for saving the figures
        :param block_plot:  Blocking and showing plot
        """
        ...

    def measure(self) -> dict:
        """Operating the DUT, the device is open and the DUT is selected. By default, the frames of stimuli() are
        transmitted without looking at the answers in between. A case which has to wait for the DUT overrides it and uses
        the functions of the device: write_data(), start(), wait_until_ready() and read_data()
        :return:            Data which is saved and plotted
        """
        answers, durations = self._transmit(self.stimuli())
        return self.evaluate(answers, durations)

    def run(self, block_plot: bool = False) -> Path:
        """Running the test case on the device, checking, saving and plotting the results
        :param block_plot:  Blocking and showing plot
        :return:            Folder with the results
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = get_path_to_project("runs") / f"{timestamp}_{self.name}_{self.slot:02d}"
        path.mkdir(parents=True, exist_ok=True)

        with self._selected_dut():
            result = self.measure()
            # Latency of the last run, measured on the device
            result = result | {"clock_cycles": self.device.get_dut_config(self.slot).clock_cycles}
        self.passed = self.check(result)
        if self.passed is not None:
            result = result | {"passed": self.passed}
            print(f"{self.name} (slot {self.slot}): {'passed' if self.passed else 'FAILED'}")
        save_measurement(path / f"results_{self.name}.h5", result, settings=self.settings)
        self.plot(result, path, block_plot)
        return path

    @contextmanager
    def _selected_dut(self) -> Generator[None]:
        """Opening the device and selecting the DUT, the LED of the FPGA is on during the measurement"""
        self.device.open()
        try:
            if not self.device.is_active:
                raise RuntimeError("Device not open - Please check communication!")
            self.device.select_device_for_testing(self.slot)
            self.device.set_led_fpga(True)
            yield
            self.device.set_led_fpga(False)
        finally:
            self.device.close()

    def _stream_values(self, values: Iterable[int], scaling: int) -> bytes:
        """Frames for streaming values through the DUT: each one is written to address 0 and starts one run. The
        answer to a value comes two frames later, so two empty frames are at the end
        :param values:      Input values of the DUT
        :param scaling:     Factor for placing the values at the top of the data field
        :return:            Bytes of all frames
        """
        p = self.frames
        frames = [p.write(0, value * scaling, self.is_signed) + p.trigger() for value in values]
        return b"".join(frames) + 2 * p.empty()

    def _transmit(self, streams: list[bytes]) -> tuple[list[list[int]], list[int]]:
        answers, durations = list(), list()
        for stream in tqdm(streams, desc=f"Processing {self.name}"):
            answer, duration = self.device._transmit(stream, is_signed=self.is_signed)
            answers.append(answer)
            durations.append(duration)
        return answers, durations
