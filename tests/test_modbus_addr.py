import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modbus_addr import (  # noqa: E402
    from_hex,
    from_protocol,
    from_traditional,
    main,
    parse_traditional,
)


class TestTraditionalToProtocol(unittest.TestCase):
    def test_holding_40108(self):
        info = from_traditional("40108")
        self.assertEqual(info.area, "holding")
        self.assertEqual(info.area_cn, "保持寄存器")
        self.assertEqual(info.protocol, 107)
        self.assertEqual(info.hex_addr, "0x006B")
        self.assertEqual(info.traditional5, "40108")
        self.assertEqual(info.traditional6, "400108")

    def test_six_digit(self):
        self.assertEqual(parse_traditional("400108"), ("holding", 107))
        self.assertEqual(parse_traditional("465536"), ("holding", 65535))

    def test_coil_area(self):
        info = from_traditional("00001")
        self.assertEqual(info.area, "coil")
        self.assertEqual(info.area_cn, "线圈")
        self.assertEqual(info.protocol, 0)
        self.assertEqual(info.hex_addr, "0x0000")
        self.assertEqual(info.traditional6, "000001")

    def test_discrete_and_input(self):
        self.assertEqual(parse_traditional("10001"), ("discrete", 0))
        self.assertEqual(parse_traditional("30001"), ("input", 0))


class TestReverseConversion(unittest.TestCase):
    def test_protocol_to_traditional(self):
        info = from_protocol("holding", 107)
        self.assertEqual(info.traditional5, "40108")
        self.assertEqual(info.traditional6, "400108")
        self.assertEqual(info.hex_addr, "0x006B")

    def test_hex_to_traditional(self):
        info = from_hex("holding", "0x006B")
        self.assertEqual(info.protocol, 107)
        self.assertEqual(info.traditional5, "40108")

    def test_large_protocol_has_no_5digit(self):
        info = from_protocol("holding", 10000)
        self.assertIsNone(info.traditional5)
        self.assertEqual(info.traditional6, "410001")


class TestIllegalInput(unittest.TestCase):
    def test_bad_traditional(self):
        for bad in ("4010", "4010800", "abcde", "40000", "20001", "50001", ""):
            with self.assertRaises(ValueError, msg=bad):
                from_traditional(bad)

    def test_bad_protocol_and_hex(self):
        with self.assertRaises(ValueError):
            from_protocol("holding", -1)
        with self.assertRaises(ValueError):
            from_protocol("holding", 65536)
        with self.assertRaises(ValueError):
            from_hex("holding", "0xZZZZ")
        with self.assertRaises(ValueError):
            from_protocol("unknown", 0)

    def test_cli_illegal_returns_nonzero(self):
        self.assertNotEqual(main(["40000"]), 0)
        self.assertNotEqual(main(["--protocol", "107"]), 0)  # 缺 --area
        self.assertNotEqual(main([]), 0)

    def test_cli_ok_returns_zero(self):
        self.assertEqual(main(["40108"]), 0)
        self.assertEqual(main(["--protocol", "107", "--area", "holding"]), 0)
        self.assertEqual(main(["--hex", "0x006B", "--area", "holding"]), 0)


if __name__ == "__main__":
    unittest.main()
