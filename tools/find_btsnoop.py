from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


KEYWORDS = ("btsnoop", "hci", "bluetooth")


def main() -> None:
    parser = argparse.ArgumentParser(description="Find Bluetooth snoop logs inside Android bugreports.")
    parser.add_argument("bugreport_zip", type=Path)
    parser.add_argument("--extract-to", type=Path)
    args = parser.parse_args()

    if not args.bugreport_zip.exists():
        raise SystemExit(f"File not found: {args.bugreport_zip}")

    with zipfile.ZipFile(args.bugreport_zip) as zf:
        names = zf.namelist()
        matches = [
            name
            for name in names
            if any(keyword in name.lower() for keyword in KEYWORDS)
        ]

        if not matches:
            print("No Bluetooth/HCI-looking files found in bugreport.")
            return

        print("Candidates:")
        for name in matches:
            info = zf.getinfo(name)
            print(f"- {name} ({info.file_size} bytes)")

        snoops = [name for name in matches if "btsnoop" in name.lower()]
        if args.extract_to and snoops:
            args.extract_to.mkdir(parents=True, exist_ok=True)
            for name in snoops:
                target = args.extract_to / Path(name).name
                target.write_bytes(zf.read(name))
                print(f"Extracted: {target}")


if __name__ == "__main__":
    main()
