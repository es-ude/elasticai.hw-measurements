import hashlib
import re
from pathlib import Path

VERILOG_SUFFIXES = (".v", ".sv")
# Types of the DUT header with a fixed ID: 0 (disabled) and the types whose hash is already
# written by elasticAI.creator (2 ROM_LUT, 7 NeuralNetworks) and elasticAI.preprocessor (5 Filters, 8 Preprocessor)
TYPES_WITH_FIXED_ID = (0, 2, 5, 7, 8)

_SKELETON_ID = re.compile(r"(localparam\s*\[63:0\]\s*SKELETON_ID\s*=\s*64'h)([0-9a-fA-F_]+)")
_SKELETON_TYPE = re.compile(r"DATA_HEAD\s*=\s*\{\s*4'd(\d+)")
_MODULE_NAME = re.compile(r"\bmodule\s+(\w+)")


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
    return _hash([_normalize(file.read_text()) for file in files])


def update_skeleton_ids(folder: Path) -> dict[Path, int]:
    """Writing the 64 bit ID into each skeleton of a design folder

    A skeleton is a Verilog file with `localparam [63:0] SKELETON_ID`. Its ID is the hash of the file and of all
    files in the folder (and its subfolders) with modules which it uses, also indirectly. Comments, white space and
    the old ID do not change it. Call it after changing the design and before building the bitstream.
    Skeletons of TYPES_WITH_FIXED_ID (disabled, creator, preprocessor) keep their ID.

    :param folder: Folder with the Verilog files of the design
    :return: ID of each changed skeleton file
    """
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"{root} is not a folder")
    sources = {
        file: _SKELETON_ID.sub(r"\g<1>0", _normalize(file.read_text()))
        for file in root.rglob("*")
        if file.suffix in VERILOG_SUFFIXES
    }
    modules = {name: file for file, text in sources.items() for name in _MODULE_NAME.findall(text)}

    ids = {}
    for file, text in sources.items():
        kind = _SKELETON_TYPE.search(text)
        if not _SKELETON_ID.search(text) or (kind and int(kind[1]) in TYPES_WITH_FIXED_ID):
            continue
        used, open_files = {file}, [file]
        while open_files:
            words = set(re.findall(r"\w+", sources[open_files.pop()]))
            for name, other in modules.items():
                if name in words and other not in used:
                    used.add(other)
                    open_files.append(other)
        ids[file] = _hash(sorted(sources[part] for part in used))
        file.write_text(_SKELETON_ID.sub(rf"\g<1>{ids[file]:016X}", file.read_text()))
    return ids


def read_skeleton_id(file: Path) -> int | None:
    """ID (`localparam [63:0] SKELETON_ID`) of a Verilog file, None if it is not a skeleton"""
    found = _SKELETON_ID.search(file.read_text()) if file.suffix in VERILOG_SUFFIXES else None
    return int(found[2].replace("_", ""), 16) if found else None


def _hash(texts: list[str]) -> int:
    digest = hashlib.blake2b(digest_size=8)
    for text in texts:
        digest.update(text.encode())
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
