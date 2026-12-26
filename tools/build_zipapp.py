"""Build one offline AckDrop executable using only the standard library."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "LICENSE",
    "ackdrop/__init__.py",
    "ackdrop/__main__.py",
    "ackdrop/lab.py",
    "ackdrop/policies.py",
)


def build(path: Path) -> None:
    # Use an explicit list so local policies, replays and untracked files stay local.
    items = {name: (ROOT / name).read_bytes() for name in FILES}
    items["__main__.py"] = b"from ackdrop.__main__ import main\nraise SystemExit(main())\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        for name, content in sorted(items.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "dist" / "ackdrop.pyz")
    build(parser.parse_args().output)
