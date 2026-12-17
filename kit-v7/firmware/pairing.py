"""单台手机的 NimBLE 绑定。串口登记仅保存凭据，重启后才能操作。

事件 28..31 见 https://docs.micropython.org/en/v1.27.0/library/bluetooth.html
本机 IRK 和重复配对行为见 MicroPython v1.27.0 extmod/nimble/modbluetooth_nimble.c
密钥类型、恢复流程见 esp-nimble nimble/host/include/host/ble_store.h 和 src/ble_sm.c。
"""
import errno
import hashlib
import os
import time
import settings

_FILE = "/phone.bond"
_OUR, _PEER, _IRK = 1, 2, 10  # ESP32 NimBLE，两份同一手机的记录和本机 IRK


class NotEnrolled(ValueError):
    pass


def _exists(name):
    try:
        os.stat(name)
        return True
    except OSError as e:
        if e.args[0] != errno.ENOENT:
            raise
        return False


def _load(path):
    # 两份 NimBLE 记录均以同一 ble_addr_t 开头，其他字段保留原始格式。
    # 摘要用于发现意外损坏，不能防止有人通过物理接口读取或改写闪存。
    with open(path, "rb") as f:
        data = f.read(512)
    raw = data[:-32]
    size = (len(raw) - 18) // 2
    if (raw[:2] != b"B7" or not 32 <= size <= 160 or len(raw) != 18 + size * 2
            or hashlib.sha256(raw).digest() != data[-32:]
            or raw[18:25] != raw[18+size:25+size]):
        raise ValueError("Damaged phone bond")
    return {_IRK: raw[2:18], _OUR: raw[18:18+size], _PEER: raw[18+size:]}


def _save(records):
    raw = b"B7" + records[_IRK] + records[_OUR] + records[_PEER]
    tmp = _FILE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(raw + hashlib.sha256(raw).digest())
    os.sync()
    if _load(tmp) != records:
        raise ValueError("Cannot verify phone bond")
    os.rename(tmp, _FILE)
    os.sync()
    if _load(_FILE) != records:
        raise ValueError("Cannot verify phone bond")


def forget(confirm):
    """电机断电、关闭 BLE 后，仅供室内 USB 交互窗口清除绑定。"""
    import bluetooth
    if confirm != "FORGET" or settings.OUTPUT_ENABLED is not False or bluetooth.BLE().active():
        raise ValueError("Stop BLE, set OUTPUT_ENABLED=False and confirm FORGET")
    for name in (_FILE, _FILE + ".tmp"):
        if _exists(name):
            os.remove(name)
    os.sync()


def _passkey():
    # 仅在射频已开启时调用硬件随机源。拒绝采样，保留前导零。
    while True:
        code = int.from_bytes(os.urandom(3), "big") & 0xfffff
        if code < 1000000:
            return code


class Pairing:
    def __init__(self, ble, enrolling=False):
        if (ble.active() or not callable(getattr(ble, "gap_passkey", None))
                or not callable(getattr(ble, "gap_pair", None))):
            raise ValueError("Need inactive BLE with NimBLE pairing support")
        if _exists(_FILE + ".tmp"):
            raise ValueError("Incomplete bond. Inspect and forget locally")
        if enrolling:
            if settings.OUTPUT_ENABLED is not False or _exists(_FILE):
                raise ValueError("Disable output and remove old bond first")
            self.records = {}
        else:
            if not _exists(_FILE):
                raise NotEnrolled("Enroll phone over USB first")
            self.records = _load(_FILE)
        self.ble = ble
        self.enrolling = enrolling
        self.conn = None
        self.denied = self.secure = self.irk_ready = False
        # active(True) 内部已请求本机 IRK 并枚举手机记录，须先安装回调。
        ble.irq(self.irq)
        try:
            ble.active(True)
            if not self.irk_ready or self.denied:
                raise ValueError("NimBLE secret storage callbacks unavailable")
            ble.config(bond=True, mitm=True, le_secure=True, io=0)  # DisplayOnly
        except BaseException:
            ble.active(False)
            raise
        self.start = time.ticks_ms()

    def _expired(self):
        return not 0 <= time.ticks_diff(time.ticks_ms(), self.start) < (60000 if self.enrolling else 15000)

    def connected(self, conn):
        if self.conn is not None:
            self.denied = True
            return
        self.conn = conn
        self.started = self.requested = self.displayed = False
        self.secure = self.restored = self.closing = False
        if not self.enrolling:
            self.denied = False
            self.start = time.ticks_ms()

    def disconnected(self, conn):
        if self.conn == conn:
            self.conn = None
            self.secure = False
            self.denied = self.enrolling  # 一次登记窗口只接受一次连接

    def allowed(self, conn):
        return (conn is not None and conn == self.conn and not self.enrolling
                and self.secure and self.restored and not self.denied)

    def _get(self, kind, index, key):
        value = self.records.get(kind)
        if value is None or self.denied or index != 0:
            return None
        if key is None:
            return value if kind == _PEER else None
        if bytes(key) != (b"irk" if kind == _IRK else value[:7]):
            return None
        if kind == _IRK:
            self.irk_ready = True
        if kind == _OUR and self.conn is not None:
            self.restored = True  # 当前连接按指定身份查过本机保存的长期密钥
        return value

    def _set(self, kind, key, value):
        # 不执行运行时请求的删除、重新登记或替换，连同本次恢复资格一起撤回。
        if self.enrolling and not self.denied and value and key:
            if kind == _IRK and not self.irk_ready and len(value) == 16 and bytes(key) == b"irk":
                self.records[kind] = bytes(value)
                self.irk_ready = True
                return True
            if (kind in (_OUR, _PEER) and self.conn is not None and self.displayed
                    and len(key) == 7 and 32 <= len(value) <= 160 and kind not in self.records):
                record = bytes(value)
                other = self.records.get(_OUR if kind == _PEER else _PEER, record)
                if record[:7] == bytes(key) == other[:7] and len(record) == len(other):
                    self.records[kind] = record
                    return True
        self.denied = True
        return False

    def irq(self, event, data):
        if event == 29:
            return self._get(*data)
        if event == 30:
            return self._set(*data)
        if self.conn is None or data[0] != self.conn or self.denied:
            return
        if event == 31:
            if not self.enrolling or data[1] != 3 or self.requested or self.displayed:
                self.denied = True
            else:
                self.requested = True
        elif event == 28:
            _, encrypted, authenticated, bonded, size = data
            verified = self.displayed if self.enrolling else self.restored
            self.secure = bool(verified and encrypted and authenticated and bonded and size == 16
                               and (self.secure or not self._expired()))
            if not self.secure:
                self.denied = True

    def poll(self):
        """登记完成只返回 True。普通未认证连接失败后断开，不删除保存的绑定。"""
        if self.enrolling and (self.denied or self._expired()):
            raise ValueError("Enrollment failed or timed out")
        if self.conn is None or self.closing:
            return False
        if self.secure and not self.denied:
            if self.enrolling and len(self.records) == 3:
                self.closing = True
                _save(self.records)
                print("SAVED. Reset the board.")
                return True
            return False
        if not self.enrolling and self._expired():
            self.denied = True
        if self.denied:
            self.closing = True
            self.ble.gap_disconnect(self.conn)
            return False
        try:
            if self.requested:
                self.requested = False
                self.started = self.displayed = True
                code = _passkey()
                print("PASSKEY %06d" % code)
                self.ble.gap_passkey(self.conn, 3, code)
            elif not self.started and not self.restored:
                self.started = True
                self.ble.gap_pair(self.conn)
        except OSError as exc:
            # 手机可能已主动启动安全过程。仍需等完整的认证回调，不凭返回码授权。
            if self.displayed or not exc.args or exc.args[0] != errno.EALREADY:
                self.denied = True
        return False
