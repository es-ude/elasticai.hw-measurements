from abc import ABC, abstractmethod
from time import sleep
from typing import Any


class InterfaceHandler(ABC):
    """Transmission of bytes between computer and device. This is the part which a user has to implement for an
    own board (UART, SPI bridge, runtime API, ...). The protocol of the FPGA is not needed here
    """

    @property
    @abstractmethod
    def is_active(self) -> bool:
        """Checking if the communication is open
        :return:    True if the communication is open, False otherwise
        """
        ...

    @abstractmethod
    def open(self) -> None:
        """Opening the communication to the device
        :return:    None
        """
        ...

    @abstractmethod
    def close(self) -> None:
        """Closing the communication to the device
        :return:    None
        """
        ...

    @abstractmethod
    def fpga_transfer_data(self, data: bytes) -> bytes:
        """Sending bytes to the device and receiving the answer
        :param data:    Bytes to send
        :return:        Received bytes (same number as sent)
        """
        ...

    def fpga_do_logic_reset(self) -> None:
        """Resetting the logic of the FPGA. Only needed for InterfaceRunner.do_reset(), so it is optional
        :return:    None
        :raises NotImplementedError:   If the board has no reset line
        """
        raise NotImplementedError(f"{type(self).__name__} cannot reset the FPGA")


def start_fpga(handler: Any) -> Any:
    """Powering an FPGA behind an MCU and starting it with the bitstream from its flash
    :param handler: DeviceAPI of the runtime, which is an InterfaceHandler with the functions for power and reset
    :return:        The handler itself, used for InterfaceRunner(handler=start_fpga(...))
    """
    handler.fpga_set_power_state(True)
    handler.fpga_do_program_reset()
    handler.fpga_do_logic_reset()
    sleep(2)
    return handler
