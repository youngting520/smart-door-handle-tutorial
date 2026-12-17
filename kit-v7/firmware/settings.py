# 同一组引脚和动作时间。只在空载、带载和断电手动测试通过后改为 True。
ENA = 4
IN1 = 5
IN2 = 6
OUTPUT_ENABLED = False  # False 启动模拟，True 启动独立定时待机。两种都不会开机自转。
WIND_MS = 100           # 收线
WAIT_MS = 1000          # 断使能，留出观察时间，不保证保持拉力
RELEASE_MS = 100        # 放线，实际回程需单独测量
LIMIT_MS = 1800         # 整轮超时截止，不是硬件保护
