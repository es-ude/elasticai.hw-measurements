import hashlib
from pathlib import Path

VERILOG_SUFFIXES = (".v", ".sv")


def calculate_verilog_hash(folder: Path) -> int:
    """64-bit hash of all Verilog files of a folder, without comments.

    The files of the folder and of its subfolders are read in the order of their relative
    paths. Comments are removed and runs of white space are reduced to one space, text in
    double quotes stays as it is. The hash depends on the code and on the relative paths of
    the files, not on the place of the folder.

    :param folder: Folder with the Verilog files (.v and .sv), e.g. of a top module
    :return: Hash as unsigned integer of 64 bit
    """
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"{root} is not a folder")
    files = sorted(
        (file for file in root.rglob("*") if file.suffix in VERILOG_SUFFIXES),
        key=lambda file: file.relative_to(root).as_posix(),
    )
    if not files:
        raise ValueError(f"{root} has no Verilog file")
    digest = hashlib.blake2b(digest_size=8)
    for file in files:
        digest.update(_normalize(file.read_text()).encode())
        digest.update(b"\0")
    return int.from_bytes(digest.digest(), "big")


def _normalize(text: str) -> str:
    out: list[str] = []
    i, size = 0, len(text)
    while i < size:
        char, pair = text[i], text[i : i + 2]
        if char == '"':
            end = i + 1
            while end < size and text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            out.append(text[i : end + 1])
            i = end + 1
        elif pair == "//":
            end = text.find("\n", i)
            i = size if end < 0 else end
        elif pair == "/*":
            end = text.find("*/", i + 2)
            i = size if end < 0 else end + 2
            _add_space(out)
        elif char.isspace():
            _add_space(out)
            i += 1
        else:
            out.append(char)
            i += 1
    return "".join(out).strip()


def _add_space(out: list[str]) -> None:
    if out and out[-1] != " ":
        out.append(" ")
