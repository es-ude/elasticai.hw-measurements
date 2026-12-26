"""Common part of the system tests with a real device, each device has its own file <device>_test.py"""

from collections.abc import Iterator
from typing import Any

import pytest
import pyvisa

from elasticai.hw_measurements.driver.scan_instruments import get_resource_manager

HARDWARE_MISSING = -241  # SCPI error of a function whose option is not installed


class DriverSystemTest:
    """Tests of the connection, which are the same for all drivers. The class of a device adds its own ones.

    No test switches on an output or writes a file. The device is reset before and after the tests of its functions, and
    its error queue has to be empty after each of them. So a rejected command is found, even if the driver returns nothing.
    """

    driver_class: type
    pytestmark = pytest.mark.hardware

    def create_driver(self, device_id: str) -> Any:
        """Creating the driver, a device with several models can use the ID"""
        return self.driver_class()

    @pytest.fixture(scope="class")
    def target(self) -> tuple[str, str]:
        """Resource name and ID of the connected device, the tests are skipped if there is none"""
        driver = self.driver_class()
        try:
            names = driver.scan_com_name()
        except ConnectionError as error:
            pytest.skip(str(error))

        found = {}
        for name in names:
            try:
                with get_resource_manager().open_resource(name) as resource:
                    found[name] = resource.query("*IDN?").strip("\0\r\n ")  # type: ignore
            except (pyvisa.Error, OSError, ValueError) as error:
                pytest.fail(f"{name} is connected, but does not answer: {error}")
            # Some devices have the same USB ID (NGU and MXO)
            if driver._device_name_chck in found[name]:
                return name, found[name]
        pytest.skip(f"Only other devices with the same USB ID found: {found}")

    @pytest.fixture(scope="class")
    def opened_device(self, target: tuple[str, str]) -> Iterator[Any]:
        driver = self.create_driver(device_id=target[1])
        driver.serial_open()
        driver.SerialDevice.timeout = 10_000
        driver.do_reset()
        yield driver
        driver.do_reset()
        driver.serial_close()

    @pytest.fixture
    def device(self, opened_device: Any) -> Iterator[Any]:
        """Open device, whose error queue is checked after the test"""
        opened_device.SerialDevice.write("*CLS")
        yield opened_device
        errors = self.read_errors(opened_device)
        if any(error.startswith(str(HARDWARE_MISSING)) for error in errors):
            pytest.skip(f"Option is not installed: {errors}")
        assert not errors, "Device has rejected a command"

    @staticmethod
    def query(device: Any, command: str) -> str:
        """Reading a setting directly from the device, if the driver has no function for it"""
        return device.SerialDevice.query(command).strip("\0\r\n ")

    def read_errors(self, device: Any) -> list[str]:
        errors = []
        while int((error := self.query(device, "SYST:ERR?")).split(",")[0]) != 0 and len(errors) < 20:
            errors.append(error)
        return errors

    def _check_connection(self, driver: Any) -> None:
        try:
            assert driver.SerialActive
            assert driver._device_name_chck in driver.get_id()
        finally:
            driver.serial_close()
        assert not driver.SerialActive

    def test_open_known_target(self, target: tuple[str, str]) -> None:
        driver = self.create_driver(device_id=target[1])
        driver.serial_open_known_target(target[0])
        self._check_connection(driver)

    def test_open_with_search(self, target: tuple[str, str]) -> None:
        driver = self.create_driver(device_id=target[1])
        driver.serial_open()
        self._check_connection(driver)
