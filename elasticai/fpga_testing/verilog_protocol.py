from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from math import ceil

from elasticai.fpga_testing.definitions import ConfigurationDUT, ProtocolRegisterID, StatusDUT

BITWIDTH_CMD = 2
BITWIDTH_HEADER = 128
# Status and number of results, behind the header
BITWIDTH_STATUS = 32


class _ControlAddress(IntEnum):
    """Addresses of the control register (see the middleware in Verilog)"""

    IDLE = 0
    TRIGGER = 1
    SELECT_DUT = 2
    LED_SET = 4
    LED_TOGGLE = 8
    STOP = 16


@dataclass(frozen=True)
class VerilogProtocol:
    """Protocol of the test environment on the FPGA with the data frames {CMD, ADR, DATA}. It only creates and
    reads bytes, the transmission is done by an InterfaceHandler. If the bits do not fill complete bytes, the frame is
    padded with zeros in front of CMD (the middleware in Verilog counts the fields from the LSB)
    :param bitwidth_data:  Number of bits of the data field (BITWIDTH_DATA in Verilog)
    :param bitwidth_adr:   Number of bits of the address field (BITWIDTH_ADR in Verilog)
    """

    bitwidth_data: int = 16
    bitwidth_adr: int = 6

    def __post_init__(self) -> None:
        """Checking the bitwidths
        :raises ValueError:  If a bitwidth is smaller than one
        """
        if self.bitwidth_data < 1 or self.bitwidth_adr < 1:
            raise ValueError("Bitwidth of data and address must be greater than zero")

    @property
    def num_bytes(self) -> int:
        """Number of bytes of one frame
        :return:            Bits of CMD, ADR and DATA, rounded up to complete bytes
        """
        return ceil((BITWIDTH_CMD + self.bitwidth_adr + self.bitwidth_data) / 8)

    def _frame(self, cmd: int, adr: int, data: int, is_signed: bool = False) -> bytes:
        """Building one frame
        :param cmd:         Register (ProtocolRegisterID)
        :param adr:         Address
        :param data:        Data value
        :param is_signed:   True if data is signed (stored as two's complement)
        :return:            Bytes of the frame (big endian)
        :raises OverflowError:  If cmd, adr or data do not fit into their field
        """
        cmd, adr, data = int(cmd), int(adr), int(data)
        if not 0 <= cmd < 2**BITWIDTH_CMD:
            raise OverflowError(f"Command {cmd} is out of range")
        if not 0 <= adr < 2**self.bitwidth_adr:
            raise OverflowError(f"Address {adr} does not fit into {self.bitwidth_adr} bits")
        lower = -(2 ** (self.bitwidth_data - 1)) if is_signed else 0
        upper = 2 ** (self.bitwidth_data - 1) if is_signed else 2**self.bitwidth_data
        if not lower <= data < upper:
            raise OverflowError(f"Data {data} does not fit into {self.bitwidth_data} bits")
        value = cmd << (self.bitwidth_adr + self.bitwidth_data)
        value |= adr << self.bitwidth_data
        value |= data & (2**self.bitwidth_data - 1)
        return value.to_bytes(self.num_bytes, "big")

    def parse(self, frame: bytes, is_signed: bool = False) -> int:
        """Extracting the data field of one frame
        :param frame:       Bytes of one frame
        :param is_signed:   True if the data is signed (two's complement)
        :return:            Value of the data field
        """
        value = int.from_bytes(frame, "big") & (2**self.bitwidth_data - 1)
        if is_signed and value >= 2 ** (self.bitwidth_data - 1):
            value -= 2**self.bitwidth_data
        return value

    def split(self, data: bytes) -> list[bytes]:
        """Splitting a byte array into single frames
        :param data:        Bytes of several frames
        :return:            List with the bytes of each frame (the last one is shorter, if bytes are missing)
        """
        return [data[i : i + self.num_bytes] for i in range(0, len(data), self.num_bytes)]

    def control(self, adr: int, data: int = 0) -> bytes:
        """Frame for writing into the control register
        :param adr:         Address of the control register
        :param data:        Data value
        :return:            Bytes of the frame
        """
        return self._frame(ProtocolRegisterID.Control, adr, data)

    def write(self, adr: int, data: int, is_signed: bool = False) -> bytes:
        """Frame for writing data into the DUT
        :param adr:         Address inside the DUT
        :param data:        Data value
        :param is_signed:   True if data is signed
        :return:            Bytes of the frame
        """
        return self._frame(ProtocolRegisterID.Write, adr, data, is_signed)

    def read(self, adr: int) -> bytes:
        """Frame for reading data from the DUT
        :param adr:         Address inside the DUT
        :return:            Bytes of the frame
        """
        return self._frame(ProtocolRegisterID.Read, adr, 0)

    def header(self, adr: int) -> bytes:
        """Frame for reading one word of the header of the selected DUT
        :param adr:         Number of the word (0 is the lowest one)
        :return:            Bytes of the frame
        """
        return self._frame(ProtocolRegisterID.Header, adr, 0)

    def empty(self) -> bytes:
        """Frame without any effect on the device (e.g. for getting the delayed answers)
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.IDLE)

    def trigger(self) -> bytes:
        """Frame for triggering one processing step of the DUT
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.TRIGGER)

    def stop(self) -> bytes:
        """Frame for stopping the DUT, which resets it
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.STOP)

    def select_dut(self, num_dut: int) -> bytes:
        """Frame for selecting the Device under Test
        :param num_dut:     Number of the DUT
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.SELECT_DUT, num_dut << 1)

    def set_led(self, state: bool) -> bytes:
        """Frame for switching the LED of the FPGA
        :param state:       True if the LED is on
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.LED_SET, int(state))

    def toggle_led(self) -> bytes:
        """Frame for toggling the LED of the FPGA
        :return:            Bytes of the frame
        """
        return self.control(_ControlAddress.LED_TOGGLE)

    def header_request(self, num_dut: int, num_delay: int = 1) -> bytes:
        """Frames for selecting a DUT and reading its complete header
        :param num_dut:     Number of the DUT
        :param num_delay:   Number of frames which the answer of the device is delayed
        :return:            Bytes of all frames
        :raises ValueError:  If the data bitwidth does not divide the header bitwidth
        """
        if BITWIDTH_HEADER % self.bitwidth_data:
            raise ValueError(f"Reading the header needs a data bitwidth which divides {BITWIDTH_HEADER}")
        num_words = BITWIDTH_HEADER // self.bitwidth_data
        frames = [self.select_dut(num_dut)]
        frames += [self.header(adr) for adr in reversed(range(num_words))]
        frames += [self.header(0)] * num_delay
        return b"".join(frames)

    def decode_header(self, answer: bytes, num_delay: int = 1) -> ConfigurationDUT:
        """Extracting the header of a DUT from the answer to header_request()
        :param answer:      Bytes received from the device
        :param num_delay:   Number of frames which the answer of the device is delayed
        :return:            All DUT information for setting the test conditions
        """
        start = 1 + num_delay  # Skipping the delayed frames and the answer of the selection
        value = 0
        for frame in self.split(answer)[start : start + BITWIDTH_HEADER // self.bitwidth_data]:
            value = (value << self.bitwidth_data) | self.parse(frame)  # High word first
        return ConfigurationDUT(
            num_duts=(value >> 38) & 0x3F,
            dut_type=(value >> 34) & 0x0F,
            num_inputs=(value >> 22) & 0xFFF,
            num_outputs=(value >> 10) & 0xFFF,
            bitwidth_input=(value >> 5) & 0x1F,
            bitwidth_output=value & 0x1F,
            dut_id=value >> 64,
            clock_cycles=(value >> 44) & 0xFFFFF,
        )

    def status_request(self, num_delay: int = 1) -> bytes:
        """Frames for reading the status of the selected DUT
        :param num_delay:   Number of frames which the answer of the device is delayed
        :return:            Bytes of all frames
        :raises ValueError:  If the data bitwidth does not divide the bitwidth of the status
        """
        if BITWIDTH_STATUS % self.bitwidth_data:
            raise ValueError(f"Reading the status needs a data bitwidth which divides {BITWIDTH_STATUS}")
        # Status first: if the DUT is not busy there, the number of results behind it contains the last run
        start = BITWIDTH_HEADER // self.bitwidth_data
        stop = start + BITWIDTH_STATUS // self.bitwidth_data
        frames = [self.header(adr) for adr in range(start, stop)]
        return b"".join(frames) + self.empty() * num_delay

    def decode_status(self, answer: bytes, num_delay: int = 1) -> StatusDUT:
        """Extracting the status from the answer to status_request()
        :param answer:      Bytes received from the device
        :param num_delay:   Number of frames which the answer of the device is delayed
        :return:            Status of the selected DUT
        """
        value = 0
        for idx, frame in enumerate(self.split(answer)[num_delay:]):
            value |= self.parse(frame) << (idx * self.bitwidth_data)  # Low word first
        return StatusDUT(
            is_busy=bool(value & 1),
            is_done=bool(value & 2),
            is_overflow=bool(value & 4),
            is_mod_ready=bool(value & 8),
            num_results=value >> 16,
        )

    def get_data_scaling_value(self, bitwidth_data: int) -> int:
        """Factor for placing data with less bits at the top of the data field
        :param bitwidth_data:   Number of bits of the data
        :return:                Scaling factor
        """
        if not 0 < bitwidth_data <= self.bitwidth_data:
            raise ValueError(f"Bitwidth value {bitwidth_data} is out of range")
        return 2 ** (self.bitwidth_data - bitwidth_data)

    def write_values(
        self, values: Sequence[int], adr_start: int = 0, bitwidth: int = 0, is_signed: bool = False
    ) -> bytes:
        """Frames for writing values into the DUT. A value which is wider than the data field takes several addresses,
        the lowest word first
        :param values:      Values, value i starts at the address adr_start + i * (words per value)
        :param adr_start:   Address of the first value
        :param bitwidth:    Bitwidth of a value (0: the one of the data field)
        :param is_signed:   True if the values are signed
        :return:            Bytes of all frames
        """
        words = self.words_per_value(bitwidth)
        bits = bitwidth or self.bitwidth_data
        lower, upper = (-(2 ** (bits - 1)), 2 ** (bits - 1)) if is_signed else (0, 2**bits)
        frames = []
        for idx, value in enumerate(int(value) for value in values):
            if not lower <= value < upper:
                raise OverflowError(f"Value {value} does not fit into {bits} bits")
            for word in range(words):
                data = (value >> (word * self.bitwidth_data)) & (2**self.bitwidth_data - 1)
                frames.append(self.write(adr_start + idx * words + word, data))
        return b"".join(frames)

    def read_values(self, num_values: int, adr_start: int = 0, bitwidth: int = 0) -> bytes:
        """Frames for reading values from the DUT, see write_values() for the order of the words
        :param num_values:  Number of values
        :param adr_start:   Address of the first value
        :param bitwidth:    Bitwidth of a value (0: the one of the data field)
        :return:            Bytes of all frames
        """
        num_words = num_values * self.words_per_value(bitwidth)
        return b"".join(self.read(adr_start + word) for word in range(num_words))

    def decode_values(self, answer: bytes, bitwidth: int = 0, is_signed: bool = False) -> list[int]:
        """Values from the answer to read_values()
        :param answer:      Received bytes without the delayed frames
        :param bitwidth:    Bitwidth of a value (0: the one of the data field)
        :param is_signed:   True if the values are signed (extended by the DUT to complete words)
        :return:            List with the values
        """
        words = self.words_per_value(bitwidth)
        data = [self.parse(frame) for frame in self.split(answer)]
        total = words * self.bitwidth_data
        values = []
        for idx in range(0, len(data), words):
            value = sum(
                word << (k * self.bitwidth_data) for k, word in enumerate(data[idx : idx + words])
            )
            values.append(value - 2**total if is_signed and value >> (total - 1) else value)
        return values

    def words_per_value(self, bitwidth: int = 0) -> int:
        """Number of addresses of one value
        :param bitwidth:    Bitwidth of the value (0: the one of the data field)
        :return:            Number of words
        """
        return max(1, ceil(bitwidth / self.bitwidth_data))
