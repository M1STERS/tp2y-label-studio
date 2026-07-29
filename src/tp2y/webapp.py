"""Local web UI server for TP2-Y label printing."""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import subprocess
import winreg
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tp2y.classic import DEFAULT_RFCOMM_CHANNEL, send_batch_bytes
from tp2y.classic_commands import (
    CLASSIC_CHUNK_BYTES,
    CLASSIC_FEED,
    CLASSIC_START_09,
    CLASSIC_START_0A,
    CLASSIC_WIDTH_DOTS,
    classic_stream_from_raster,
)


ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = ROOT / "web"
DEVICE_PATTERN = re.compile(r"DEV_([0-9A-Fa-f]{12})")
BTHPORT_DEVICES_KEY = r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices"


def format_bluetooth_address(raw: str) -> str:
    return ":".join(raw[index : index + 2] for index in range(0, 12, 2)).upper()


def discover_windows_bluetooth_devices() -> list[dict[str, str]]:
    """Return paired Windows Bluetooth devices with MAC-like addresses when available."""
    devices = discover_windows_bluetooth_devices_from_pnp()
    registry_devices = discover_windows_bluetooth_devices_from_registry()
    seen = {device["address"] for device in devices}
    for device in registry_devices:
        if device["address"] not in seen:
            devices.append(device)
            seen.add(device["address"])
    devices.sort(key=lambda item: (0 if "TP2" in item["name"].upper() else 1, item["name"]))
    return devices


def discover_windows_bluetooth_devices_from_pnp() -> list[dict[str, str]]:
    """Return paired Windows Bluetooth devices from PnP when permitted."""

    command = [
        "powershell",
        "-NoProfile",
        "-Command",
        (
            "Get-PnpDevice | "
            "Where-Object { $_.InstanceId -match 'BTHENUM\\\\DEV_' -or "
            "$_.InstanceId -match 'DEV_[0-9A-Fa-f]{12}' } | "
            "Select-Object FriendlyName,InstanceId,Status | "
            "ConvertTo-Json -Compress"
        ),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=8, check=False)
    if completed.returncode != 0 or not completed.stdout.strip():
        return []

    decoded = json.loads(completed.stdout)
    rows = decoded if isinstance(decoded, list) else [decoded]
    devices: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        instance_id = str(row.get("InstanceId") or "")
        match = DEVICE_PATTERN.search(instance_id)
        if not match:
            continue
        address = format_bluetooth_address(match.group(1))
        if address in seen:
            continue
        seen.add(address)
        name = str(row.get("FriendlyName") or "Bluetooth device")
        devices.append(
            {
                "name": name,
                "address": address,
                "status": str(row.get("Status") or ""),
            }
        )
    return devices


def decode_registry_name(value: Any) -> str:
    if isinstance(value, bytes):
        return value.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
    return str(value or "").strip("\x00").strip()


def discover_windows_bluetooth_devices_from_registry() -> list[dict[str, str]]:
    """Return paired Bluetooth devices from the BTHPORT registry cache."""

    devices: list[dict[str, str]] = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, BTHPORT_DEVICES_KEY)
    except OSError:
        return devices

    try:
        key_count = winreg.QueryInfoKey(root)[0]
        for index in range(key_count):
            raw_address = winreg.EnumKey(root, index)
            if not re.fullmatch(r"[0-9A-Fa-f]{12}", raw_address):
                continue

            name = "Bluetooth device"
            try:
                device_key = winreg.OpenKey(root, raw_address)
                try:
                    name = decode_registry_name(winreg.QueryValueEx(device_key, "Name")[0]) or name
                except OSError:
                    try:
                        name = decode_registry_name(winreg.QueryValueEx(device_key, "LEName")[0]) or name
                    except OSError:
                        pass
                finally:
                    winreg.CloseKey(device_key)
            except OSError:
                pass

            devices.append(
                {
                    "name": name,
                    "address": format_bluetooth_address(raw_address),
                    "status": "Registry",
                }
            )
    finally:
        winreg.CloseKey(root)
    return devices


class LabelServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], handler_class: type[BaseHTTPRequestHandler]):
        super().__init__(server_address, handler_class)
        self.last_stream: bytes | None = None


class LabelRequestHandler(BaseHTTPRequestHandler):
    server: LabelServer

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[web] {self.address_string()} - {format % args}")

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/devices":
            try:
                devices = discover_windows_bluetooth_devices()
            except Exception as error:  # noqa: BLE001 - local UI should show discovery failure
                self._send_json({"ok": False, "error": str(error)}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json({"ok": True, "devices": devices})
            return

        if path == "/":
            path = "/index.html"

        target = (WEB_ROOT / path.lstrip("/")).resolve()
        if WEB_ROOT not in target.parents and target != WEB_ROOT:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not target.exists() or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        if self.path != "/api/print":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        try:
            payload = self._read_json()
            result = self._print_payload(payload)
        except Exception as error:  # noqa: BLE001 - return errors to local UI
            self._send_json({"ok": False, "error": str(error)}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"ok": True, **result})

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            raise ValueError("empty request")
        raw = self.rfile.read(length)
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("request JSON must be an object")
        return payload

    def _print_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        width = int(payload.get("width", CLASSIC_WIDTH_DOTS))
        row_bytes = (width + 7) // 8
        labels = payload.get("labels")
        if labels is None:
            encoded_rasters = payload.get("rastersBase64")
            if encoded_rasters is None:
                encoded_rasters = [payload["rasterBase64"]]
            if not isinstance(encoded_rasters, list) or not encoded_rasters:
                raise ValueError("rastersBase64 must be a non-empty list")
            labels = [
                {"rasterBase64": encoded, "height": payload["height"]}
                for encoded in encoded_rasters
            ]
        if not isinstance(labels, list) or not labels:
            raise ValueError("labels must be a non-empty list")

        rasters: list[bytes] = []
        for label in labels:
            if not isinstance(label, dict):
                raise ValueError("each label must be an object")
            height = int(label["height"])
            if height <= 0:
                raise ValueError("label height must be positive")
            raster = base64.b64decode(label["rasterBase64"], validate=True)
            expected = row_bytes * height
            if len(raster) != expected:
                raise ValueError(f"raster length mismatch: expected {expected}, got {len(raster)}")
            rasters.append(raster)

        streams = [
            classic_stream_from_raster(
                raster,
                width=width,
                chunk_bytes=int(payload.get("rasterChunkBytes", CLASSIC_CHUNK_BYTES)),
                start_0a=int(payload.get("start0a", CLASSIC_START_0A)),
                start_09=int(payload.get("start09", CLASSIC_START_09)),
                feed=int(payload.get("feed", CLASSIC_FEED)),
            )
            for raster in rasters
        ]
        self.server.last_stream = streams[-1]

        if payload.get("dryRun"):
            return {
                "jobs": len(streams),
                "bytes": sum(map(len, streams)),
                "chunks": 0,
                "dryRun": True,
            }

        stats = send_batch_bytes(
            streams,
            address=str(payload["address"]),
            channel=int(payload.get("channel", DEFAULT_RFCOMM_CHANNEL)),
            pause=float(payload.get("pause", 5.0)),
            chunk_size=int(payload.get("chunkSize", 1024)),
            chunk_delay=float(payload.get("chunkDelay", 0.0)),
            timeout=float(payload.get("timeout", 15.0)),
            debug=True,
        )
        return {
            "jobs": stats.jobs_sent,
            "bytes": stats.bytes_sent,
            "chunks": stats.chunks_sent,
            "dryRun": False,
        }

    def _send_json(self, payload: dict[str, Any], *, status: HTTPStatus = HTTPStatus.OK) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    if not WEB_ROOT.exists():
        raise RuntimeError(f"web UI assets not found: {WEB_ROOT}")

    server = LabelServer((host, port), LabelRequestHandler)
    print(f"TP2-Y label UI running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping TP2-Y label UI.")
    finally:
        server.server_close()
