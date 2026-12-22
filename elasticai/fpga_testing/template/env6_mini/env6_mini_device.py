"""Running the on-device tests on the elasticAI.env6-mini (design of copy_design_env6mini_files) through its MCU.

It needs the package `api` of the runtime (folder `2_api` of rp2_runtime_example or elasticai.runtime.ENv6mini),
so run it in the environment of this folder:

    uv run python path/to/env6_mini_device.py

Requirements: the firmware is built with FPGA support and the bitstream of the design is in the flash of the FPGA.
The protocol of the FPGA is handled by the package. FlashFPGA of the runtime needs is_active and transfer().
"""

from time import sleep

from elasticai.fpga_testing import InterfaceRunner, run_embedded_test

# Have to match the design, copy_design writes them
BITWIDTH_ADR = 6
BITWIDTH_DATA = 16

# The firmware transfers one SPI frame of this size with each call
NUM_BYTES_FRAME = 3


class DeviceEnv6Mini(InterfaceRunner):
    def __init__(self, com_port: str = "AUTOCOM", num_delay_messages: int = 1) -> None:
        """Test device for run_embedded_test(), which creates it with the com_port of the experiment settings.
        Connecting to the MCU, powering the FPGA and starting it with the bitstream from its flash
        :param com_port:            Name of the COM port, AUTOCOM searches the device
        :param num_delay_messages:  Number of frames which the answer of the FPGA is delayed
        """
        num_bytes = (2 + BITWIDTH_ADR + BITWIDTH_DATA + 7) // 8
        if num_bytes != NUM_BYTES_FRAME:
            raise ValueError(
                f"The firmware transfers frames with {NUM_BYTES_FRAME} bytes, the design needs {num_bytes}"
            )
        from api import DeviceAPI, FlashFPGA  # package of the runtime #type: ignore

        DeviceAPI.has_fpga = True
        fpga = FlashFPGA(vendor="lattice", host="auto" if com_port == "AUTOCOM" else com_port)
        fpga.set_fpga_power_state(True)
        fpga.fpga_do_program_reset()
        fpga.fpga_do_logic_reset()
        sleep(2)
        # FlashFPGA offers is_active, open(), close() and transfer(), so it is the handler itself
        super().__init__(
            handler=fpga,
            num_delay_messages=num_delay_messages,
            bitwidth_adr=BITWIDTH_ADR,
            bitwidth_data=BITWIDTH_DATA,
        )


if __name__ == "__main__":
    run_embedded_test(device=DeviceEnv6Mini, show_plots=False)
