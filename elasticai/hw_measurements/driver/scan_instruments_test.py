from importlib import import_module
from types import SimpleNamespace

import pytest

from elasticai.hw_measurements.driver import DriverDMM6500, DriverHMP40X0, DriverMXO4X, DriverNGUX01

# The function scan_instruments of the package has the same name as its module
scan = import_module("elasticai.hw_measurements.driver.scan_instruments")

USB_NAMES = ("USB0::0x0AAD::0x0197::101215::INSTR", "USB0::1510::25856::04622454::0::INSTR")


@pytest.fixture(autouse=True)
def devices(monkeypatch) -> None:
    """NGU (or MXO) and DMM as USB device, HMP and a device without USB ID as COM port"""
    # Without close(): it would also close the open devices of the other drivers
    rm = SimpleNamespace(list_resources=lambda query: USB_NAMES)
    ports = [
        SimpleNamespace(device="COM7", vid=0x0403, pid=0xED72, usb_info=lambda: "HMP"),
        SimpleNamespace(device="/dev/ttyUSB0", vid=0x0403, pid=0xED72, usb_info=lambda: "HMP"),
        SimpleNamespace(device="COM1", vid=None, pid=None, usb_info=lambda: "n/a"),
    ]
    monkeypatch.setattr(scan, "get_resource_manager", lambda: rm)
    monkeypatch.setattr(scan.list_ports, "comports", lambda: ports)


@pytest.mark.parametrize(
    "driver, names",
    [
        (DriverNGUX01, [USB_NAMES[0]]),
        (DriverMXO4X, [USB_NAMES[0]]),
        (DriverDMM6500, [USB_NAMES[1]]),
        (DriverHMP40X0, ["ASRL7::INSTR", "ASRL/dev/ttyUSB0::INSTR"]),
    ],
)
def test_devices_are_found(driver, names: list[str]) -> None:
    assert scan.scan_instruments(driver()) == names


def test_device_is_not_connected() -> None:
    with pytest.raises(ConnectionError, match="1234:0001.*COM1"):
        scan.find_usb_devices(0x1234, 0x0001)
