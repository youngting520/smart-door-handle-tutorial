# 每次启动都先关闭电机。boot.py 不启动蓝牙，不恢复上一轮动作。
import driver
driver.off()
