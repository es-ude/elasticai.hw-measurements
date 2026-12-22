"""Running the on-device tests on an own board (here: Arty A7 with UART). Two things are needed:

1. HandlerUSB:  Sending and receiving bytes. Replace it with the interface of your board.
2. DeviceArty7: Connecting the handler with InterfaceRunner and setting the delay of the answers.

The protocol of the FPGA is handled by the package, you do not have to implement it.
"""

import serial
from serial.tools import list_ports

from elasticai.fpga_testing import InterfaceHandler, InterfaceRunner, run_embedded_test


class HandlerUSB(InterfaceHandler):
    """Transmission over a serial port"""

    def __init__(self, com_port: str = "AUTOCOM", baudrate: int = 115200) -> None:
        """Preparing the serial port (it is opened with open())
        :param com_port:    Name of the COM port, AUTOCOM takes the first available one
        :param baudrate:    Baud rate of the device
        """
        if com_port == "AUTOCOM":
            ports = list_ports.comports()
            if not ports:
                raise ConnectionError("No COM port found")
            com_port = ports[0].device
        self._serial = serial.Serial(baudrate=baudrate, timeout=1, inter_byte_timeout=0.1)
        self._serial.port = com_port

    @property
    def is_active(self) -> bool:
        return self._serial.is_open

    def open(self) -> None:
        if self._serial.is_open:
            self._serial.close()
        self._serial.open()
        self._serial.reset_input_buffer()

    def close(self) -> None:
        self._serial.close()

    def transfer(self, data: bytes) -> bytes:
        self._serial.write(data)
        return self._serial.read(len(data))


class DeviceArty7(InterfaceRunner):
    def __init__(self, com_port: str = "AUTOCOM", num_delay_messages: int = 1) -> None:
        """Test device for run_embedded_test(), which creates it with the com_port of the experiment settings
        :param com_port:            Name of the COM port
        :param num_delay_messages:  Number of frames which the answer of the FPGA is delayed
        """
        super().__init__(
            handler=HandlerUSB(com_port),
            num_delay_messages=num_delay_messages,
            bitwidth_adr=6,
            bitwidth_data=16
        )


if __name__ == "__main__":
    run_embedded_test(device=DeviceArty7, show_plots=False)
