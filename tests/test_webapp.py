import base64
import unittest
from types import SimpleNamespace

from tp2y.webapp import LabelRequestHandler


class WebPrintPayloadTests(unittest.TestCase):
    def setUp(self):
        self.handler = object.__new__(LabelRequestHandler)
        self.handler.server = SimpleNamespace(last_stream=None)
        self.raster = base64.b64encode(bytes((0x80,))).decode("ascii")

    def test_single_print_payload_remains_compatible(self):
        result = self.handler._print_payload(
            {
                "width": 8,
                "height": 1,
                "rasterBase64": self.raster,
                "dryRun": True,
            }
        )

        self.assertEqual(result["jobs"], 1)
        self.assertGreater(result["bytes"], 0)

    def test_batch_dry_run_prepares_every_raster(self):
        result = self.handler._print_payload(
            {
                "width": 8,
                "height": 1,
                "rastersBase64": [self.raster, self.raster],
                "dryRun": True,
            }
        )

        self.assertEqual(result["jobs"], 2)
        self.assertGreater(result["bytes"], 0)

    def test_batch_accepts_labels_with_different_heights(self):
        two_row_raster = base64.b64encode(bytes((0x80, 0x40))).decode("ascii")

        result = self.handler._print_payload(
            {
                "width": 8,
                "labels": [
                    {"height": 1, "rasterBase64": self.raster},
                    {"height": 2, "rasterBase64": two_row_raster},
                ],
                "dryRun": True,
            }
        )

        self.assertEqual(result["jobs"], 2)


if __name__ == "__main__":
    unittest.main()
