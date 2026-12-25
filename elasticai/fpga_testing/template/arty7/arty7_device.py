"""Running the on-device tests on the Digilent Arty A7 (design of copy_design_files) over its serial port.

    uv run python arty7_device.py

The bitstream has to be loaded into the FPGA before. The protocol of the FPGA is handled by the package.
"""

import serial
from serial.tools import list_ports

from elasticai.fpga_testing import InterfaceHandler, InterfaceRunner, run_embedded_test


class _HandlerUSB(InterfaceHandler):
    """Transmission over a serial port"""

    def __init__(self, com_port: str = "auto", baudrate: int = 115200) -> None:
        """Preparing the serial port (it is opened with open())
        :param com_port:    Name of the COM port, "auto" takes the first available one
        :param baudrate:    Baud rate of the device
        """
        if com_port.lower() == "auto":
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

    def fpga_transfer_data(self, data: bytes) -> bytes:
        self._serial.reset_input_buffer()  # Without leftovers of a disturbed transmission
        self._serial.write(data)
        return self._serial.read(len(data))


class DeviceArty7(InterfaceRunner):
    def __init__(self, host: str = "auto") -> None:
        """Test device for run_embedded_test(), which creates it with the host of the experiment settings
        :param host:                Name of the host
        """
        bitwidth_adr: int = 6
        bitwidth_data: int = 16

        super().__init__(
            handler=_HandlerUSB(com_port=host),
            num_delay_messages=1,
            bitwidth_adr=bitwidth_adr,
            bitwidth_data=bitwidth_data,
        )


if __name__ == "__main__":
    run_embedded_test(device=DeviceArty7, show_plots=False)
