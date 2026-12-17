"""本地 BLE 外设。登记和驱动分开，开机、连接和读取均不发起动作。"""
import driver
driver.off()

import binascii
import bluetooth
import machine
import time
import pairing
import settings
from handle_core import Controller

SERVICE = bluetooth.UUID("5132b601-b229-4dbe-8be7-76effb68cf29")
WRITE = bluetooth.UUID("5132b602-b229-4dbe-8be7-76effb68cf29")
STATUS = bluetooth.UUID("5132b603-b229-4dbe-8be7-76effb68cf29")
CONNECT, DISCONNECT, WRITE_EVENT = 1, 2, 3
# extmod/modbluetooth.h 的 NimBLE 标志。部分 MicroPython 只导出基础常量。
SECURE_READ = 0x0200 | 0x0400
SECURE_WRITE = 0x1000 | 0x2000


class Peripheral:
    def __init__(self, ble, pair, name, enrolling=False, enabled=False, timed=False):
        self.ble, self.pair, self.enrolling = ble, pair, enrolling
        self.conn = self.pending = None
        self.lost = self.failed = False
        self.core = Controller(self.move, enabled=enabled, timed=timed)
        chars = ((WRITE, bluetooth.FLAG_WRITE | SECURE_WRITE),
                 (STATUS, bluetooth.FLAG_READ | bluetooth.FLAG_NOTIFY | SECURE_READ))
        ((self.rx, self.tx),) = ble.gatts_register_services(((SERVICE, chars),))
        # 多接收一字节，避免长指令被截成 01。
        ble.gatts_set_buffer(self.rx, 2)
        self.adv = b"\x02\x01\x06" + bytes((len(name) + 1, 9)) + name
        self.resp = b"\x11\x07" + bytes(SERVICE)
        ble.irq(self.irq)
        self.advertise()

    def advertise(self):
        self.ble.gatts_write(self.tx, b"PAIR" if self.enrolling else b"LOCKED")
        self.ble.gap_advertise(100000, self.adv, resp_data=self.resp)

    def allowed(self):
        return (not self.enrolling and not self.lost and not self.failed
                and self.conn is not None and self.pair.allowed(self.conn))

    def move(self, direction):
        if not direction or not self.allowed():
            driver.off()
            return
        driver.drive(direction)
        if not self.allowed():
            driver.off()

    def irq(self, event, data):
        try:
            if event in (28, 29, 30, 31):
                result = self.pair.irq(event, data)
                if self.core.connected and not self.allowed():
                    self.core.interrupt()
                    self.pending = None
                return result
            if event == CONNECT:
                if self.conn is not None or self.lost:
                    self.ble.gap_disconnect(data[0])
                else:
                    self.conn = data[0]
                    self.pair.connected(self.conn)
            elif event == DISCONNECT and data[0] == self.conn:
                self.lost = True
                self.core.interrupt()
                self.pending = None
                self.pair.disconnected(self.conn)
            elif event == WRITE_EVENT and data[0] == self.conn and data[1] == self.rx:
                # 身份检查通过且已进入本会话之后才收命令，不能缓存配对前的写入。
                if self.core.connected and self.allowed() and self.pending is None:
                    self.pending = self.ble.gatts_read(self.rx)
        except BaseException:
            driver.off()
            self.failed = True

    def report(self, message):
        if message and self.allowed():
            # 读回最近状态，同时仅向已订阅的连接发送通知。
            self.ble.gatts_write(self.tx, message, True)

    def step(self):
        if self.failed:
            raise RuntimeError("BLE security or event failure")
        if self.lost:
            self.core.disconnect()
            self.pending = self.conn = None
            self.lost = False
            if not self.enrolling:
                self.advertise()
        if self.pair.poll():
            return True
        if not self.allowed():
            if self.core.connected:
                self.core.disconnect()
                self.pending = None
            return False
        if not self.core.connected:
            self.report(self.core.connect())
        if self.pending is not None:
            packet = self.pending
            self.pending = None
            if self.allowed():
                self.report(self.core.receive(packet))
        self.report(self.core.tick())
        return False


def _serve(enrolling=False, enabled=False, timed=False):
    driver.off()
    name = b"HL-" + binascii.hexlify(machine.unique_id()[-3:]).upper()
    print(name.decode(), "PAIR" if enrolling else "TIMED" if timed else "ACK/DONE" if enabled else "SIM/TEST")
    ble = bluetooth.BLE()
    try:
        pair = pairing.Pairing(ble, enrolling=enrolling)
        link = Peripheral(ble, pair, name, enrolling, enabled, timed)
        watchdog = None
        while True:
            if (enabled or timed) and watchdog is None and link.allowed():
                watchdog = machine.WDT(timeout=2000)
            if link.step() and enrolling:
                return
            if watchdog:
                watchdog.feed()
            time.sleep_ms(5)
    finally:
        driver.off()
        if ble.active():
            ble.active(False)


def run():
    driver.off()
    if type(settings.OUTPUT_ENABLED) is not bool:
        raise ValueError("OUTPUT_ENABLED must be True or False")
    try:
        _serve(timed=settings.OUTPUT_ENABLED)
    except pairing.NotEnrolled:
        print("NOT PAIRED. USB setup required. Keep motor power OFF.")


def enroll(confirm):
    """只在电机物理断电、USB 连接主控的首次登记时调用。"""
    driver.off()
    if confirm != "PAIR" or settings.OUTPUT_ENABLED is not False:
        raise ValueError("Keep OUTPUT_ENABLED=False and confirm PAIR")
    _serve(enrolling=True)


def live(confirm):
    """先切断电机电源、断开手机，仅在 USB 串口手动进入临时模式。"""
    driver.off()
    if confirm != "MOTOR" or settings.OUTPUT_ENABLED is not False:
        raise ValueError("Keep OUTPUT_ENABLED=False and confirm MOTOR")
    try:
        _serve(enabled=True)
    finally:
        driver.off()
        machine.reset()


if __name__ == "__main__":
    run()
