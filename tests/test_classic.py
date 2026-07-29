import unittest
from unittest.mock import MagicMock, patch

from tp2y.classic import send_batch_bytes
from tp2y.classic_commands import classic_stream_from_raster, classic_stream_from_rows
from tp2y.labels import render_label_rows
from tp2y.protocol import parse_packet
from tp2y.text import normalize_text, render_text_rows


class ClassicProtocolTests(unittest.TestCase):
    @patch("tp2y.classic.time.sleep")
    @patch("tp2y.classic.socket.socket")
    def test_batch_reuses_connection_and_pauses_only_between_jobs(self, socket_factory, sleep):
        sock = MagicMock()
        socket_factory.return_value.__enter__.return_value = sock

        stats = send_batch_bytes(
            [b"abc", b"defgh"],
            address="00:11:22:33:44:55",
            chunk_size=2,
            pause=5,
        )

        sock.connect.assert_called_once_with(("00:11:22:33:44:55", 1))
        self.assertEqual(
            [call.args[0] for call in sock.sendall.call_args_list],
            [b"ab", b"c", b"de", b"fg", b"h"],
        )
        sleep.assert_called_once_with(5)
        self.assertEqual(stats.jobs_sent, 2)
        self.assertEqual(stats.bytes_sent, 8)
        self.assertEqual(stats.chunks_sent, 5)

    def test_batch_rejects_invalid_input(self):
        with self.assertRaisesRegex(ValueError, "streams cannot be empty"):
            send_batch_bytes([], address="00:11:22:33:44:55")
        with self.assertRaisesRegex(ValueError, "pause must be non-negative"):
            send_batch_bytes([b"x"], address="00:11:22:33:44:55", pause=-1)

    def test_normalize_text_strips_accents_and_uppercases(self):
        self.assertEqual(normalize_text("Hello, print!"), "HELLO, PRINT!")

    def test_render_text_rows_contains_black_pixels(self):
        rows = render_text_rows("TP2Y", width=384, scale=2, margin=2)

        self.assertTrue(any(any(row) for row in rows))
        self.assertTrue(all(len(row) == 384 for row in rows))

    def test_classic_stream_shape(self):
        rows = [[False] * 384 for _ in range(6)]
        rows[0][0] = True

        stream = classic_stream_from_rows(rows, width=384)
        first = parse_packet(stream[0:11])
        second = parse_packet(stream[11:22])
        raster = parse_packet(stream[22:320])
        end = parse_packet(stream[320:332])

        self.assertEqual(first.command, 0x0A)
        self.assertEqual(first.payload, b"\x19")
        self.assertEqual(second.command, 0x09)
        self.assertEqual(second.payload, b"\x09")
        self.assertEqual(raster.command, 0x00)
        self.assertEqual(len(raster.payload), 288)
        self.assertEqual(raster.payload[0], 0x80)
        self.assertEqual(end.command, 0x02)
        self.assertEqual(end.payload, b"\x75\x00")

    def test_classic_stream_from_raster_validates_row_bytes(self):
        stream = classic_stream_from_raster(bytes([0x80, 0x00]), width=8)
        first = parse_packet(stream[0:11])
        raster = parse_packet(stream[22:34])

        self.assertEqual(first.command, 0x0A)
        self.assertEqual(raster.command, 0x00)
        self.assertEqual(raster.payload, bytes([0x80, 0x00]))

    def test_rect_label_draws_border_and_text(self):
        rows = render_label_rows("LABEL", width=384, height=96, shape="rect")

        self.assertTrue(all(rows[0]))
        self.assertTrue(all(rows[-1]))
        self.assertTrue(any(any(row[20:-20]) for row in rows[10:-10]))

    def test_rounded_label_keeps_corners_open(self):
        rows = render_label_rows("ROUND", width=384, height=120, shape="rounded")

        self.assertFalse(rows[0][0])
        self.assertTrue(any(rows[0]))
        self.assertTrue(any(any(row) for row in rows))

    def test_ellipse_label_draws_midpoint_border(self):
        rows = render_label_rows("OVAL", width=384, height=160, shape="ellipse")

        self.assertTrue(rows[len(rows) // 2][0])
        self.assertTrue(rows[len(rows) // 2][-1])
        self.assertFalse(rows[0][0])


if __name__ == "__main__":
    unittest.main()
