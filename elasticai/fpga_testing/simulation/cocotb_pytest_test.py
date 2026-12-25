from pathlib import Path

import pytest

from .cocotb_pytest import CocotbTestFixture


@pytest.mark.parametrize("srcs", [("a.v",), ("a.v", Path("b.v")), (["a.v", "b.v"],)])
def test_set_srcs_takes_files_and_lists(srcs: tuple) -> None:
    files = srcs[0] if isinstance(srcs[0], list) else srcs
    fixture = CocotbTestFixture(test_set_srcs_takes_files_and_lists).add_srcs("old.v").set_srcs(*srcs)
    assert fixture._srcs == [str(file) for file in files]
