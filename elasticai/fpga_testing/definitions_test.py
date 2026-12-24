import pytest

from .definitions import ConfigurationDUT, ConfigurationID


def test_configuration_dut() -> None:
    dut = ConfigurationDUT(
        bitwidth_input=12,
        bitwidth_output=12,
        dut_type=ConfigurationID.Echo,
        num_duts=2,
        num_inputs=1,
        num_outputs=1,
    )
    rslt = dut.get_dut_name
    assert rslt == "Echo"


@pytest.mark.parametrize(
    "dut_type, name",
    [
        (4, "MULT"),
        (7, "NeuralNetworks"),
        (8, "Preprocessor"),
        (9, "MAC"),
        (12, "UNKNOWN"),
        (15, "UNKNOWN"),
    ],
)
def test_name_of_the_dut_type(dut_type: int, name: str) -> None:
    assert ConfigurationID(dut_type).name == name
