import argparse
from pathlib import Path

from elasticai.fpga_testing import copy_oss_cad_scripts
from elasticai.fpga_testing.copy_design import TargetsDevice, copy_design_files


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepares a project folder to build the bitstream of a board"
    )
    parser.add_argument("board", choices=sorted(TargetsDevice))
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()

    project = args.dest.resolve()
    copy_oss_cad_scripts(dst=project)
    copy_design_files(args.board, dest=project / "designs")


if __name__ == "__main__":
    main()
