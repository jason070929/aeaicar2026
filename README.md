# AEAI 三轮考核 · 小车主控 + 地面站

```
AEAL三轮/
├── Task6_Car/            Keil 工程（车端固件，标准库，AC6，0 error 0 warning）
│   ├── User/main.c       主调度：10ms 控制环 / 25Hz 上报 / 安全保护
│   ├── Control/          pid.c  odom.c  nav.c        ← 三轮新增
│   ├── Hardware/         wheel_encoder.c  motor.c
│   │                     protocol.c  battery.c       ← 三轮新增
│   │                     OLED.c  MyI2C.c  Serial.c  Encoder.c（二轮复用）
│   ├── System/           Timer.c（SysTick 1ms）  Delay.c（DWT 微秒）
│   └── Objects/Project.hex                           ← 已编译好，可直接烧
├── groundstation/        地面站（Python + PySide6 + pyqtgraph）
│   ├── main.py  protocol.py  run.bat  preview.png
│   └── README.md         使用教程
└── docs/
    └── 装配指南_免焊.md   零基础装配，8 步验收
```

---

## 一、先做什么（顺序别乱）

| 顺序 | 做什么 | 怎么算过关 |
|---|---|---|
| 1 | 按 `docs/装配指南_免焊.md` 买齐、装配 | 手推车能直行、轮子不晃 |
| 2 | 烧 `Objects/Project.hex`，把 `SELFTEST_MODE` 改 1 再烧一次 | 两个轮子正转 2s → 停 1s → 反转 2s |
| 3 | 接编码器，手转轮子看串口 `vL=` `vR=` | 正转正数、反转变负 |
| 4 | **标定**三个参数（见第二节） | 推车 1 米，OLED 的 X 差不多 = 1000 |
| 5 | 开航向环，手动模式跑直线 | 3 米偏 < 5cm |
| 6 | 蓝牙 + 地面站 | 点地图车能过去 |
| 7 | 5 米直线 10 次 | δ < 1.0°/5m |

---

## 二、必须先标定的三个参数（仿真替代不了）

| 参数 | 在哪 | 怎么定 |
|---|---|---|
| `ODOM_WHEEL_BASE_MM` | `Control/odom.h` | 卷尺量左右轮**中心**距，写毫米 |
| `ENC_PPM`（一米多少脉冲） | 运行时 `WheelEncoder_SetPpm()` | 推车走 2m，记 `WheelEncoder_TotalL()` 的差值 ÷ 2 |
| `MOTOR_DEADZONE` | `Hardware/motor.h` | 轮子悬空，手动从 0 加占空比，记刚开始转的值 |

默认值是按「11 线霍尔 + 1:30 减速 + 65mm 轮」算的（**1320 计数/转 → 约 6460 脉冲/米**），
**实测通常差 5~15%**，不标定的话位置会一路飘。

---

## 三、引脚分配（C8T6 / RCT6 通用）

| 功能 | 引脚 | 外设 | 说明 |
|---|---|---|---|
| 左轮编码器 | PA0 / PA1 | TIM2 编码器模式 | 4 倍频 |
| 右轮编码器 | PA6 / PA7 | TIM3 编码器模式 | 原舵机占用，三轮不用舵机 |
| 左轮 PWM | PB6 | TIM4_CH1 20kHz | 接 L298N ENA |
| 右轮 PWM | PB7 | TIM4_CH2 20kHz | 接 L298N ENB |
| 左轮方向 | PB12 / PB13 | GPIO | IN1 / IN2 |
| 右轮方向 | PB14 / PB15 | GPIO | IN3 / IN4 |
| MPU6050 | PB10 / PB11 | 软件 I2C | 沿用二轮 MyI2C |
| OLED | PB8 / PB9 | 软件 I2C | 沿用二轮 |
| 调试串口 | PA9 / PA10 | USART1 115200 | 接 CH340 |
| 蓝牙 | PA2 / PA3 | USART2 115200 | 接 HC-05 |
| EC11 | PB0 / PB1 / PB5 | GPIO | 调手动速度档 / 一键停 |
| 电池电压 | PA4 | ADC1_IN4 | 100k/10k 分压 |
| 蜂鸣器 | PA5 | GPIO | 预留 |

**为什么 1ms 时基从 TIM2 挪到 SysTick**：C8T6 只有 4 个定时器，
TIM1 的 CH2/CH3/CH4 分别被调试串口（PA9/PA10）和 USB（PA11）占了，
要做"2 路编码器 + 2 路 PWM"必须把 TIM2 让出来。SysTick 是内核自带的，不占外设。
对应的，`Delay_us` 从 SysTick 忙等改成了 **DWT 周期计数器**，两者不再打架。

---

## 四、通信协议（`Hardware/protocol.c` ↔ `groundstation/protocol.py`）

**上行 24 字节 @25Hz**：`AA 55 18 01 | seq u16 | x i32 | y i32 | yaw i16(0.1°) | v i16 | w i16(0.1°/s) | vbat u16 | crc16`

**下行 16 字节**：`AA 55 10 TYPE | tx i32 | ty i32 | param u8 | 0 | crc16`

| TYPE | 含义 | param |
|---|---|---|
| 0x10 | 去目标点 (tx, ty) | — |
| 0x11 | 手动直行 | 速度百分比 0~100 |
| 0x12 | 急停 | — |
| 0x13 | 心跳（100ms 一次） | — |

CRC16-CCITT（0x1021 / 初值 0xFFFF），C 版和 Python 版逐位一致，已互测通过。
**改协议必须两边同时改**，否则一帧都对不上。

---

## 五、安全设计（答辩可以讲这几条）

| 机制 | 行为 |
|---|---|
| 上电默认 STOP | 必须收到 PC 指令才动，不会自己跑 |
| 失联 1s 停车 | 蓝牙掉线不会失控（靠 100ms 心跳维持） |
| 低压 10.8V 停车 | 保护锂电池不过放 |
| 导航单段超时 30s | 被挡住不会一直顶着电机烧 |
| 到位自动停 | 不依赖 PC 再发停止指令 |
| EC11 按键 | 车上也能一键停 |

---

## 六、和二轮工程的关系

| 二轮文件 | 处理 |
|---|---|
| `OLED.c/h`、`OLED_Font.h` | 原样复用 |
| `MyI2C.c/h`（软 I2C） | 原样复用（PB10/PB11 接 MPU，PB8/PB9 接 OLED） |
| `encoder.c/h`（EC11 轮询） | 原样复用，改用途：调手动速度档 |
| `Serial.c/h`（USART1） | 原样复用 |
| `inv_mpu*.c`、`mpu_port.c`、`dmpKey/dmpmap` | 原样复用，**DMP 直接给 yaw** |
| `Servo.c/h` | 删除（差速转向不需要舵机） |
| `Timer.c` | 改写：TIM2 → SysTick |
| `Delay.c` | 改写：SysTick 忙等 → DWT 周期计数 |
| `main.c` | 重写：云台单环 → 分层调度（导航/轮速/执行） |

---

## 七、编译

- Keil MDK 5 + AC6（工程里已配好，`Device = STM32F103C8`）
- 打开 `Task6_Car/Project.uvprojx` → F7 编译 → F8 下载
- 当前占用：`Code=21116  RO-data=5132  RW-data=68  ZI-data=1768`（64KB Flash 用了约 33%）

**将来换 RCT6**：`Options for Target → Device` 改 `STM32F103RC`，
把 `startup_stm32f10x_md.s` 换成 `startup_stm32f10x_hd.s`，
`C/C++ → Define` 里把 `STM32F10X_MD` 改成 `STM32F10X_HD`（当前工程没显式定义，
若 Keil 报错就按这个加）。**引脚和源码一行都不用动。**
