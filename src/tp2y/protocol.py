"""TP2-Y packet framing.

The frame shape comes from the existing reverse engineering notes in this repo:

    64 <cmd> <seq> <payload_len_le16> <payload> 00 00 00 00 9b
"""

from __future__ import annotations

from dataclasses import dataclass

START_BYTE = 0x64
END_BYTE = 0x9B
DEFAULT_TAIL = b"\x00\x00\x00\x00"
MAX_SEQUENCE = 0x3F


def u8(value: int) -> bytes:
    return value.to_bytes(1, "little")


def u16(value: int) -> bytes:
    return value.to_bytes(2, "little")


def hex_bytes(data: bytes) -> str:
    return " ".join(f"{byte:02X}" for byte in data)


@dataclass(frozen=True, slots=True)
class Packet:
    command: int
    sequence: int
    payload: bytes = b""
    tail: bytes = DEFAULT_TAIL

    def to_bytes(self) -> bytes:
        if len(self.tail) != 4:
            raise ValueError("packet tail must be exactly 4 bytes")

        return b"".join(
            (
                bytes((START_BYTE, self.command, self.sequence)),
                u16(len(self.payload)),
                self.payload,
                self.tail,
                bytes((END_BYTE,)),
            )
        )


@dataclass(frozen=True, slots=True)
class ParsedPacket:
    command: int
    sequence: int
    payload: bytes
    tail: bytes
    raw: bytes


class PacketBuilder:
    def __init__(self, sequence: int = 0, tail: bytes = DEFAULT_TAIL) -> None:
        self.sequence = sequence & MAX_SEQUENCE
        if len(tail) != 4:
            raise ValueError("packet tail must be exactly 4 bytes")
        self.tail = tail

    def reset(self) -> None:
        self.sequence = 0

    def next_sequence(self) -> int:
        self.sequence = (self.sequence + 1) & MAX_SEQUENCE
        return self.sequence

    def build(self, command: int, payload: bytes = b"") -> bytes:
        return Packet(command, self.next_sequence(), payload, self.tail).to_bytes()


def parse_packet(data: bytes) -> ParsedPacket:
    if len(data) < 10:
        raise ValueError("packet is too short")
    if data[0] != START_BYTE:
        raise ValueError("invalid start byte")
    if data[-1] != END_BYTE:
        raise ValueError("invalid end byte")

    payload_len = int.from_bytes(data[3:5], "little")
    payload_end = 5 + payload_len
    tail_end = payload_end + 4
    if len(data) != tail_end + 1:
        raise ValueError("packet length does not match payload length")

    return ParsedPacket(
        command=data[1],
        sequence=data[2],
        payload=data[5:payload_end],
        tail=data[payload_end:tail_end],
        raw=data,
    )
