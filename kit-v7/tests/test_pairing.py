"""模拟 ESP32-C3 NimBLE 事件，不访问蓝牙、设备文件或真实配对码。"""
import contextlib
import errno
import io
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))
import pairing

IRK = bytes(range(16))
PHONE = b"\0ABCDEF"
OUR, PEER = PHONE + b"L" * 73, PHONE + b"P" * 73
GOOD = (0, 1, 1, 1, 16)


class Radio:
    def __init__(self):
        self.on = False
        self.requests = []
        self.codes = []
        self.dropped = []

    def irq(self, callback):
        self.callback = callback

    def active(self, start=None):
        if start:
            # 启动同步回调发生在 active(True) 返回之前。
            self.irk = self.callback(29, (10, 0, b"irk"))
            if self.irk is None:
                self.callback(30, (10, b"irk", IRK))
            self.peer = self.callback(29, (2, 0, None))
            self.on = True
        elif start is False:
            self.on = False
        return self.on

    def config(self, **kwargs):
        self.options = kwargs

    def gap_pair(self, conn):
        self.requests.append(conn)

    def gap_passkey(self, *args):
        self.codes.append(args)

    def gap_disconnect(self, conn):
        self.dropped.append(conn)


class BondTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "phone.bond"
        self.now = 0
        self.radio = Radio()
        context = contextlib.ExitStack()
        self.addCleanup(context.close)
        context.enter_context(patch.object(pairing, "_FILE", str(self.file)))
        context.enter_context(patch.object(pairing.time, "ticks_ms", lambda: self.now, create=True))
        context.enter_context(patch.object(pairing.time, "ticks_diff", lambda a, b: a-b, create=True))
        context.enter_context(patch.object(pairing.os, "sync", create=True))
        context.enter_context(patch.dict(sys.modules, {"bluetooth": types.SimpleNamespace(BLE=lambda: self.radio)}))
        self.log = context.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def enroll(self):
        p = pairing.Pairing(self.radio, enrolling=True)
        self.assertEqual(self.radio.options, dict(bond=True, mitm=True, le_secure=True, io=0))
        p.connected(0)
        self.assertFalse(p.poll())
        self.assertEqual(self.radio.requests, [0])
        p.irq(31, (0, 3, 0))
        with patch.object(pairing.os, "urandom", side_effect=[b"\xff"*3, b"\0\0\x03"]):
            self.assertFalse(p.poll())
        self.assertEqual(self.radio.codes, [(0, 3, 3)])
        self.assertIn("PASSKEY 000003", self.log.getvalue())
        return p

    def store(self, p):
        for kind, value in ((1, OUR), (2, PEER)):
            self.assertTrue(p.irq(30, (kind, memoryview(PHONE), memoryview(value))))

    def enrolled(self):
        p = self.enroll()
        self.store(p)
        self.assertFalse(p.poll())
        p.irq(28, GOOD)
        self.assertFalse(p.allowed(0))
        self.assertFalse(self.file.exists())
        self.assertTrue(p.poll())
        self.assertIn("SAVED. Reset the board.", self.log.getvalue())
        self.assertFalse(p.allowed(0))
        self.radio = Radio()
        return pairing.Pairing(self.radio)

    def restore(self, p):
        p.connected(0)
        p.poll()
        self.assertFalse(p.allowed(0))
        self.assertEqual(p.irq(29, (1, 0, memoryview(PHONE))), OUR)
        p.irq(28, GOOD)
        self.assertTrue(p.allowed(0))

    def test_startup_requires_binding_and_security_support(self):
        with self.assertRaises(pairing.NotEnrolled):
            pairing.Pairing(self.radio)
        self.radio.on = True
        with self.assertRaises(ValueError):
            pairing.Pairing(self.radio, enrolling=True)
        self.radio.on = False
        self.radio.gap_passkey = None
        with self.assertRaises(ValueError):
            pairing.Pairing(self.radio, enrolling=True)
        with patch.object(pairing.settings, "OUTPUT_ENABLED", True), self.assertRaises(ValueError):
            pairing.Pairing(Radio(), enrolling=True)

    def test_enroll_persist_restore_and_disconnect(self):
        p = self.enrolled()
        self.assertEqual((self.radio.irk, self.radio.peer), (IRK, PEER))
        self.assertIsNone(p.irq(29, (2, 1, None)))
        self.assertIsNone(p.irq(29, (1, 0, b"\0XYZ123")))
        self.restore(p)
        self.assertFalse(p.allowed(1))
        p.disconnected(0)
        self.assertFalse(p.allowed(0))
        self.restore(p)
        with self.assertRaises(ValueError):
            pairing.Pairing(Radio(), enrolling=True)

    def test_reject_just_works_and_unauthenticated_or_short_key(self):
        p = self.enrolled()
        for update in ((0, 0, 1, 1, 16), (0, 1, 0, 1, 16),
                       (0, 1, 1, 0, 16), (0, 1, 1, 1, 7), GOOD):
            p.connected(0)
            if update != GOOD:
                p.irq(29, (1, 0, PHONE))
            p.irq(28, update)
            self.assertFalse(p.allowed(0))
            p.poll()
            p.disconnected(0)
        self.assertEqual(len(self.radio.dropped), 5)
        self.restore(p)
        p.irq(28, (0, 0, 0, 0, 0))
        self.assertFalse(p.allowed(0))

    def test_no_repair_or_secret_replace_even_when_already_authenticated(self):
        p = self.enrolled()
        original = self.file.read_bytes()
        for event, data in ((30, (1, PHONE, None)), (30, (2, PHONE, PEER)),
                            (31, (0, 3, 0))):
            self.restore(p)
            self.assertFalse(p.irq(event, data))
            self.assertFalse(p.allowed(0))
            self.assertIsNone(p.irq(29, (1, 0, PHONE)))
            p.irq(28, GOOD)
            self.assertFalse(p.allowed(0))
            p.poll()
            p.disconnected(0)
        self.assertEqual(self.radio.codes, [])
        self.assertEqual(self.file.read_bytes(), original)
        self.restore(p)

    def test_enroll_timeout_disconnect_and_just_works(self):
        for why in ("timeout", "disconnect", "missing code", "wrong method"):
            p = pairing.Pairing(Radio(), enrolling=True)
            p.connected(0)
            if why == "timeout":
                self.now += 60000
            elif why == "disconnect":
                p.disconnected(0)
            elif why == "missing code":
                p.irq(28, GOOD)
            else:
                p.irq(31, (0, 4, 123456))
            with self.assertRaises(ValueError):
                p.poll()
            self.assertFalse(self.file.exists())

    def test_failed_or_partial_enroll_must_never_commit(self):
        p = self.enroll()
        p.irq(28, GOOD)
        self.assertTrue(p.irq(30, (1, PHONE, OUR)))
        self.assertFalse(p.poll())
        self.assertFalse(p.irq(30, (2, b"\0XYZ123", b"\0XYZ123" + b"P"*73)))
        with self.assertRaises(ValueError):
            p.poll()
        self.assertFalse(self.file.exists())

    def test_timeout_in_service_does_not_lock_out_owner(self):
        p = self.enrolled()
        p.connected(0)
        p.poll()
        self.now += 15000
        p.poll()
        self.assertEqual(self.radio.dropped, [0])
        p.disconnected(0)
        self.restore(p)
        self.now += 60000
        p.poll()
        self.assertTrue(p.allowed(0))

    def test_phone_initiated_security_waits_for_proof(self):
        p = self.enrolled()
        p.connected(0)
        with patch.object(self.radio, "gap_pair", side_effect=OSError(errno.EALREADY, "in progress")):
            p.poll()
        self.assertFalse(p.allowed(0))
        self.assertEqual(p.irq(29, (1, 0, PHONE)), OUR)
        p.irq(28, GOOD)
        self.assertTrue(p.allowed(0))

    def test_late_security_event_does_not_beat_poll_timeout(self):
        p = self.enrolled()
        p.connected(0)
        p.irq(29, (1, 0, PHONE))
        self.now = 15001
        p.irq(28, GOOD)
        self.assertFalse(p.allowed(0))
        p.poll()
        self.assertEqual(self.radio.dropped, [0])

    def test_storage_damage_and_physical_forget(self):
        self.enrolled()
        with self.assertRaises(ValueError):
            pairing.forget("FORGET")  # radio still active
        self.radio.active(False)
        self.file.write_bytes(self.file.read_bytes()[:-1] + b"!")
        with self.assertRaises(ValueError):
            pairing.Pairing(self.radio)
        with self.assertRaises(ValueError):
            pairing.forget("yes")
        self.assertTrue(self.file.exists())
        pairing.forget("FORGET")
        self.assertFalse(self.file.exists())
        with self.assertRaises(pairing.NotEnrolled):
            pairing.Pairing(self.radio)

    def test_interrupted_write_cannot_be_loaded(self):
        p = self.enroll()
        self.store(p)
        p.irq(28, GOOD)
        with patch.object(pairing.os, "rename", side_effect=OSError("full")), self.assertRaises(OSError):
            p.poll()
        self.assertFalse(p.allowed(0))
        self.assertFalse(self.file.exists())
        with self.assertRaises(ValueError):
            pairing.Pairing(Radio())


if __name__ == "__main__":
    unittest.main()
