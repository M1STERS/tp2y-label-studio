import unittest

from tp2y.commands import app_region_for_width
from tp2y.protocol import PacketBuilder, parse_packet


class PacketProtocolTests(unittest.TestCase):
    def test_packet_builder_frames_payload_and_sequence(self):
        builder = PacketBuilder()

        packet = builder.build(0x41, b"\x03")

        self.assertEqual(packet, bytes.fromhex("64 41 01 01 00 03 00 00 00 00 9b"))

    def test_parse_packet_round_trip(self):
        builder = PacketBuilder()
        packet = builder.build(0x43, bytes.fromhex("00 00 40 02"))

        parsed = parse_packet(packet)

        self.assertEqual(parsed.command, 0x43)
        self.assertEqual(parsed.sequence, 1)
        self.assertEqual(parsed.payload, bytes.fromhex("00 00 40 02"))
        self.assertEqual(parsed.tail, bytes.fromhex("00 00 00 00"))

    def test_app_region_for_576_dot_image(self):
        self.assertEqual(app_region_for_width(576), (1008, 576, 0))


if __name__ == "__main__":
    unittest.main()
