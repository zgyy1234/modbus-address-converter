#!/usr/bin/env python3
"""Modbus 地址转换器。

在三种常见表示之间互转：
- 传统地址：5 位（如 40108）或 6 位（如 400108），首位表示区域，偏移从 1 起；
- 协议地址：报文里实际发送的地址，从 0 起（如 107）；
- 十六进制：协议地址的十六进制写法（如 0x006B）。

零依赖，只用标准库。
"""

import argparse
import sys
from dataclasses import dataclass

# 区域表：键为英文名，prefix 为传统地址首位数字，cn 为中文名。
AREAS = {
    "coil": {"prefix": "0", "cn": "线圈"},
    "discrete": {"prefix": "1", "cn": "离散输入"},
    "input": {"prefix": "3", "cn": "输入寄存器"},
    "holding": {"prefix": "4", "cn": "保持寄存器"},
}

PREFIX_TO_AREA = {info["prefix"]: name for name, info in AREAS.items()}

MAX_PROTOCOL = 0xFFFF  # 协议地址 16 位，0~65535
MAX_5DIGIT_OFFSET = 9999  # 5 位传统地址偏移 1~9999


@dataclass(frozen=True)
class AddressInfo:
    """一个 Modbus 地址的全部表示。"""

    area: str  # 英文区域名，如 "holding"
    area_cn: str  # 中文区域名，如 "保持寄存器"
    prefix: str  # 传统地址首位，如 "4"
    protocol: int  # 协议地址（0 起）
    traditional5: str | None  # 5 位传统地址，超出表示范围时为 None
    traditional6: str  # 6 位传统地址
    hex_addr: str  # 十六进制，如 "0x006B"


def _check_area(area: str) -> dict:
    if area not in AREAS:
        raise ValueError(
            f"未知区域 {area!r}，可选：{', '.join(AREAS)}"
        )
    return AREAS[area]


def _check_protocol(protocol: int) -> int:
    if not isinstance(protocol, int) or isinstance(protocol, bool):
        raise ValueError(f"协议地址必须是整数，收到 {protocol!r}")
    if not 0 <= protocol <= MAX_PROTOCOL:
        raise ValueError(
            f"协议地址超出范围：{protocol}（应在 0~{MAX_PROTOCOL} 之间）"
        )
    return protocol


def protocol_to_traditional(area: str, protocol: int, digits: int = 5) -> str | None:
    """协议地址 -> 传统地址。digits 为 5 或 6。

    5 位表示不下（偏移 > 9999）时返回 None。
    """
    info = _check_area(area)
    _check_protocol(protocol)
    offset = protocol + 1  # 传统地址偏移从 1 起
    if digits == 5:
        if offset > MAX_5DIGIT_OFFSET:
            return None
        return f"{info['prefix']}{offset:04d}"
    if digits == 6:
        return f"{info['prefix']}{offset:05d}"
    raise ValueError(f"传统地址位数只能是 5 或 6，收到 {digits}")


def protocol_to_hex(protocol: int) -> str:
    """协议地址 -> 十六进制字符串，如 107 -> '0x006B'。"""
    _check_protocol(protocol)
    return f"0x{protocol:04X}"


def parse_traditional(text: str) -> tuple[str, int]:
    """解析 5 位/6 位传统地址，返回 (区域英文名, 协议地址)。

    例：'40108' -> ('holding', 107)；'00001' -> ('coil', 0)。
    """
    s = str(text).strip()
    if not s.isdigit() or len(s) not in (5, 6):
        raise ValueError(
            f"传统地址应为 5 位或 6 位数字（如 40108、400108），收到 {text!r}"
        )
    prefix, rest = s[0], s[1:]
    if prefix not in PREFIX_TO_AREA:
        raise ValueError(
            f"传统地址首位 {prefix!r} 不是已知区域"
            "（0=线圈、1=离散输入、3=输入寄存器、4=保持寄存器）"
        )
    offset = int(rest)
    if offset < 1:
        raise ValueError(
            f"传统地址偏移从 1 起，{s} 的偏移为 0，不合法"
            f"（该区域第一个地址是 {prefix}{'0' * (len(s) - 2)}1）"
        )
    if len(s) == 6 and offset > MAX_PROTOCOL + 1:
        raise ValueError(
            f"6 位传统地址偏移最大 {MAX_PROTOCOL + 1}，{s} 超出范围"
        )
    return PREFIX_TO_AREA[prefix], offset - 1


def parse_hex(text: str) -> int:
    """解析十六进制协议地址，如 '0x006B'、'0X6b'、'6B' -> 107。"""
    s = str(text).strip()
    try:
        value = int(s, 16)
    except ValueError:
        raise ValueError(f"十六进制地址不合法：{text!r}（示例 0x006B）") from None
    return _check_protocol(value)


def make_info(area: str, protocol: int) -> AddressInfo:
    """由区域 + 协议地址生成全部表示。"""
    info = _check_area(area)
    _check_protocol(protocol)
    return AddressInfo(
        area=area,
        area_cn=info["cn"],
        prefix=info["prefix"],
        protocol=protocol,
        traditional5=protocol_to_traditional(area, protocol, 5),
        traditional6=protocol_to_traditional(area, protocol, 6),
        hex_addr=protocol_to_hex(protocol),
    )


def from_traditional(text: str) -> AddressInfo:
    """传统地址 -> 全部表示。"""
    area, protocol = parse_traditional(text)
    return make_info(area, protocol)


def from_protocol(area: str, protocol: int) -> AddressInfo:
    """区域 + 协议地址 -> 全部表示。"""
    return make_info(area, protocol)


def from_hex(area: str, text: str) -> AddressInfo:
    """区域 + 十六进制 -> 全部表示。"""
    return make_info(area, parse_hex(text))


def format_info(info: AddressInfo) -> str:
    """把 AddressInfo 格式化成中文多行文本。"""
    trad5 = info.traditional5
    if trad5 is None:
        trad5 = "—（偏移超过 9999，5 位表示不下，请用 6 位）"
    lines = [
        f"区域：{info.area_cn}（{info.area}，{info.prefix}xxxx）",
        f"传统地址（5 位）：{trad5}",
        f"传统地址（6 位）：{info.traditional6}",
        f"协议地址（0 起）：{info.protocol}",
        f"十六进制：{info.hex_addr}",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="modbus_addr.py",
        description="Modbus 地址转换器：传统地址（5/6 位）↔ 协议地址（0 起）↔ 十六进制。",
    )
    parser.add_argument(
        "traditional",
        nargs="?",
        help="传统地址，5 位或 6 位，如 40108、400108、00001",
    )
    parser.add_argument(
        "--protocol",
        type=int,
        metavar="N",
        help="协议地址（0 起），需配合 --area，如 --protocol 107 --area holding",
    )
    parser.add_argument(
        "--hex",
        metavar="HEX",
        help="十六进制协议地址，需配合 --area，如 --hex 0x006B --area holding",
    )
    parser.add_argument(
        "--area",
        choices=sorted(AREAS),
        help="区域：coil=线圈、discrete=离散输入、input=输入寄存器、holding=保持寄存器",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    given = [
        name
        for name, value in (
            ("传统地址", args.traditional),
            ("--protocol", args.protocol),
            ("--hex", args.hex),
        )
        if value is not None
    ]
    if len(given) != 1:
        parser.print_usage(sys.stderr)
        print(
            "错误：请三选一给出地址：传统地址（如 40108）、"
            "--protocol N --area 区域、或 --hex 0x006B --area 区域",
            file=sys.stderr,
        )
        return 2

    try:
        if args.traditional is not None:
            info = from_traditional(args.traditional)
            if args.area is not None and args.area != info.area:
                raise ValueError(
                    f"--area {args.area} 与传统地址 {args.traditional} "
                    f"所属区域 {info.area} 不一致"
                )
        elif args.protocol is not None:
            if args.area is None:
                raise ValueError("--protocol 需要配合 --area 指定区域")
            info = from_protocol(args.area, args.protocol)
        else:
            if args.area is None:
                raise ValueError("--hex 需要配合 --area 指定区域")
            info = from_hex(args.area, args.hex)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    print(format_info(info))
    return 0


if __name__ == "__main__":
    sys.exit(main())
