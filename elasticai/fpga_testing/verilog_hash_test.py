from pathlib import Path

import pytest

from .verilog_hash import calculate_verilog_hash

MODULE = """module A#(
    parameter integer WIDTH = 8
)(
    input wire CLK,
    output wire [WIDTH-1:0] Q
);
    assign Q = {WIDTH{1'b0}};
endmodule
"""


def write(folder: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return folder


def test_hash_is_an_unsigned_64_bit_number(tmp_path: Path) -> None:
    value = calculate_verilog_hash(write(tmp_path, {"a.v": MODULE}))
    assert isinstance(value, int)
    assert 0 <= value < 2**64


def test_hash_is_the_same_for_the_same_files_in_another_folder(tmp_path: Path) -> None:
    first = write(tmp_path / "first", {"a.v": MODULE})
    second = write(tmp_path / "second", {"a.v": MODULE})
    assert calculate_verilog_hash(first) == calculate_verilog_hash(second)


def test_line_and_block_comments_do_not_change_the_hash(tmp_path: Path) -> None:
    commented = (
        "// Copied on: 12/06/2026, 11:24:00\n"
        "/* header\n   over several lines */\n"
        + MODULE.replace("endmodule", "// end\nendmodule /* done */")
        .replace("input wire CLK,", "input wire CLK, // clock")
        .replace("assign", "/* drive */ assign")
    )
    plain = write(tmp_path / "plain", {"a.v": MODULE})
    other = write(tmp_path / "other", {"a.v": commented})
    assert calculate_verilog_hash(plain) == calculate_verilog_hash(other)


def test_white_space_does_not_change_the_hash(tmp_path: Path) -> None:
    spaced = MODULE.replace("    ", "\t\t").replace("\n", "\n\n").replace(" ", "   ")
    plain = write(tmp_path / "plain", {"a.v": MODULE})
    other = write(tmp_path / "other", {"a.v": spaced})
    assert calculate_verilog_hash(plain) == calculate_verilog_hash(other)


def test_changed_code_changes_the_hash(tmp_path: Path) -> None:
    plain = write(tmp_path / "plain", {"a.v": MODULE})
    other = write(tmp_path / "other", {"a.v": MODULE.replace("= 8", "= 9")})
    assert calculate_verilog_hash(plain) != calculate_verilog_hash(other)


def test_text_in_double_quotes_is_no_comment_and_keeps_its_spaces(
    tmp_path: Path,
) -> None:
    one = write(tmp_path / "one", {"a.v": 'parameter P = "a//b";\n'})
    two = write(tmp_path / "two", {"a.v": 'parameter P = "a";\n'})
    three = write(tmp_path / "three", {"a.v": 'parameter P = "a  b";\n'})
    four = write(tmp_path / "four", {"a.v": 'parameter P = "a b";\n'})
    assert calculate_verilog_hash(one) != calculate_verilog_hash(two)
    assert calculate_verilog_hash(three) != calculate_verilog_hash(four)


def test_files_in_subfolders_are_part_of_the_hash(tmp_path: Path) -> None:
    files = {"top.v": MODULE, "layer/b.v": MODULE.replace("A#", "B#")}
    plain = write(tmp_path / "plain", files)
    other = write(tmp_path / "other", files | {"layer/b.v": MODULE})
    assert calculate_verilog_hash(plain) != calculate_verilog_hash(other)


def test_files_which_are_not_verilog_are_ignored(tmp_path: Path) -> None:
    plain = write(tmp_path / "plain", {"a.v": MODULE})
    other = write(tmp_path / "other", {"a.v": MODULE, "notes.txt": "x", "params.mem": "00ff"})
    assert calculate_verilog_hash(plain) == calculate_verilog_hash(other)


def test_folder_without_verilog_files_raises(tmp_path: Path) -> None:
    write(tmp_path, {"notes.txt": "x"})
    with pytest.raises(ValueError):
        calculate_verilog_hash(tmp_path)


def test_missing_folder_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        calculate_verilog_hash(tmp_path / "missing")
