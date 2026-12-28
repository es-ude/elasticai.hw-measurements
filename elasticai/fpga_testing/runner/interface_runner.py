from collections.abc import Generator, Sequence
from contextlib import contextmanager
from time import monotonic, time_ns

from elasticai.fpga_testing.definitions import ConfigurationDUT, StatusDUT
from elasticai.fpga_testing.interface_handler import InterfaceHandler
from elasticai.fpga_testing.verilog_protocol import SLOT_WITHOUT_DUT, VerilogProtocol


class InterfaceRunner:
    _handler: InterfaceHandler
    _protocol: VerilogProtocol
    _num_delay_messages: int
    _buffer_size: int = 2
    _slot: int = 0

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
    def is_active(self) -> bool:
        """Checking if the communication is open
        :return:    True if the communication is open, False otherwise
        """
        return self._handler.is_active

    def open(self) -> None:
        """Opening the communication to the device
        :return:    None
        """
        self._handler.open()

    def close(self) -> None:
        """Closing the communication to the device
        :return:    None
        """
        self._handler.close()

    @contextmanager
    def _connected(self) -> Generator[None]:
        """Opening the communication for one access, if it is not open yet"""
        was_active = self.is_active
        if not was_active:
            self.open()
        try:
            yield
        finally:
            if not was_active:
                self.close()

    def get_dut_config(self, num_target: int) -> ConfigurationDUT:
        """Function for calling the header configuration of implemented device on target device
        :param num_target:  Number of target device
        :return:            All DUT information for setting the test conditions
        """
        request = self._protocol.header_request(num_target, self._num_delay_messages)
        with self._connected():
            answer = self._handler.fpga_transfer_data(request)
        self._slot = num_target
        return self._protocol.decode_header(answer, self._num_delay_messages)

    def get_dut_configs(self) -> dict[int | str, ConfigurationDUT]:
        """Loading the header information of each implemented test device (skeleton) on target device
        :returns:   Dict with the slot (from 0) and its ConfigurationDUT
        """
        with self._connected():
            num_duts = self.get_dut_config(0).num_duts
            return {slot: self.get_dut_config(slot) for slot in range(num_duts)}

    def do_reset(self) -> None:
        """Resetting the logic of the FPGA. Afterwards the first DUT is selected
        :return:    None
        :raises NotImplementedError:   If the board has no reset line (e.g. Arty A7 over UART)
        """
        self._handler.fpga_do_logic_reset()
        self._slot = 0

    def select_device_for_testing(self, num_dut: int) -> None:
        """Selecting the Device under Test (DUT) on target device
        :param num_dut: Number of DUT
        :return:        None
        """
        self._handler.fpga_transfer_data(self._protocol.select_dut(num_dut))
        self._slot = num_dut

    def start(self) -> None:
        """Starting one run of the selected DUT, ignored by the device as long as the DUT is busy
        :return:        None
        """
        self._handler.fpga_transfer_data(self._protocol.trigger())

    def stop(self) -> None:
        """Resetting only the selected DUT: it is deselected and selected again. Its inputs have to be written again before
        the next start. do_reset() resets the complete logic
        :return:        None
        """
        slot = self._slot
        self.select_device_for_testing(SLOT_WITHOUT_DUT)
        self.select_device_for_testing(slot)

    def get_status(self) -> StatusDUT:
        """Reading the status of the selected DUT
        :return:        Status with busy, done, overflow, MOD_RDY and number of results
        """
        answer = self._handler.fpga_transfer_data(self._protocol.status_request(self._num_delay_messages))
        return self._protocol.decode_status(answer, self._num_delay_messages)

    def wait_until_ready(self, timeout: float = 1.0) -> StatusDUT:
        """Waiting until the selected DUT is not busy anymore
        :param timeout:     Longest time in seconds
        :return:            Last status. is_done is False, if the run has no result (e.g. stopped or decimator)
        :raises TimeoutError:  If the DUT is still busy
        """
        end = monotonic() + timeout
        while (status := self.get_status()).is_busy:
            if monotonic() > end:
                raise TimeoutError(f"The DUT is still busy after {timeout} s")
        return status

    def write_data(
        self, values: Sequence[int], adr_start: int = 0, bitwidth: int = 0, is_signed: bool = False
    ) -> None:
        """Writing input values into the selected DUT
        :param values:      Values as they are expected by the DUT
        :param adr_start:   Address of the first value
        :param bitwidth:    Bitwidth of a value (0: the one of the data field), wider ones take several addresses
        :param is_signed:   True if the values are signed
        :return:            None
        """
        frames = self._protocol.write_values(values, adr_start, bitwidth, is_signed)
        for packet in self._split_into_packets(frames):
            self._handler.fpga_transfer_data(packet)

    def read_data(
        self, num_values: int, adr_start: int = 0, bitwidth: int = 0, is_signed: bool = False
    ) -> list[int]:
        """Reading output values of the selected DUT
        :param num_values:  Number of values
        :param adr_start:   Address of the first value
        :param bitwidth:    Bitwidth of a value (0: the one of the data field), wider ones take several addresses
        :param is_signed:   True if the values are signed
        :return:            List with the values
        """
        frames = self._protocol.read_values(num_values, adr_start, bitwidth)
        return self._transmit(frames, bitwidth, is_signed)[0]

    def run_inference(
        self,
        values: Sequence[int],
        num_outputs: int = 1,
        bitwidth: int = 0,
        is_signed: bool = False,
        timeout: float = 1.0,
    ) -> list[int]:
        """One complete run of the selected DUT: writing the inputs, starting, waiting and reading the outputs
        :param values:      Input values, written from address 0
        :param num_outputs: Number of output values
        :param bitwidth:    Bitwidth of the inputs and outputs, see write_data()
        :param is_signed:   True if the inputs and outputs are signed
        :param timeout:     Longest time in seconds
        :return:            List with the output values
        :raises TimeoutError:  If the DUT is still busy
        :raises RuntimeError:  If the run has no result
        """
        self.write_data(values, bitwidth=bitwidth, is_signed=is_signed)
        self.start()
        if not self.wait_until_ready(timeout).is_done:
            raise RuntimeError(f"The DUT in slot {self._slot} has no result")
        return self.read_data(num_outputs, bitwidth=bitwidth, is_signed=is_signed)

    def set_led_fpga(self, state: bool) -> None:
        """Setting the LED FPGA state
        :param state:   True if LED FPGA is on, False otherwise
        :return:        None
        """
        self._handler.fpga_transfer_data(self._protocol.set_led(state))

    def toggle_led_fpga(self) -> None:
        """Toggling the LED FPGA state
        :return:        None
        """
        self._handler.fpga_transfer_data(self._protocol.toggle_led())

    def _split_into_packets(self, data: bytes) -> list[bytes]:
        """Grouping the frames of a stream into the packets of one transmission
        :param data:    Bytes of all frames
        :return:        List with the packets
        """
        frames = self._protocol.split(data)
        return [
            b"".join(frames[i : i + self._buffer_size]) for i in range(0, len(frames), self._buffer_size)
        ]

    def _transmit(
        self, stream: bytes, bitwidth: int = 0, is_signed: bool = False
    ) -> tuple[list[int], int]:
        """Sending frames and receiving their answers
        :param stream:      Bytes of all frames
        :param bitwidth:    Bitwidth of a value (0: the one of the data field), see read_data()
        :param is_signed:   True if the data of the answers is signed
        :return:            Values of the answers and the duration of the transmission in ns
        """
        packets = self._split_into_packets(stream)
        start = time_ns()
        answer = b"".join(self._handler.fpga_transfer_data(packet) for packet in packets)
        duration = time_ns() - start
        # Empty frames for getting the delayed answers
        for _ in range(self._num_delay_messages):
            answer += self._handler.fpga_transfer_data(self._protocol.empty())
        answer = answer[self._num_delay_messages * self._protocol.num_bytes :]
        return self._protocol.decode_values(answer, bitwidth, is_signed), duration
