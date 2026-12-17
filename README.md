# 用手机蓝牙压下门把手

一块 ESP32-C3 接收手机发来的蓝牙指令，电机驱动板控制减速电机转动。卷线轮收紧牵引绳，向下拉动绑在门把手上的竹竿。锁舌缩回后，人再推开门。

**跟着视频测电机**　[直接打开配套手册第 10–13 节](kit-v7/README.md#bench)　·　[查看接线图](kit-v7/bench-wiring.svg)　·　[下载接线图 PDF](kit-v7/bench-wiring.pdf)

在手机上也可以依次打开 `kit-v7` → `README.md`，找到「10–13　测引脚、断电接线、空载点动」。第一次操作请先看第 08、09 节，确认器件规格和固件。

## 从哪一步开始

| 我想做什么 | 打开这里 |
| --- | --- |
| 从头跟做、查看材料和工具 | [完整手册](kit-v7/README.md) |
| 找视频里讲到的七个 Python 文件 | [固件目录](kit-v7/firmware) · [上传和调试顺序](kit-v7/firmware/README.md) |
| 用安卓或 iPhone 连接主控 | [nRF Connect 登记、读写和排错](kit-v7/PHONE.md) |
| 理解卷线轮、牵引绳和竹竿的安装位置 | [结构图](kit-v7/door-layout.svg) · [行程测量与验收](kit-v7/DOOR.md) |

## 先在电脑上试一次

1. [下载完整 ZIP](https://github.com/youngting520/smart-door-handle-tutorial/archive/refs/heads/main.zip)，解压后进入 `kit-v7` 文件夹。
2. 双击 `START.html` 打开离线手册。手机速查页和行程计算器也在这个目录里。
3. 在这个文件夹里打开终端。安装 Python 3 后，macOS 或 Linux 运行 `python3 try_it.py`，Windows 运行 `py -3 try_it.py`。这一步无需连接硬件。
4. 观察模拟状态从 `LOCKED` 变成 `SIM`。同一连接完成一轮后再次发送，会看到 `USED`。

## 动手前请读

这是根据早期装置重写的教学示例。电脑模拟和单元测试已运行，安卓、iPhone、主控、电机和门锁还没有一起实测。请勿将模拟结果当作实物验收。

固件默认关闭蓝牙控制的电机输出。**手动执行 `bench.jog` 仍会给电机通电。** 请先阅读手册的断电、固定电机和空载测试要求。只在获准使用、有备用通道的普通练习门上实验，保留钥匙和手动通行能力，勿用于防火门、疏散门或唯一出入口。
