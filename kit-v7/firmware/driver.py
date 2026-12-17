"""L298N 的 A 路。必须拆掉 ENA 跳帽，ENA 对地加外部下拉。"""
from machine import Pin
from settings import ENA, IN1, IN2

# 先关使能，再碰方向脚。硬复位到 Python 启动之间靠物理下拉。
enable = Pin(ENA, Pin.OUT, value=0)
if ENA == IN1 or ENA == IN2 or IN1 == IN2:
    raise ValueError("ENA, IN1 and IN2 must be different")
in1 = Pin(IN1, Pin.OUT, value=0)
in2 = Pin(IN2, Pin.OUT, value=0)


def off():
    enable.off()
    in1.off()
    in2.off()


def drive(direction):
    off()
    if direction == 0:
        return
    if direction not in (1, -1):
        raise ValueError("direction")
    (in1 if direction == 1 else in2).on()
    enable.on()
