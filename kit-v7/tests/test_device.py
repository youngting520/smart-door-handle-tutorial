"""电脑端回归。伪造引脚、蓝牙事件和时钟，不连接硬件。"""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest import TestCase, mock

FW = Path(__file__).resolve().parents[1] / "firmware"
sys.path.insert(0, str(FW))
import settings
from handle_core import Controller


class Motion(TestCase):
    def setUp(self):
        self.now = 0
        self.outputs = []

    def build(self, **kw):
        return Controller(self.outputs.append, lambda: self.now, **kw)

    def test_local_command_and_simulation(self):
        c = self.build()
        self.assertEqual(c.receive(b"\x01"), b"LOCKED")
        self.assertEqual(c.connect(), b"SIM")
        for packet in (b"", b"01", b"1", b"\x01\x00", b"\x00", b"\x01\n"):
            self.assertEqual(c.receive(packet), b"BAD DATA")
        self.assertEqual(c.receive(b"\x01"), b"SIM")
        for delay in c.durations:
            self.now += delay
            result = c.tick()
        self.assertEqual(result, b"TEST")
        self.assertFalse(any(self.outputs))

    def test_sequence_one_per_connection(self):
        for options, mode in ((dict(enabled=True), b"BENCH"), (dict(timed=True), b"TIMED")):
            c = self.build(**options)
            self.assertEqual(c.connect(), mode)
            self.assertEqual(c.receive(b"\x01"), b"ACK")
            for delay in c.durations:
                self.now += delay - 1
                self.assertIsNone(c.tick())
                self.assertEqual(c.receive(b"\x01"), b"BUSY")
                self.now += 1
                result = c.tick()
            self.assertEqual(result, b"DONE")
            self.assertEqual(self.outputs[-4:], [1, 0, -1, 0])
            c.connect()
            self.assertEqual(c.receive(b"\x01"), b"USED")
            c.disconnect()
            self.assertEqual(c.connect(), mode)
            self.assertEqual(self.outputs[-1], 0)
            self.assertEqual(c.receive(b"\x01"), b"ACK")
            c.disconnect()

    def test_fault_on_disconnect_every_phase(self):
        for count in range(3):
            c = self.build(timed=True)
            c.connect()
            c.receive(b"\x01")
            for delay in c.durations[:count]:
                self.now += delay
                c.tick()
            c.disconnect()
            self.assertEqual(c.connect(), b"FAULT")
            self.assertEqual(c.receive(b"\x01"), b"FAULT")
            self.assertEqual(self.outputs[-1], 0)

    def test_deadline(self):
        c = self.build(timed=True)
        c.connect()
        c.receive(b"\x01")
        self.now += c.limit
        self.assertEqual(c.tick(), b"FAULT")
        self.assertEqual(self.outputs[-1], 0)

    def test_settings(self):
        for key, value in (("WIND_MS", -1), ("WAIT_MS", True), ("RELEASE_MS", 0),
                           ("LIMIT_MS", 5001), ("LIMIT_MS", 1)):
            with mock.patch.object(settings, key, value), self.assertRaises(ValueError):
                self.build(timed=True)


class Radio(TestCase):
    def setUp(self):
        self.motor = []
        self.writes = []
        self.ok = False
        driver = NS(off=lambda: self.motor.append(0), drive=self.motor.append)
        bt = NS(UUID=lambda s: bytes.fromhex(s.replace("-", ""))[::-1], FLAG_WRITE=8, FLAG_READ=2, FLAG_NOTIFY=16)
        spec = importlib.util.spec_from_file_location("board_main", FW / "main.py")
        self.main = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, dict(driver=driver, bluetooth=bt, machine=NS(), pairing=NS())):
            spec.loader.exec_module(self.main)
        self.ble = mock.Mock()
        self.ble.gatts_register_services.return_value = ((2, 3),)
        self.ble.gatts_read.return_value = b"\x01"
        self.ble.gatts_write.side_effect = lambda _, value, *args: self.writes.append(value)
        self.pair = mock.Mock()
        self.pair.poll.return_value = False
        self.pair.allowed.side_effect = lambda conn: self.ok and conn == 0

    def start(self, enroll=False):
        link = self.main.Peripheral(self.ble, self.pair, b"HL-123456", enrolling=enroll, timed=not enroll)
        link.core.clock = lambda: 0
        link.irq(1, (0, 0, b""))
        link.step()
        return link

    def test_protected_both_ways(self):
        self.start()
        ((_, chars),) = self.ble.gatts_register_services.call_args.args[0]
        self.assertEqual(chars[0][1], 0x3008)
        self.assertEqual(chars[1][1], 0x0612)
        self.ble.gatts_set_buffer.assert_called_once_with(2, 2)

    def test_no_operation_in_enrollment(self):
        self.ok = True
        link = self.start(True)
        link.irq(3, (0, 2))
        link.step()
        self.assertFalse(any(self.motor))

    def test_not_queued_before_auth(self):
        link = self.start()
        link.irq(3, (0, 2))
        self.ok = True
        link.step()
        self.assertFalse(any(self.motor))
        self.assertEqual(self.writes[-1], b"TIMED")
        link.irq(3, (1, 2))
        link.irq(3, (0, 3))
        link.step()
        self.assertFalse(any(self.motor))
        link.irq(3, (0, 2))
        link.step()
        self.assertEqual(self.writes[-1], b"ACK")
        self.assertEqual(self.motor[-1], 1)
        link.irq(2, (0, 0, b""))
        self.assertEqual(self.motor[-1], 0)
        link.step()
        link.irq(1, (0, 0, b""))
        link.step()
        self.assertEqual(self.writes[-1], b"FAULT")

    def test_drop_before_pending_write(self):
        self.ok = True
        link = self.start()
        link.irq(3, (0, 2))
        self.ok = False
        link.irq(28, (0, False, False, False, 0))
        link.step()
        self.assertFalse(any(self.motor))

    def test_auth_revoked_only_one_disconnect(self):
        self.ok = True
        link = self.start()
        link.irq(3, (0, 2))
        link.step()
        self.assertEqual(self.motor[-1], 1)
        self.ok = False
        link.irq(28, (0, False, False, False, 0))
        self.assertEqual(self.motor[-1], 0)
        self.pair.poll.side_effect = lambda: (self.ble.gap_disconnect(0), False)[1]
        link.step()
        self.ble.gap_disconnect.assert_called_once_with(0)
        self.assertTrue(link.core.fault)
        self.assertFalse(link.core.connected)

    def test_startup_and_enrollment_guard(self):
        with mock.patch.object(self.main, "_serve") as serve:
            with mock.patch.object(settings, "OUTPUT_ENABLED", False):
                self.main.run()
                serve.assert_called_once_with(timed=False)
                self.main.enroll("PAIR")
                serve.assert_called_with(enrolling=True)
            with mock.patch.object(settings, "OUTPUT_ENABLED", True):
                self.main.run()
                serve.assert_called_with(timed=True)
                with self.assertRaises(ValueError):
                    self.main.enroll("PAIR")
