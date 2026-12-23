"""Running the on-device tests on the elasticAI.env6-mini (design of copy_design_env6mini_files) through its MCU.

It needs the package `api` of the runtime (folder `2_api` of rp2_runtime_example or elasticai.runtime.ENv6mini),
so run it in the environment of this folder:

    uv run python path/to/env6_mini_device.py

Requirements: the firmware is built with FPGA support, DeviceAPI of the runtime declares the FPGA (_has_fpga = True) and
the bitstream of the design is in the flash of the FPGA (written with FlashFPGA of the runtime).
The protocol of the FPGA is handled by the package. DeviceAPI of the runtime needs is_active and transfer().
"""

from time import sleep

from elasticai.fpga_testing import InterfaceRunner, run_embedded_test


class DeviceEnv6Mini(InterfaceRunner):
    def __init__(self, host: str = "auto") -> None:
        """Test device for run_embedded_test(), which creates it with the host of the experiment settings.
        Connecting to the MCU, powering the FPGA and starting it with the bitstream from its flash
        :param host:                Name of the host, "auto" searches the device
        """
        bitwidth_adr: int = 6
        bitwidth_data: int = 16

        # package of the runtime
        from api import DeviceAPI  # type: ignore

        fpga = DeviceAPI(host=host, timeout=1.0)
        fpga.set_fpga_power_state(True)
        fpga.fpga_do_program_reset()
        fpga.fpga_do_logic_reset()
        sleep(2)
        super().__init__(
            handler=fpga,
            num_delay_messages=1,
            bitwidth_adr=bitwidth_adr,
            bitwidth_data=bitwidth_data,
        )


if __name__ == "__main__":
    run_embedded_test(device=DeviceEnv6Mini, show_plots=False)
