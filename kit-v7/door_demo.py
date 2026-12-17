"""电脑模拟同一份计时程序。无蓝牙、无密钥、无硬件输出。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "firmware"))
from handle_core import Controller


def demo():
    now, outputs = 0, []
    c = Controller(outputs.append, clock=lambda: now, timed=True)

    def show(reply):
        action = {1: "收绳", 0: "关驱动", -1: "放绳"}[outputs[-1]]
        print("%5d ms  %s  %s" % (now, action, reply.decode() if reply else ""))

    print("电脑模拟｜虚拟时钟和引脚，假设已通过本机手机绑定检查")
    show(c.connect())
    show(c.receive(b"\x01"))
    for delay in c.durations:
        now += delay
        show(c.tick())
    assert outputs[-4:] == [1, 0, -1, 0]
    print("DONE 只表示计时结束。现场还要检查绳子、把手、斜舌。")
    for case in ("中途断开蓝牙", "时钟跳到整轮上限"):
        example = Controller(outputs.append, clock=lambda: now, timed=True)
        example.connect()
        example.receive(b"\x01")
        if case == "中途断开蓝牙":
            example.disconnect()
        else:
            now += example.limit
            example.tick()
            example.disconnect()
        assert outputs[-1] == 0
        print(case, "重连读到", example.connect().decode(), "输出已关")


if __name__ == "__main__":
    demo()
