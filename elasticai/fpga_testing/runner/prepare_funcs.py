import numpy as np

from elasticai.fpga_testing.definitions import ProtocolRegisterID
from elasticai.fpga_testing.verilog_protocol import VerilogProtocol


class DataProcessor(VerilogProtocol):
    """Preparing the frame streams of the test cases"""

    def preparing_data_streaming_architecture(
        self, signal: np.ndarray, bit_position_start: int, is_signed: bool = False
    ) -> bytes:
        """Preparing the data stream to FPGA by converting the numpy input (1:1)"""
        data = bytes()
        for val in signal:
            data += self._frame(
                cmd=ProtocolRegisterID.Write, adr=0, data=val * bit_position_start, is_signed=is_signed
            )
            data += self._frame(cmd=ProtocolRegisterID.Control, adr=1, data=0, is_signed=False)
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        return data

    def preparing_data_calling_architecture(self, num_repeat: int) -> bytes:
        """Preparing the data stream to FPGA by converting the numpy input (1:1)"""
        data = bytes()
        data += self._frame(cmd=ProtocolRegisterID.Write, adr=0, data=1, is_signed=False)
        for val in range(num_repeat):
            data += self._frame(cmd=ProtocolRegisterID.Control, adr=1, data=1, is_signed=False)
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        return data

    def preparing_data_memory_write_architecture(
        self, signal: np.ndarray, adr_start: int, bit_position_start: int, is_signed: bool = False
    ) -> bytes:
        """Preparing the data stream to FPGA by converting the numpy input (1:1)"""
        data = bytes()
        for ite, val in enumerate(signal):
            data += self._frame(
                cmd=ProtocolRegisterID.Write,
                adr=adr_start + ite,
                data=val * bit_position_start,
                is_signed=is_signed,
            )
        return data

    def preparing_data_memory_read_architecture(
        self, signal: np.ndarray, adr_start: int, bit_position_start: int, is_signed: bool = False
    ) -> bytes:
        """Preparing the data stream to FPGA by converting the numpy input (1:1)"""
        data = bytes()
        for ite, val in enumerate(signal):
            data += self._frame(
                cmd=ProtocolRegisterID.Read,
                adr=adr_start + ite,
                data=val * bit_position_start,
                is_signed=is_signed,
            )
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        return data

    def preparing_data_arithmetic_architecture(
        self, signal: list, bit_position_start: int, is_signed: bool = False
    ) -> bytes:
        """Preparing the data stream to FPGA by converting the numpy input"""
        # --- Data Input
        data = bytes()
        for packet in signal:
            for idx, val in enumerate(packet):
                data += self._frame(
                    cmd=ProtocolRegisterID.Write,
                    adr=idx,
                    data=val * bit_position_start,
                    is_signed=is_signed,
                )
            data += self._frame(cmd=ProtocolRegisterID.Control, adr=1, data=0, is_signed=False)
        data += self._frame(cmd=ProtocolRegisterID.Control, adr=0, data=0, is_signed=False)
        return data
