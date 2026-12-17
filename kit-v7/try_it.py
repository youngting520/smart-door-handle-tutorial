"""电脑演示。只在内存里模拟通过绑定检查后的连接。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "firmware"))
from handle_core import Controller


def demo():
    now = 0
    outputs = []
    c = Controller(outputs.append, clock=lambda: now)
    print("电脑模拟｜未接手机、电机或主控，不演示真实配对")
    print("未验证的连接", c.receive(b"\x01").decode())
    print("假设绑定验证通过", c.connect().decode())
    print("误用文本 01", c.receive(b"01").decode())
    print("HEX 01", c.receive(b"\x01").decode())
    print("中间再按一次", c.receive(b"\x01").decode())
    for step, label in zip(c.durations, ("等待", "放线", "结束")):
        now += step
        msg = c.tick()
        print(now, "ms", label, msg.decode() if msg else "")
    print("本次连接再次申请", c.receive(b"\x01").decode())
    assert not any(outputs)
    print("非零驱动输出次数", sum(bool(x) for x in outputs))


if __name__ == "__main__":
    demo()
