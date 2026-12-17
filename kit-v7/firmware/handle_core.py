"""只处理本地指令与时序。main.py 在手机通过身份检查后才转交数据。"""
import time
import settings

try:
    ticks_ms, diff = time.ticks_ms, time.ticks_diff
except AttributeError:  # CPython 电脑演示
    def ticks_ms():
        return int(time.monotonic() * 1000)

    def diff(now, then):
        return now - then


class Controller:
    def __init__(self, drive, clock=ticks_ms, enabled=False, timed=False):
        drive(0)
        if type(enabled) is not bool or type(timed) is not bool or (enabled and timed):
            raise ValueError("Choose SIM, BENCH or TIMED")
        self.drive, self.clock = drive, clock
        self.timed, self.enabled = timed, enabled or timed
        self.durations = (settings.WIND_MS, settings.WAIT_MS, settings.RELEASE_MS)
        self.limit = settings.LIMIT_MS
        if (any(type(t) is not int or t <= 0 for t in self.durations) or
                type(self.limit) is not int or not sum(self.durations) < self.limit <= 5000):
            raise ValueError("Check timing settings")
        self.fault = self.connected = self.used = False
        self.phase = None

    def connect(self):
        if not self.connected:
            self.connected, self.used = True, False
        if self.fault:
            return b"FAULT"
        return b"TIMED" if self.timed else b"BENCH" if self.enabled else b"SIM"

    def interrupt(self):
        # 有动力时，中途断开或身份失效，不能靠重连清故障。
        if self.enabled and self.phase is not None:
            self.fault = True
        self.drive(0)

    def disconnect(self):
        self.interrupt()
        self.connected = False
        self.phase = None

    def receive(self, packet):
        if not self.connected:
            return b"LOCKED"
        if self.fault:
            return b"FAULT"
        if self.phase is not None:
            return b"BUSY"
        if self.used:
            return b"USED"
        if packet != b"\x01":
            return b"BAD DATA"
        self.used = True
        self.started = self.changed = self.clock()
        self.phase = 0
        self.drive(1 if self.enabled else 0)
        return b"ACK" if self.enabled else b"SIM"

    def tick(self):
        if self.phase is None:
            return None
        now = self.clock()
        if self.fault or not 0 <= diff(now, self.started) < self.limit:
            self.interrupt()
            self.phase = None
            return b"FAULT" if self.fault else b"TIMEOUT"
        if diff(now, self.changed) < self.durations[self.phase]:
            return None
        self.phase += 1
        self.changed = now
        if self.phase == 3:
            self.drive(0)
            self.phase = None
            return b"DONE" if self.enabled else b"TEST"
        self.drive(-1 if self.enabled and self.phase == 2 else 0)
