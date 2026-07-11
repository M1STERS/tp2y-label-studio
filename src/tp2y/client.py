"""BLE client for TP2-Y printers."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice

DEFAULT_NAME = "TP2-Y"
DEFAULT_ADDRESS = "03:25:2A:F3:83:41"
SERVICE_UUID = "0000ff00-0000-1000-8000-00805f9b34fb"
PRIMARY_NOTIFY_UUID = "0000ff01-0000-1000-8000-00805f9b34fb"
AUX_NOTIFY_UUID = "0000ff03-0000-1000-8000-00805f9b34fb"
NOTIFY_UUIDS = (PRIMARY_NOTIFY_UUID,)
ALL_NOTIFY_UUIDS = (PRIMARY_NOTIFY_UUID, AUX_NOTIFY_UUID)
WRITE_UUID = "0000ff02-0000-1000-8000-00805f9b34fb"

NotificationCallback = Callable[[str, bytes], None]


@dataclass(frozen=True, slots=True)
class ScanResult:
    name: str
    address: str
    rssi: int | None


class TP2YClient:
    def __init__(
        self,
        *,
        address: str = DEFAULT_ADDRESS,
        name: str = DEFAULT_NAME,
        write_uuid: str = WRITE_UUID,
        notify_uuids: Iterable[str] = NOTIFY_UUIDS,
        debug: bool = False,
    ) -> None:
        self.address = address
        self.name = name
        self.write_uuid = write_uuid
        self.notify_uuids = tuple(notify_uuids)
        self.debug = debug
        self._client: BleakClient | None = None

    @property
    def is_connected(self) -> bool:
        return bool(self._client and self._client.is_connected)

    def _log(self, message: str) -> None:
        if self.debug:
            print(f"[tp2y] {message}")

    async def scan(self, timeout: float = 8.0) -> list[ScanResult]:
        devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
        results: list[ScanResult] = []
        for _, (device, adv) in devices.items():
            results.append(
                ScanResult(
                    name=device.name or adv.local_name or "",
                    address=device.address,
                    rssi=getattr(adv, "rssi", None),
                )
            )
        return sorted(results, key=lambda result: (result.name, result.address))

    async def resolve_device(self, timeout: float = 12.0) -> BLEDevice:
        device = await BleakScanner.find_device_by_address(self.address, timeout=timeout)
        if device is not None:
            return device

        device = await BleakScanner.find_device_by_name(self.name, timeout=timeout)
        if device is not None:
            return device

        raise RuntimeError(f"TP2-Y not found by address {self.address} or name {self.name}")

    async def connect(self, timeout: float = 12.0) -> None:
        if self.is_connected:
            return

        device = await self.resolve_device(timeout=timeout)
        self._log(f"connecting to {device.name or self.name} ({device.address})")
        self._client = BleakClient(device, services=[SERVICE_UUID], timeout=timeout)
        await self._client.connect()
        self._log("connected")

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
            self._client = None
            self._log("disconnected")

    async def __aenter__(self) -> TP2YClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.disconnect()

    async def print_services(self) -> None:
        client = self._require_client()
        for service in client.services:
            print(f"[service] {service.uuid}")
            for char in service.characteristics:
                props = ", ".join(char.properties)
                print(f"  [char] {char.uuid} :: {props}")

    async def start_notifications(self, callback: NotificationCallback) -> None:
        client = self._require_client()

        def handler(sender, data: bytearray) -> None:
            sender_uuid = getattr(sender, "uuid", str(sender))
            callback(str(sender_uuid), bytes(data))

        for uuid in self.notify_uuids:
            await client.start_notify(uuid, handler)
            self._log(f"notify enabled on {uuid}")

    async def stop_notifications(self) -> None:
        client = self._require_client()
        for uuid in self.notify_uuids:
            await client.stop_notify(uuid)

    async def write_packet(self, packet: bytes, *, response: bool = True) -> None:
        client = self._require_client()
        preview = packet[:48].hex(" ")
        suffix = "" if len(packet) <= 48 else " ..."
        self._log(f"tx {len(packet)} bytes: {preview}{suffix}")
        await client.write_gatt_char(self.write_uuid, packet, response=response)

    async def write_packet_chunks(
        self,
        packet: bytes,
        *,
        response: bool,
        chunk_size: int,
        chunk_delay: float = 0.005,
    ) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")

        self._log(f"tx {len(packet)} bytes in {chunk_size}-byte chunks")
        for offset in range(0, len(packet), chunk_size):
            await self._require_client().write_gatt_char(
                self.write_uuid,
                packet[offset : offset + chunk_size],
                response=response,
            )
            if chunk_delay:
                await asyncio.sleep(chunk_delay)

    async def write_packets(
        self,
        packets: Iterable[bytes],
        *,
        response: bool = True,
        delay: float = 0.08,
        chunk_size: int | None = None,
        chunk_delay: float = 0.005,
    ) -> None:
        for packet in packets:
            if chunk_size:
                await self.write_packet_chunks(
                    packet,
                    response=response,
                    chunk_size=chunk_size,
                    chunk_delay=chunk_delay,
                )
            else:
                await self.write_packet(packet, response=response)
            await asyncio.sleep(delay)

    def _require_client(self) -> BleakClient:
        if self._client is None or not self._client.is_connected:
            raise RuntimeError("not connected")
        return self._client
