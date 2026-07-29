from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from tp2y.client import ALL_NOTIFY_UUIDS, DEFAULT_ADDRESS, DEFAULT_NAME, NOTIFY_UUIDS, TP2YClient
from tp2y.classic import DEFAULT_RFCOMM_CHANNEL, replay_capture, send_batch_bytes, send_bytes
from tp2y.classic_commands import (
    CLASSIC_CHUNK_BYTES,
    CLASSIC_FEED,
    CLASSIC_START_09,
    CLASSIC_START_0A,
    CLASSIC_WIDTH_DOTS,
    classic_stream_from_rows,
)
from tp2y.commands import TP2YCommands, app_region_for_width
from tp2y.diagnostics import command_sweep_packets, parse_hex_bytes
from tp2y.labels import render_label_rows
from tp2y.protocol import PacketBuilder, hex_bytes, parse_packet
from tp2y.raster import DEFAULT_WIDTH_DOTS, test_pattern_slices
from tp2y.text import render_text_rows
from tp2y.webapp import run_server


def notify_logger(sender: str, data: bytes) -> None:
    try:
        parsed = parse_packet(data)
    except ValueError:
        print(f"<< {sender} raw={hex_bytes(data)}")
        return

    print(
        f"<< {sender} cmd=0x{parsed.command:02X} seq=0x{parsed.sequence:02X} "
        f"len={len(parsed.payload)} payload={hex_bytes(parsed.payload)} tail={hex_bytes(parsed.tail)}"
    )


def selected_notify_uuids(args: argparse.Namespace) -> tuple[str, ...]:
    return ALL_NOTIFY_UUIDS if args.notify == "both" else NOTIFY_UUIDS


async def scan(args: argparse.Namespace) -> None:
    client = TP2YClient(address=args.address, name=args.name)
    results = await client.scan(timeout=args.timeout)
    for result in results:
        marker = "*" if result.address.lower() == args.address.lower() else " "
        rssi = "" if result.rssi is None else f" RSSI={result.rssi}"
        print(f"{marker} {result.name or '-':24} {result.address}{rssi}")


async def services(args: argparse.Namespace) -> None:
    client = TP2YClient(address=args.address, name=args.name, debug=args.debug)
    async with client:
        await client.print_services()


async def status(args: argparse.Namespace) -> None:
    commands = TP2YCommands(tail=parse_hex_bytes(args.tail))
    client = TP2YClient(
        address=args.address,
        name=args.name,
        notify_uuids=selected_notify_uuids(args),
        debug=args.debug,
    )
    async with client:
        await client.start_notifications(notify_logger)
        await client.write_packet(commands.status(args.feed), response=not args.without_response)
        await asyncio.sleep(args.wait)
        await client.stop_notifications()


async def print_test(args: argparse.Namespace) -> None:
    effective_delay = 0.08 if args.delay is None else args.delay
    effective_chunk_delay = 0.005 if args.chunk_delay is None else args.chunk_delay

    if args.app_split:
        args.chunk_size = args.chunk_size or 20
        effective_chunk_delay = 0 if args.chunk_delay is None else args.chunk_delay
        effective_delay = 0 if args.delay is None else args.delay

    slices = test_pattern_slices(
        width=args.width,
        height=args.height,
        slice_height=args.slice_height,
        pattern=args.pattern,
    )
    app_region_start, app_region_width, image_offset = app_region_for_width(args.width)
    region_start = app_region_start if args.region_start is None else args.region_start
    region_width = app_region_width if args.region_width is None else args.region_width

    commands = TP2YCommands(tail=parse_hex_bytes(args.tail))
    packets = commands.print_job(
        slices,
        region_start=region_start,
        region_width=region_width,
        density=args.density,
        speed=args.speed,
        feed=args.feed,
        token_first=args.token,
        image_mode=args.image_mode,
        slice_height=args.slice_height,
    )

    print(
        f"Prepared {len(packets)} packets, {sum(len(packet) for packet in packets)} bytes total"
    )
    print(
        f"Region start={region_start} width={region_width} "
        f"(app offset={image_offset})"
    )

    client = TP2YClient(
        address=args.address,
        name=args.name,
        notify_uuids=selected_notify_uuids(args),
        debug=args.debug,
    )
    async with client:
        await client.start_notifications(notify_logger)
        await client.write_packets(
            packets,
            response=not args.without_response,
            delay=effective_delay,
            chunk_size=args.chunk_size,
            chunk_delay=effective_chunk_delay,
        )
        await asyncio.sleep(args.wait)
        await client.stop_notifications()


async def raw(args: argparse.Namespace) -> None:
    client = TP2YClient(
        address=args.address,
        name=args.name,
        notify_uuids=selected_notify_uuids(args),
        debug=args.debug,
    )
    packet = parse_hex_bytes(args.packet)
    async with client:
        await client.start_notifications(notify_logger)
        await client.write_packet(packet, response=not args.without_response)
        await asyncio.sleep(args.wait)
        await client.stop_notifications()


async def sweep(args: argparse.Namespace) -> None:
    payload = parse_hex_bytes(args.payload)
    tail = parse_hex_bytes(args.tail)
    builder = PacketBuilder(tail=tail)
    packets = command_sweep_packets(args.commands, payload=payload, builder=builder)

    client = TP2YClient(
        address=args.address,
        name=args.name,
        notify_uuids=selected_notify_uuids(args),
        debug=args.debug,
    )
    async with client:
        await client.start_notifications(notify_logger)
        for command, packet in packets:
            print(f">> cmd=0x{command:02X} payload={hex_bytes(payload)}")
            await client.write_packet(packet, response=not args.without_response)
            await asyncio.sleep(args.delay)
        await asyncio.sleep(args.wait)
        await client.stop_notifications()


def replay_capture_command(args: argparse.Namespace) -> None:
    stats = replay_capture(
        Path(args.capture),
        address=args.address,
        channel=args.channel,
        chunk_size=args.chunk_size,
        chunk_delay=args.chunk_delay,
        timeout=args.timeout,
        debug=args.debug,
    )
    print(f"Sent {stats.bytes_sent} bytes in {stats.chunks_sent} chunks")


def classic_text(args: argparse.Namespace) -> None:
    rows = _render_classic_text(args.text, args)
    stream = _classic_stream(rows, args)

    if args.output:
        Path(args.output).write_bytes(stream)
        print(f"Wrote {len(stream)} bytes to {args.output}")

    if args.no_print:
        print(f"Prepared {len(stream)} bytes, {len(rows)} raster rows")
        return

    stats = send_bytes(
        stream,
        address=args.address,
        channel=args.channel,
        chunk_size=args.chunk_size,
        chunk_delay=args.chunk_delay,
        timeout=args.timeout,
        debug=args.debug,
    )
    print(f"Sent {stats.bytes_sent} bytes in {stats.chunks_sent} chunks")


def _render_classic_text(text: str, args: argparse.Namespace) -> list[list[bool]]:
    if args.label_shape == "none":
        rows = render_text_rows(
            text,
            width=args.width,
            scale=args.scale,
            margin=args.margin,
            line_spacing=args.line_spacing,
            align=args.align,
        )
    else:
        rows = render_label_rows(
            text,
            width=args.width,
            height=args.label_height,
            shape=args.label_shape,
            scale=args.scale,
            padding=args.label_padding,
            border_thickness=args.border_thickness,
            corner_radius=args.corner_radius,
            line_spacing=args.line_spacing,
            align=args.align,
        )
    return rows


def _classic_stream(rows: list[list[bool]], args: argparse.Namespace) -> bytes:
    return classic_stream_from_rows(
        rows,
        width=args.width,
        chunk_bytes=args.raster_chunk_bytes,
        start_0a=args.start_0a,
        start_09=args.start_09,
        feed=args.feed,
    )



def classic_batch(args: argparse.Namespace) -> None:
    raw = sys.stdin.read() if args.list_file == "-" else Path(args.list_file).read_text(encoding="utf-8")
    items = [line.strip() for line in raw.splitlines() if line.strip()]
    if not items:
        raise ValueError("batch list must contain at least one non-empty line")
    streams = [_classic_stream(_render_classic_text(item, args), args) for item in items]

    if args.no_print:
        print(f"Prepared {len(streams)} labels, {sum(map(len, streams))} bytes total")
        return

    stats = send_batch_bytes(
        streams,
        address=args.address,
        channel=args.channel,
        pause=args.pause,
        chunk_size=args.chunk_size,
        chunk_delay=args.chunk_delay,
        timeout=args.timeout,
        debug=args.debug,
    )
    print(
        f"Sent {stats.jobs_sent} labels, {stats.bytes_sent} bytes "
        f"in {stats.chunks_sent} chunks"
    )


def gui(args: argparse.Namespace) -> None:
    run_server(host=args.host, port=args.port)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TP2-Y BLE thermal printer tools")
    parser.add_argument("--address", default=DEFAULT_ADDRESS)
    parser.add_argument("--name", default=DEFAULT_NAME)
    parser.add_argument("--debug", action="store_true")

    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_connection_options(subparser: argparse.ArgumentParser) -> None:
        subparser.add_argument("--address", default=argparse.SUPPRESS)
        subparser.add_argument("--name", default=argparse.SUPPRESS)
        subparser.add_argument("--debug", action="store_true", default=argparse.SUPPRESS)
        subparser.add_argument(
            "--notify",
            choices=("primary", "both"),
            default="primary",
            help="primary matches the Android YKBleManager; both also enables FF03",
        )

    scan_parser = subparsers.add_parser("scan", help="scan BLE devices")
    add_connection_options(scan_parser)
    scan_parser.add_argument("--timeout", type=float, default=8.0)
    scan_parser.set_defaults(func=scan)

    services_parser = subparsers.add_parser("services", help="show GATT services")
    add_connection_options(services_parser)
    services_parser.set_defaults(func=services)

    status_parser = subparsers.add_parser("status", help="send a status command")
    add_connection_options(status_parser)
    status_parser.add_argument("--feed", type=int, default=0)
    status_parser.add_argument("--wait", type=float, default=3.0)
    status_parser.add_argument("--tail", default="00000000")
    status_parser.add_argument("--without-response", action="store_true")
    status_parser.set_defaults(func=status)

    print_parser = subparsers.add_parser("print-test", help="print a raster test pattern")
    add_connection_options(print_parser)
    print_parser.add_argument("--width", type=int, default=DEFAULT_WIDTH_DOTS)
    print_parser.add_argument("--height", type=int, default=96)
    print_parser.add_argument("--slice-height", type=int, default=4)
    print_parser.add_argument(
        "--pattern",
        choices=("test", "black", "white", "horizontal", "vertical", "checker"),
        default="test",
    )
    print_parser.add_argument("--region-start", type=int)
    print_parser.add_argument("--region-width", type=int)
    print_parser.add_argument("--density", type=int, default=3)
    print_parser.add_argument("--speed", type=int, default=5)
    print_parser.add_argument("--feed", type=int, default=96)
    print_parser.add_argument("--delay", type=float)
    print_parser.add_argument("--chunk-size", type=int)
    print_parser.add_argument("--chunk-delay", type=float)
    print_parser.add_argument(
        "--app-split",
        action="store_true",
        help="split frames like YkBleDataSplitManager with 20-byte response writes",
    )
    print_parser.add_argument("--wait", type=float, default=5.0)
    print_parser.add_argument(
        "--image-mode",
        choices=("plain", "normal-only", "height-prefixed", "size-prefixed"),
        default="plain",
    )
    print_parser.add_argument("--tail", default="00000000")
    print_parser.add_argument("--without-response", action="store_true")
    print_parser.add_argument("--token", action="store_true")
    print_parser.set_defaults(func=print_test)

    raw_parser = subparsers.add_parser("raw", help="send one complete hex packet")
    add_connection_options(raw_parser)
    raw_parser.add_argument("packet")
    raw_parser.add_argument("--wait", type=float, default=3.0)
    raw_parser.add_argument("--without-response", action="store_true")
    raw_parser.set_defaults(func=raw)

    sweep_parser = subparsers.add_parser("sweep", help="send candidate framed commands")
    add_connection_options(sweep_parser)
    sweep_parser.add_argument("commands", nargs="+", type=lambda value: int(value, 0))
    sweep_parser.add_argument("--payload", default="")
    sweep_parser.add_argument("--tail", default="00000000")
    sweep_parser.add_argument("--delay", type=float, default=0.4)
    sweep_parser.add_argument("--wait", type=float, default=3.0)
    sweep_parser.add_argument("--without-response", action="store_true")
    sweep_parser.set_defaults(func=sweep)

    replay_parser = subparsers.add_parser(
        "replay-capture",
        help="send a captured XLife Pro stream over Bluetooth Classic/RFCOMM",
    )
    replay_parser.add_argument("capture", help="captured .bin file")
    replay_parser.add_argument("--address", default=DEFAULT_ADDRESS)
    replay_parser.add_argument("--channel", type=int, default=DEFAULT_RFCOMM_CHANNEL)
    replay_parser.add_argument("--chunk-size", type=int, default=1024)
    replay_parser.add_argument("--chunk-delay", type=float, default=0.0)
    replay_parser.add_argument("--timeout", type=float, default=15.0)
    replay_parser.add_argument("--debug", action="store_true")
    replay_parser.set_defaults(func=replay_capture_command)

    def add_classic_text_options(classic_parser: argparse.ArgumentParser) -> None:
        classic_parser.add_argument("--address", default=DEFAULT_ADDRESS)
        classic_parser.add_argument("--channel", type=int, default=DEFAULT_RFCOMM_CHANNEL)
        classic_parser.add_argument("--width", type=int, default=CLASSIC_WIDTH_DOTS)
        classic_parser.add_argument("--scale", type=int, default=4)
        classic_parser.add_argument("--margin", type=int, default=16)
        classic_parser.add_argument("--line-spacing", type=int, default=8)
        classic_parser.add_argument(
            "--align", choices=("left", "center", "right"), default="center"
        )
        classic_parser.add_argument("--start-0a", type=lambda value: int(value, 0), default=CLASSIC_START_0A)
        classic_parser.add_argument("--start-09", type=lambda value: int(value, 0), default=CLASSIC_START_09)
        classic_parser.add_argument("--feed", type=lambda value: int(value, 0), default=CLASSIC_FEED)
        classic_parser.add_argument("--raster-chunk-bytes", type=int, default=CLASSIC_CHUNK_BYTES)
        classic_parser.add_argument(
            "--label-shape",
            choices=("none", "rect", "rounded", "ellipse"),
            default="none",
            help="draw text inside a label border",
        )
        classic_parser.add_argument(
            "--label-height",
            type=int,
            help="label height in dots; omit for automatic height",
        )
        classic_parser.add_argument("--label-padding", type=int, default=18)
        classic_parser.add_argument("--border-thickness", type=int, default=3)
        classic_parser.add_argument("--corner-radius", type=int, default=24)
        classic_parser.add_argument("--chunk-size", type=int, default=1024)
        classic_parser.add_argument("--chunk-delay", type=float, default=0.0)
        classic_parser.add_argument("--timeout", type=float, default=15.0)
        classic_parser.add_argument("--no-print", action="store_true")
        classic_parser.add_argument("--debug", action="store_true")

    classic_text_parser = subparsers.add_parser(
        "classic-text",
        help="print a generated text message over Bluetooth Classic/RFCOMM",
    )
    classic_text_parser.add_argument("text")
    add_classic_text_options(classic_text_parser)
    classic_text_parser.add_argument("--output")
    classic_text_parser.set_defaults(func=classic_text)

    classic_batch_parser = subparsers.add_parser(
        "classic-batch",
        help="print one label per non-empty line from a UTF-8 text file",
    )
    classic_batch_parser.add_argument("list_file", help="UTF-8 list file, or - for stdin")
    classic_batch_parser.add_argument(
        "--pause",
        type=float,
        default=5.0,
        help="seconds to wait between labels for cutting (default: 5)",
    )
    add_classic_text_options(classic_batch_parser)
    classic_batch_parser.set_defaults(func=classic_batch)

    gui_parser = subparsers.add_parser("gui", help="start the local label designer")
    gui_parser.add_argument("--host", default="127.0.0.1")
    gui_parser.add_argument("--port", type=int, default=8765)
    gui_parser.set_defaults(func=gui)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    if asyncio.iscoroutine(result):
        asyncio.run(result)


if __name__ == "__main__":
    main()
