from logging import getLogger
from platform import system

import pyvisa
from serial.tools import list_ports

logger = getLogger(__name__)


def get_resource_manager() -> pyvisa.ResourceManager:
    """VISA library for scanning the devices, without an installed one it is the Python backend (only COM ports).
    pyvisa shares it with all drivers, so do not close it: this also closes the devices which are already open"""
    try:
        return pyvisa.ResourceManager("/usr/lib/librsvisa.so@ivi" if system() == "Linux" else "")
    except (OSError, ValueError):
        return pyvisa.ResourceManager("@py")


def find_usb_devices(usb_vid: int, usb_pid: int) -> list[str]:
    """Searching all connected devices with this USB ID, as USB device (TMC) and as virtual COM port
    :param usb_vid:     Vendor ID of the device
    :param usb_pid:     Product ID of the device
    :return:            List with the VISA resource names of the devices
    """
    rm = get_resource_manager()
    usb_names = rm.list_resources("USB?*INSTR")
    # USB<board>::<vendor>::<product>::<serial number>::INSTR, the IDs are hexadecimal or decimal
    devices = [
        name
        for name in usb_names
        if [int(value, 0) for value in name.split("::")[1:3]] == [usb_vid, usb_pid]
    ]
    # The VISA name of a COM port does not contain the USB ID
    ports = list_ports.comports()
    devices += [
        f"ASRL{port.device.removeprefix('COM')}::INSTR"
        for port in ports
        if (port.vid, port.pid) == (usb_vid, usb_pid)
    ]
    if not devices:
        available = [*usb_names, *(f"{port.device} ({port.usb_info()})" for port in ports)]
        raise ConnectionError(
            f"No device with the USB ID {usb_vid:04X}:{usb_pid:04X} found. Available devices: {available}"
        )
    logger.debug(f"Found {len(devices)} devices: {devices}")
    return devices


def scan_instruments(driver=None) -> list:
    """Scanning the VISA bus for instruments
    :param driver:    Driver implementing scan_com_name()
    :return:    List of all detected instruments
    """

    if driver is None:
        rm = get_resource_manager()
        logger.debug(f"\nUsing VISA driver: {rm}")
        obj_inst = rm.list_resources()
    else:
        obj_inst = driver.scan_com_name()

    if not len(obj_inst):
        raise ConnectionError("No instruments found!")

    logger.debug("Available devices")
    logger.debug("--------------------------------------")
    for idx, inst_name in enumerate(obj_inst):
        logger.debug(f"{idx}: {inst_name}")
    return obj_inst
