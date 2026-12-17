"""只在桌面用 USB 串口手动调用。检查时拔掉驱动板和电机。"""
import time
import driver
import settings


def check():
    """用万用表测控制器端，不尝试从输出脚读回实际电压。"""
    driver.off()
    if settings.OUTPUT_ENABLED is not False:
        raise ValueError("Set OUTPUT_ENABLED=False and power cycle first")
    try:
        for name, pin in (("IN1", driver.in1), ("IN2", driver.in2),
                          ("ENA", driver.enable)):
            print(name, "HIGH 3s")
            pin.on()
            time.sleep_ms(3000)
            pin.off()
            print(name, "LOW 1s")
            time.sleep_ms(1000)
    finally:
        driver.off()


def jog(direction, ms, confirm):
    """空载单次点动。接好急停、固定电机、去掉绳和轮，再接电源。"""
    driver.off()
    if settings.OUTPUT_ENABLED is not False or confirm != "JOG":
        raise ValueError("Manual unloaded test only")
    if direction not in (-1, 1) or type(ms) is not int or not 20 <= ms <= 100:
        raise ValueError("direction = 1 or -1, ms = 20..100")
    try:
        driver.drive(direction)
        time.sleep_ms(ms)
    finally:
        driver.off()
