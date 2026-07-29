import unittest

from tp2y_cli import build_parser


class CliTests(unittest.TestCase):
    def test_classic_batch_defaults_to_five_second_pause(self):
        args = build_parser().parse_args(["classic-batch", "labels.txt", "--no-print"])

        self.assertEqual(args.list_file, "labels.txt")
        self.assertEqual(args.pause, 5.0)
        self.assertTrue(args.no_print)


if __name__ == "__main__":
    unittest.main()
