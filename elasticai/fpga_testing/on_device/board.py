from abc import ABC, abstractmethod
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path

from elasticai.fpga_testing.interface_handler import start_fpga
from elasticai.fpga_testing.runner import InterfaceRunner


class HardwareBoard(ABC):
    """Board of the hardware tests: its FPGA, how it is flashed and how it is accessed. The design is independent of
    the board, see HardwareTestFixture.set_design()

    Attributes:
        device:  DEVICE of the FPGA for the build (e.g. UP5K)
        package: PACKAGE of the FPGA for the build (e.g. sg48)
        freq:    Target frequency of the build in MHz
    """

    device: str
    package: str
    freq: float

    def check_connection(self) -> None:
        """Called before a design is built, the test is skipped with this message if the board is missing
        :raises ConnectionError:    If the board is not connected or its software is not installed
        """

    @abstractmethod
    def flash(self, bitstream: Path) -> None:
        """Writing the bitstream into the board"""
        ...

    @abstractmethod
    def connect(self) -> AbstractContextManager[InterfaceRunner]:
        """Context manager which starts the FPGA and yields the opened InterfaceRunner"""
        ...


@dataclass
class Env6MiniBoard(HardwareBoard):
    """elasticAI.env6-mini. The FPGA is flashed and accessed through its MCU, which needs the package `api` of
    elasticai.runtime.ENv6mini (folder 2_api) and a firmware with FPGA support

    Attributes:
        host:         Name of the host, "auto" searches the device
        device_class: Class of the runtime for the access, default: api.ENV6mini
        flash_class:  Class of the runtime for flashing, default: api.dev.FlashFPGA
    """

    host: str = "auto"
    device_class: Callable | None = None
    flash_class: Callable | None = None
    device: str = "UP5K"
    package: str = "sg48"
    freq: float = 25.0

    def check_connection(self) -> None:
        try:
            from api._basics.interfaces.interface_serial import InterfaceSerial  # type: ignore
        except ImportError as error:
            raise ConnectionError(
                "Package `api` of elasticai.runtime.ENv6mini is not installed"
            ) from error
        if not InterfaceSerial.is_device_available(self.host):
            raise ConnectionError("No elasticAI.env6-mini is connected with USB")

    def flash(self, bitstream: Path) -> None:
        """Writing the bitstream into the flash of the FPGA, skipped if the flash already contains it
        :param bitstream:   Path to the *.bin file
        :return:            None
        :raises RuntimeError:  If the content of the flash differs after writing
        """
        flash_class = self.flash_class
        if flash_class is None:
            from api.dev import FlashFPGA  # type: ignore

            flash_class = FlashFPGA

        # Restarting the MCU first, as in examples/use_fpga.py of the runtime
        flash_class(vendor="lattice", host=self.host).do_reset()
        flash = flash_class(vendor="lattice", host=self.host)
        try:
            if flash.check_bitstream_from_flash(bitstream, 0):
                flash.fpga_set_program_state(False)
                return
            flash.write_bitstream_into_flash(path2bitstream=bitstream, start_page=0, do_check=False)
            if not flash.check_bitstream_from_flash(bitstream, 0):
                raise RuntimeError("The content of the flash differs from the bitstream")
        finally:
            flash.close()

    @contextmanager
    def connect(self) -> Generator[InterfaceRunner]:
        device_class = self.device_class
        if device_class is None:
            from api import ENV6mini  # type: ignore

            device_class = ENV6mini

        fpga = device_class(host=self.host)
        try:
            start_fpga(fpga)
            # The runtime transfers frames with 6 bit address and 16 bit data
            runner = InterfaceRunner(handler=fpga, num_delay_messages=1, bitwidth_adr=6, bitwidth_data=16)
            runner.open()
            yield runner
        finally:
            fpga.close()
