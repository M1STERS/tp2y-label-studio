"""Parse TP2-Y framed captures from Frida OutputStream logs."""

from __future__ import annotations

import argparse
from pathlib import Path


def parse_frames(data: bytes) -> list[tuple[int, int, int, bytes, int]]:
    frames: list[tuple[int, int, int, bytes, int]] = []
    pos = 0
    while pos < len(data):
        start = data.find(b"\x64", pos)
        if start < 0:
            break
        if start + 10 > len(data):
            break
        cmd = data[start + 1]
        seq = data[start + 2]
        length = data[start + 3] | (data[start + 4] << 8)
        end = start + 10 + length
        if end > len(data):
            print(f"truncated frame at {start}: cmd=0x{cmd:02x} seq={seq} len={length}")
            break
        tail = data[start + 5 + length : end]
        if tail != b"\x00\x00\x00\x00\x9b":
            pos = start + 1
            continue
        payload = data[start + 5 : start + 5 + length]
        frames.append((start, cmd, seq, payload, end))
        pos = end
    return frames


def hex_preview(data: bytes, limit: int = 32) -> str:
    out = " ".join(f"{b:02x}" for b in data[:limit])
    if len(data) > limit:
        out += f" ... ({len(data)} bytes)"
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("capture", type=Path)
    parser.add_argument("--dump-dir", type=Path)
    args = parser.parse_args()

    data = args.capture.read_bytes()
    frames = parse_frames(data)
    print(f"file={args.capture} bytes={len(data)} frames={len(frames)}")

    if args.dump_dir:
        args.dump_dir.mkdir(parents=True, exist_ok=True)

    for index, (start, cmd, seq, payload, end) in enumerate(frames):
        print(
            f"{index:04d} off={start:06d} end={end:06d} "
            f"cmd=0x{cmd:02x} seq={seq:02d} len={len(payload):05d} "
            f"payload={hex_preview(payload)}"
        )
        if args.dump_dir:
            (args.dump_dir / f"frame-{index:04d}-cmd-{cmd:02x}-seq-{seq:02d}.bin").write_bytes(
                data[start:end]
            )

    consumed = frames[-1][4] if frames else 0
    if consumed != len(data):
        print(f"unparsed_tail={len(data) - consumed} bytes at offset {consumed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
