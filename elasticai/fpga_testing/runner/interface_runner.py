from collections.abc import Generator
from contextlib import contextmanager

from elasticai.fpga_testing.definitions import ConfigurationDUT
from elasticai.fpga_testing.interface_handler import InterfaceHandler
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol


class InterfaceRunner:
    _handler: InterfaceHandler
    _protocol: VerilogProtocol
    _num_delay_messages: int
    _buffer_size: int = 2

    def __init__(
        self,
        handler: InterfaceHandler,
        num_delay_messages: int = 1,
        bitwidth_data: int = 16,
        bitwidth_adr: int = 6,
    ) -> None:
        """Class to access the FPGA system for testing different digital accelerators. It connects the protocol
        of the FPGA (VerilogProtocol) with the transmission of the board (InterfaceHandler)
        :param handler:             Object for sending and receiving bytes
        :param num_delay_messages:  Number of frames which the answer of the device is delayed
        :param bitwidth_data:       Number of bits of the data field of a frame
        :param bitwidth_adr:        Number of bits of the address field of a frame
        :returns:                   None
        """
        self._handler = handler
        self._num_delay_messages = num_delay_messages
        self._protocol = VerilogProtocol(bitwidth_data=bitwidth_data, bitwidth_adr=bitwidth_adr)

    @property
    def protocol(self) -> VerilogProtocol:
        """Protocol with the bitwidths of this device"""
        return self._protocol

    @property
    def is_active(self) -> bool:
        """Checking if the communication is open
        :return:    True if the communication is open, False otherwise
        """
        return self._handler.is_active

    def open_serial(self) -> None:
        """Opening the communication to the device
        :return:    None
        """
        self._handler.open()

    def close_serial(self) -> None:
        """Closing the communication to the device
        :return:    None
        """
        self._handler.close()

    @contextmanager
    def _connected(self) -> Generator[None]:
        """Opening the communication for one access, if it is not open yet"""
        was_active = self.is_active
        if not was_active:
            self.open_serial()
        try:
            yield
        finally:
            if not was_active:
                self.close_serial()

    def get_data_scaling_value(self, bitwidth_data: int) -> int:
        """Factor for placing data with less bits at the top of the data field
        :param bitwidth_data:   Number of bits of the data
        :return:                Scaling factor
        """
        if not 0 < bitwidth_data <= self._protocol.bitwidth_data:
            raise ValueError(f"Bitwidth value {bitwidth_data} is out of range")
        return 2 ** (self._protocol.bitwidth_data - bitwidth_data)

    def get_dut_config(self, num_target: int) -> ConfigurationDUT:
        """Function for calling the header configuration of implemented device on target device
        :param num_target:  Number of target device
        :return:            All DUT information for setting the test conditions
        """
        request = self._protocol.header_request(num_target, self._num_delay_messages)
        with self._connected():
            answer = self._handler.transfer(request)
        return self._protocol.decode_header(answer, self._num_delay_messages)

    def get_dut_configs(self) -> dict[int | str, ConfigurationDUT]:
        """Loading the header information of each implemented test device (skeleton) on target device
        :returns:   Dict with the slot (1 to number of DUTs, slot 0 is empty) and its ConfigurationDUT
        """
        with self._connected():
            num_duts = self.get_dut_config(0).num_duts
            return {slot: self.get_dut_config(slot) for slot in range(1, num_duts + 1)}

    def do_reset(self) -> None:
        """Resetting actual definitions on the device (depends on the runtime API)
        :return:    None
        """

    def select_device_for_testing(self, num_dut: int) -> None:
        """Selecting the Device under Test (DUT) on target device
        :param num_dut: Number of DUT
        :return:        None
        """
        self._handler.transfer(self._protocol.select_dut(num_dut))

    def set_led_mcu(self, state: bool) -> None:
        """Setting the LED MCU state (depends on the runtime API)
        :param state:   True if LED MCU is on, False otherwise
        :return:        None
        """

    def set_led_fpga(self, state: bool) -> None:
        """Setting the LED FPGA state
        :param state:   True if LED FPGA is on, False otherwise
        :return:        None
        """
        self._handler.transfer(self._protocol.set_led(state))

    def toggle_led_fpga(self) -> None:
        """Toggling the LED FPGA state
        :return:        None
        """
        self._handler.transfer(self._protocol.toggle_led())

    @property
    def get_slicing_position(self) -> int:
        """Returning the slicing position to start extracting information
        :return:     Integer with number of delay messages to get right answer
        """
        return self._num_delay_messages

    def slice_data_for_transmission(self, data: bytes) -> list[bytes]:
        """Preparing the all byte messages with grouped RX/TX packages for transmission
        :param data:    Byte array to slice
        :return:        List of byte array to send
        """
        frames = self._protocol.split(data)
        return [
            b"".join(frames[i : i + self._buffer_size]) for i in range(0, len(frames), self._buffer_size)
        ]

    def slice_data_from_transmission(self, data: bytes, is_signed: bool) -> list[int]:
        """Post-processing the returned bytes from deviced to listed integers
        :param data:        Byte array from device
        :param is_signed:   True if data is signed, False otherwise
        :return:            List of integers with data content from device
        """
        frames = self._protocol.split(data)[self._num_delay_messages :]
        return [self._protocol.parse(frame, is_signed) for frame in frames]

    def do_inference(self, data: bytes) -> bytes:
        """Doing the inference from Computer to FPGA with sending data frame
        :param data:    Data with bytes to send
        :return:        Bytes with data from board
        """
        return self._handler.transfer(data)

    def do_inference_empty(self, num_cycles: int) -> bytes:
        """Doing N cycles for empty inference from Computer to FPGA just to get last samples from experiment
        :param num_cycles:  Number of cycles to run
        :return:            Bytes with data from board
        """
        return b"".join(self._handler.transfer(self._protocol.empty()) for _ in range(num_cycles))
