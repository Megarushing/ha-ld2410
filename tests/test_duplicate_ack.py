"""Regression: notifications delivered twice after an abrupt power loss."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from bleak.backends.device import BLEDevice

from custom_components.ld2410.api.devices.ld2410 import LD2410

PWD_ACK = bytes.fromhex("fdfcfbfa0400a801000004030201")
CFG_ACK = bytes.fromhex("fdfcfbfa0800ff0100000100400004030201")


def _device():
    dev = LD2410(
        device=BLEDevice(address="AA:BB", name="test", details=None, rssi=-60),
        password=None,
    )
    dev._client = MagicMock()
    dev._read_char = MagicMock()
    dev._write_char = MagicMock()
    return dev


async def test_duplicate_ack_does_not_break_next_command():
    dev = _device()
    replies = {
        # Order seen in the field log: the duplicate of the password ACK only
        # lands after FF00 has been written, then FF00's ACK arrives twice.
        "a800": [PWD_ACK],
        "ff00": [PWD_ACK, CFG_ACK, CFG_ACK],
    }

    async def write(_char, data, _resp):
        cmd = data[6:8].hex()
        for frame in replies[cmd]:
            asyncio.get_running_loop().call_soon(dev._handle_notification, frame)

    dev._client.write_gatt_char = AsyncMock(side_effect=write)

    pwd = await dev._execute_command_locked(
        "a80048694c696e6b", dev._modify_command("a80048694c696e6b"), True
    )
    assert pwd == bytes.fromhex("0000")
    # Without the fix this raises "Unexpected response command a801 for FF00"
    cfg = await dev._execute_command_locked(
        "FF000100", dev._modify_command("FF000100"), True
    )
    assert cfg == bytes.fromhex("000001004000")
