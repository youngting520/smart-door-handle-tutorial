# 蓝牙拉动门把手｜V7 本地直连跟做手册

**一个现成的手机 App，配一块 ESP32-C3。** 电脑只负责安装、登记和调试。手机初次在屋内登记，之后可以在没有网络的地方就近操作。使用现成 App 即可，无需注册项目账号或开通服务器。安装 App 和下载工具时仍需取得安装包。

[手机读写速查](quick.html)　·　[安卓和 iPhone 详细操作](PHONE.md)　·　[接线图](bench-wiring.pdf)　·　[板上程序](firmware/README.md)　·　[门内安装](DOOR.md)　·　[行程计算](fit.html)

**用蓝牙直连主控。** 手机端使用 [Nordic 的 nRF Connect for Mobile](https://www.nordicsemi.com/Products/Development-tools/nRF-Connect-for-mobile)，直接读写主控提供的蓝牙数据。手机不需要编程。先连接已登记的设备，读 603 确认模式，再向 602 写入一个字节，最后重读 603。

**先在不接电机时验证绑定。** 本版是教学复现，电脑可模拟控制流程。安卓、iPhone、主控、供电、机构与门锁尚未一起实测。主控只认一台已登记手机的蓝牙凭据，不能验证实际操作者，也不限制同一手机上其他有权限的应用。保管手机、板子及 USB 接口，勿开启远程串口或分享配对文件。参考 [Android BLE 安全说明](https://developer.android.com/develop/connectivity/bluetooth/ble/ble-overview)。

**先确认门是否适合。** 只在获得许可、另有通行方式、压下内把手就能收回斜舌的普通练习门上测试。避开防火门、疏散门、唯一出入口及反锁场景。保留原钥匙、随手可脱开的绳路和独立电机断电开关，确保断电也能徒手出门。没有位置开关，程序无法检测到位或卡滞。请安排人在室内看护，不能把这套实验装置当作唯一进门方式或成品门锁。

## 01–07　先看竹竿和卷轮，再跑电脑模拟

**当年的把手是怎么加长的？** 我在山里找了一根小竹子，用红绳一圈圈缠好，接在原门把手上。沿竹竿外端往下看，连到黄色卷轮的那段细绳才是牵引绳。电机收绳时，竹竿带着把手向下转。放绳后，把手靠原有弹簧回位。

- **竹竿有多长才合适？** 先试原把手。拉力方向相近时，把系绳点向外移通常能省力，也需要多收一些绳。把转轴到绳子拉力作用线的垂直距离叫作力臂。按[第 26 段](DOOR.md)实测，换了系点就重新量行程和拉力。
- **卷轮转多少？** 假设绕线处直径 20 mm，一圈约 62.8 mm。行程 40 mm 加上松量 3 mm，总收绳量 43 mm，大约 0.68 圈。这里只演示算法，自己的数据填进[测量单](fit.html)。

解压整个包，找到同时有 `try_it.py` 和 `firmware` 文件夹的 **kit-v7** 目录。所有电脑命令都从这里执行。Windows 打开此目录，在空白处右键选「在终端中打开」，使用 PowerShell。Mac 打开终端，输入 `cd `（后有空格），把文件夹拖入，再回车。不要双击脚本。安装 [Python 3](https://www.python.org/downloads/) 时建议选 3.11 或 3.12，Windows 需有 Python Launcher 或将下文 `py -3` 换成可用的 `python`。

**Mac 终端**

```sh
python3 --version
python3 try_it.py
```

**Windows PowerShell**

```powershell
py -3 --version
py -3 try_it.py
```

这一步不用安装第三方库。电脑使用跟主控相同的 `handle_core.py`，用模拟时钟演示动作，不连接手机、串口或电机。看这几行就够了。

| 操作 | 应看到 | 说明 |
|---|---|---|
| 未验证，随后模拟认证通过 | `LOCKED` → `SIM` | 电脑假设绑定已成功，只验证后面的逻辑 |
| 用文本发 01，改用 HEX 发 01 | `BAD DATA` → `SIM` | 前者是两个字节，后者是一个 |
| 进行中再发 | `BUSY` | 不延长动作 |
| 运行至 100、1100、1200 ms | 等待、放线、`TEST` | 这是随包的演示时间，非零输出应为 0 |
| 完成后在同一连接上再发 | `USED` | 同一次连接只执行一轮 |

## 08　材料与选择条件

| 准备 | 选型或用量 |
|---|---|
| 把手与牵引 | 牵引绳、导向环、可徒手脱开的接头、尺和测力计。要复现原机延长杆，再准备一段完整无裂纹的小竹子、缠绕用的红绳和适配把手的防转夹具。长度按实测决定 |
| 主控 | 参考 [ESP32-C3-DevKitM-1](https://docs.espressif.com/projects/arduino-esp32/en/latest/boards/ESP32-C3-DevKitM-1.html) 1 块，芯片和闪存需符合下节固件要求。备一根匹配的数据线。照片中的[合宙板](https://wiki.luatos.com/chips/esp32c3/board.html)有多个版本，先查引脚与下载方式 |
| 执行部分 | 1 只带齿轮箱的有刷直流 TT 电机、适合输出轴的带槽卷轮和固定件。以[这类 3–6 V TT 电机](https://www.adafruit.com/product/3777)为例，按实际型号核对额定电压、启动与堵转电流。卷线处直径 20 mm 仅作估算，测自己的轮子 |
| 驱动 | 1 块有续流保护和散热片的 L298N 模块，支持 3.3 V 逻辑控制，ENA 可独立控制，取下 5V_EN 后明确可从 5V 口外接逻辑电源。先看[常见模块说明示例](https://handsontec.com/dataspecs/module/L298N%20Motor%20Driver.pdf)并核对自己买的板。模块规格、跳帽和接线优先于外观 |
| 供电与测量 | 主控 USB、逻辑 5 V 稳压、电机 6 V 可限流直流电源各一路。备独立直流开关、匹配电流的导线端子和过流保护、10 kΩ 电阻 1 只、万用表、绝缘夹线、支架和底板。只接成品低压输出端。先查[驱动压降与限制](https://www.st.com/resource/en/datasheet/l298.pdf)，按负载与整条线路的允许值设置限流，避免人为堵转。9 V 方电池仅出现在老照片里 |
| 手机 | 安装 nRF Connect for Mobile，备一台未登记的手机测拒绝访问。可依次验证安卓和 iPhone，换机前要在主控清除旧绑定 |

## 09　只留主控和 USB 数据线

先关掉占串口的其他工具。已装兼容 MicroPython 的也装下列工具，之后跳过擦写。参考 [esptool 5 命令](https://docs.espressif.com/projects/esptool/en/latest/esp32c3/esptool/basic-commands.html)和 [mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html)。这里把虚拟环境放在项目外，后面用同一个终端。下方安装工具时先不要接主控。

**Mac 终端**

```sh
python3 -m venv ../handle-tools
source ../handle-tools/bin/activate
```

**Windows PowerShell**　第二行只把当前终端的 Python 指向刚建的环境。

```powershell
py -3 -m venv ..\handle-tools
$env:Path = "$PWD\..\handle-tools\Scripts;$env:Path"
```

**两边通用**　先不连接板，执行下面两行。插板后再执行最后一行，对照新增端口。新开终端时要回到同一目录，重做上面的第二行并重新指定端口。

```sh
python -m pip install --prefer-binary "esptool>=5,<6" mpremote
python -m mpremote connect list
```

只选下列与你的系统相符的一条，替换示例值。后续 `"$PORT"` 保留原文即可。拔插或刷写后若端口变化要重新设置。

- Mac 示例　`PORT=/dev/cu.usbmodem101`
- Windows PowerShell 示例　`$PORT="COM5"`

读取芯片和闪存信息。这一步不擦写。如连接不成功，释放串口、检查数据线和 USB 转串口驱动，按板卡说明进入下载模式。常见方式为按住 BOOT，按下并松开 RESET，再松开 BOOT。写好后别再按住 BOOT 启动。

```sh
python -m esptool --chip esp32c3 --port "$PORT" flash-id
```

**新空白板才按此例擦写。** 先查 [MicroPython C3 下载和适用条件](https://micropython.org/download/ESP32_GENERIC_C3/)，芯片修订版 3（常显示 v0.3）或更新，至少 4 MiB 闪存。下载匹配的完整稳定版 `.bin`，不要用 `.app-bin`，放到当前目录，重命名为 `c3.bin`。已有文件或固件先按原开发方式另存，涉及加密或受管理的板卡不要按空板流程操作。未核对芯片、端口、备份或板子所属权就停在这里。下两行逐条执行，**第一行会擦除整板**。核实成功后才执行第二行。

```sh
python -m esptool --chip esp32c3 --port "$PORT" erase-flash
python -m esptool --chip esp32c3 --port "$PORT" write-flash 0x0 c3.bin
```

按 RESET，复查端口，再进交互窗口。此后文中「进串口」都是这一行。

```sh
python -m mpremote connect "$PORT" repl
```

按回车，出现 `>>>` 后只输入代码本身，逐行回车。应看到 2，导入无异常。没有提示时在**电机已断电**的前提下按 Ctrl+C。退出串口用 Ctrl+]。不要在 `>>>` 内输入 `python -m ...`。

```python
1 + 1
import bluetooth
b = bluetooth.BLE()
print(hasattr(b, 'gap_pair'), hasattr(b, 'gap_passkey'))
```

两项都要显示 `True`。这是初筛，实际还须验证 NimBLE 配对、密钥存取和重连。不要在这里调用 `b.active(True)`。配对模块需要在蓝牙启动前装好回调。

<a name="bench"></a>

## 10–13　测引脚、断电接线、空载点动

回到电脑终端，工作目录仍是 `kit-v7`。板根目录写作 `:/.`。先传四个文件并核对文件列表。

```sh
python -m mpremote connect "$PORT" fs cp firmware/settings.py firmware/driver.py firmware/boot.py firmware/bench.py :/.
python -m mpremote connect "$PORT" fs ls :/
```

1. 只留 USB，板子重新上电，进串口。在驱动板和电机均拔掉时，逐行输入 `import bench`、`bench.check()`。GPIO5、6、4 各高约 3 秒、低 1 秒，每次只量一脚，可重复运行。预期约 3.3 V 和 0 V。**接上驱动板后不再运行 check。**
2. 退出串口，全部断电。按[接线图](bench-wiring.pdf)和[固件说明第 1–3 节](firmware/README.md)逐项核对。GPIO4 → ENA 信号脚，ENA 经 10 kΩ 到 GND，GPIO5 → IN1，GPIO6 → IN2。移除 ENA 跳帽后别误连 5 V 一侧。VS、VSS 按模块资料识别。先不接电机检查待机，再断电接 OUT1、OUT2。
3. 电机固定、无轮无绳。蓝板 USB → 逻辑电源 → 电机电源，确认轴不自行转。再进串口，先输入 `import bench`。单独执行 `bench.jog(1, 60, 'JOG')`。等轴完全停稳后，单独执行 `bench.jog(-1, 60, 'JOG')`。从轴端看，画下方向 1 的箭头。**这是实际通电的单次点动**，20–100 ms，仅供裸轴检查，独立于蓝牙模拟开关。异常先关电机电源。结束先断电机，再断逻辑和 USB。

## 14–19　安装 App，登记一部手机，验证模拟动作

**14　装好应用。** 小米等安卓手机可从 [Nordic 官方 Android 发布页](https://github.com/nordicsemi/Android-nRF-Connect/releases) 或 Google Play 安装。iPhone 查阅[中国区 App Store](https://apps.apple.com/cn/app/nrf-connect-for-mobile/id1054362403)的系统兼容要求。开启蓝牙并允许附近设备或蓝牙权限，停在扫描页。[分系统操作说明](PHONE.md)里有下载、权限、读写和换机步骤。

**15　电机、驱动与电源全部断开，只给主控接 USB。** 确认 `settings.py` 里的 `OUTPUT_ENABLED = False`。用 Ctrl+] 退出串口，在电脑终端传两个模块，最后传 `main.py`。检查七个文件齐全。下面最后一条进入串口。

```sh
python -m mpremote connect "$PORT" fs cp firmware/handle_core.py firmware/pairing.py :/.
python -m mpremote connect "$PORT" fs cp firmware/main.py :/main.py
python -m mpremote connect "$PORT" fs ls :/
python -m mpremote connect "$PORT" repl
```

只接主控时，按 Ctrl+C，再按 Ctrl+D 重启程序。第一次看到 `HL-` 和六位设备号、`SIM/TEST`、`NOT PAIRED` 后等待 `>>>`。还没登记时，正常开机不会广播。若出现其他错误，先停在这里。

**16　只在室内首次登记时用串口逐行输入。** 把手机放在手边，第二行回车后有 60 秒。不要把以下命令写进开机程序。

```python
import main
main.enroll('PAIR')
```

点 Scan，按串口上的完整设备名选择 Connect。主控发起配对。把串口 `PASSKEY` 后的六位临时数字填入手机系统配对框，保留开头的零。设备号只用来找设备。见到 `SAVED. Reset the board.` 后待脚本退出，关掉残留连接，给主控断电重启。不要录下真实配对码。没有保存提示或出现意外配对方式，按[手机排错](PHONE.md)处理，不要接电机。

**17–18　回到 App 重新连接。** 展开以 `5132b601` 开头的服务。下文的三个数字取自 UUID 第一段的末尾。对照[手机速查](quick.html)。

1. 找 `5132b603`，点 Read。看到 `SIM`（`53 49 4D`）才继续。想看中间变化时可打开 Notify。
2. 找 `5132b602`，选 Write Request（有响应写入）与 HEX 或 Byte array。只填 `01`，只按一次发送。切勿选文本、定时发送或自动重试。
3. 保持连接，等几秒，再读 **603**。预期 `TEST`（`54 45 53 54`）。手机提示写入成功仅说明蓝牙写入得到了响应。看不到结果只重读状态，别补发。

**19　电机仍然断电。** 已登记的手机先断开。重启后，不开放登记，用未登记手机验证它不能取得可操作状态或触发动作。在已登记手机上关闭移动数据和 Wi-Fi，保持蓝牙开启，重新连接，确认无需再输码就能完成 `SIM → TEST`。若陌生手机也能操作、重启后丢失绑定或重新要求配对，停止测试。换手机要从室内 USB 清除主控记录，不能在门外直接换绑。

## 20–24　装卷轮，核对转向、停稳和绳路

这一步保持 `OUTPUT_ENABLED = False`。串口开启的临时调试模式只对本次启动有效，不能将点动或 `main.live` 写进启动程序。

- 全部断电，按图接回控制线、下拉、共地、逻辑电源、电机和带独立开关的电源。先断开电机开关。固定电机和卷轮，在轮缘和底座分别画一道对齐的白线。核对轴端箭头，装好护罩。首次试转不挂绳，确认轮子不蹭壳、不碰线。
- 只接 USB。用纯文本编辑器改电脑里的 `firmware/settings.py`，`OUTPUT_ENABLED = False` 保持不变。首次将 `WIND_MS` 和 `RELEASE_MS` 均改为 20，保留 `WAIT_MS = 1000`、`LIMIT_MS = 1800`。保存后从终端重传，重新启动，确认模拟模式。

```sh
python -m mpremote connect "$PORT" fs cp firmware/settings.py :/settings.py
python -m mpremote connect "$PORT" repl
```

- 手机断开，电机电源已物理切断。用 Ctrl+C、Ctrl+D 让板子重新载入设置，见到 `SIM/TEST` 后再按 Ctrl+C。看到 `>>>` **逐行**手动输入以下命令，禁止写入开机文件。

```python
import main
main.live('MOTOR')
```

- 确认串口模式 `ACK/DONE`，保持串口程序运行。先开驱动逻辑，检查待机，再合电机开关。远离轮子，开关在手边。已登记手机重新连接，读 603 确认 `BENCH`，在 602 有响应写入一次 HEX `01`，保持连接，结束后重读 603。看白线是否依次正转、停稳、反转、停止。用慢放对比，确认转动方向与计划入绳侧相符。蓝牙断开后仍在电机模式，切断电机电源并复位后才回到模拟。**收到 DONE 只代表时序走完**。
- 先切断电机电源，断开手机，再关逻辑、拔 USB。完全停稳后，按卷轮结构固定绳头，沿槽单层试铺，另一头沿切线引到导向环。轻放松一点，观察绳子会不会脱槽、碰挡边或绕轴。不要用手带着电机转，不硬扳减速箱。下次通电空转前先卸绳。
- 只上 USB、核对模拟模式、调一项、重传设置、重启、临时启用、重新连接、确认 BENCH、再发一次。时长均为正整数毫秒，三段之和严格小于整轮上限，上限不可大于 5000 ms。使能关闭没有保持力。若轮子仍在转不要换向，先断电，确认停稳所需间隔。每次记录白线起止位置。20 ms 只用来开始空转检查，空载表现不能预测带载行程或停机位置。

| 轮次 | 入绳侧与转向 | 收 / 等 / 放 ms | 换向前是否停稳 | 白线停点、偏摆或干涉 | 回执 |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

## 25–36　从门内安装到门外实测

先读[真门安装与验收](DOOR.md)，特别是第 31 段“反转前弹簧已把轮子带回去”的情况。上门还要准备尺、测力计、可靠的固定板和配套夹具、带快拆的拉绳、导向环、匹配负载的限力装置、护罩、独立低压电源和电机电源开关。延长杆按实测决定。买电机前可以先看第 26、27 段。

| 配置 | 手机读 603 | 是否能带电机 |
|---|---|---|
| `OUTPUT_ENABLED = False`，正常上电 | `SIM` | 仅走模拟流程 |
| 同上，再在 USB 串口调用 `main.live('MOTOR')` | `BENCH` | 临时通电调试，重启回到 SIM |
| 完成校准后，改为 `OUTPUT_ENABLED = True`，重传并重启 | `TIMED` | 不用电脑，等已登记手机发出指令。上电、重连均不自行转动 |
| BENCH 或 TIMED 检测到动作中断连或整轮超时 | `FAULT` | 本次启动不再接动作。先切电、卸力、检查和恢复机械起点，再现场重启 |

在电脑上运行 `python3 door_demo.py` 或 Windows 的 `py -3 door_demo.py`。会看到虚拟输出和时间，既不连手机，也不碰电机。把 `ACK` 读成“程序接下了这一轮”，`DONE` 读成“时间走完了”。一旦没开、回位不明或中途断电，先停止操作。重启会清掉故障状态，无法判断实物位置。

## 运行测试

在 `kit-v7` 目录，Mac 运行 `python3 -B -m unittest discover -s tests -v`，Windows 运行 `py -3 -B -m unittest discover -s tests -v`。这些测试使用虚拟时钟和蓝牙替身，能检查状态转换、密钥处理、断连和拒绝重复指令。它们不能证明某台真手机可配对，更不能证明某扇门能打开。
