from abc import ABC, abstractmethod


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
    def transfer(self, data: bytes) -> bytes:
        """Sending bytes to the device and receiving the answer
        :param data:    Bytes to send
        :return:        Received bytes (same number as sent)
        """
        ...
