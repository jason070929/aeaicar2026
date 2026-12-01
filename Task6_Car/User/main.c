/* ============================================================
 *  AEAI 具身智能部  无人机方向  嵌软组
 *  三轮考核：地面小车 + 地面站 遥控系统   —— 车端主程序
 *
 *  ------------------------------------------------------------
 *  程序怎么跑起来（三层结构，从上往下）
 *
 *      导航层  nav.c     目标点 -> 想要的速度 v、角速度 w
 *      轮速层  本文件     v、w  -> 左右轮目标线速度 -> 速度 PID -> 占空比
 *      执行层  motor.c   占空比 -> L298N -> 电机
 *
 *      反馈：编码器测实际速度（闭环），MPU6050 测航向（纠偏）
 *
 *  ------------------------------------------------------------
 *  10ms 控制节拍干什么（顺序不能换）
 *      1. 读编码器  -> 得到两轮这 10ms 的脉冲增量和实际速度
 *      2. 读 MPU6050 -> 得到航向 yaw
 *      3. 算里程计  -> 得到 x、y
 *      4. 决定 v、w （停车 / 手动直行 / 导航）
 *      5. v、w 换算成左右轮目标速度
 *      6. 两个速度 PID -> 两路占空比
 *      7. 输出到 L298N
 *
 *  ------------------------------------------------------------
 *  安全设计（答辩可以讲）
 *      · 上电默认 STOP，必须收到 PC 指令才动
 *      · 失联 1s 自动停车（蓝牙掉线不会失控跑飞）
 *      · 电池低于 10.8V 报警停车（保护电池）
 *      · 导航单段超时 30s 自动停（被挡住不会一直顶）
 *      · 导航到位后自动停，不依赖 PC 再发一次停止
 * ============================================================ */

#include "stm32f10x.h"
#include <math.h>
#include "OLED.h"
#include "Serial.h"
#include "Timer.h"
#include "Delay.h"
#include "MyI2C.h"
#include "Encoder.h"
#include "inv_mpu.h"
#include "inv_mpu_dmp_motion_driver.h"
#include "wheel_encoder.h"
#include "motor.h"
#include "battery.h"
#include "protocol.h"
#include "pid.h"
#include "odom.h"
#include "nav.h"

/* ============================================================
 *  现场调参区：只动这里
 * ============================================================ */

/* 自检模式：
 *   0 = 正常跑车（默认）
 *   1 = 电机自检：两个轮子慢速正转 2s、停 1s、反转 2s，循环。
 *       第一次接线后先烧这个，确认转向和接线对了再改回 0。 */
#define SELFTEST_MODE        0

#define CTRL_PERIOD_MS       10      /* 控制环周期 */
#define REPORT_PERIOD_MS     40      /* 上报周期 25Hz */
#define DISP_PERIOD_MS       100     /* OLED 刷新 */
#define DEBUG_PERIOD_MS      500     /* 调试串口打印 */

#define LINK_TIMEOUT_MS      1000    /* 超过这么久没收到命令就停车 */

#define MANUAL_VMAX_MMS      500.0f  /* 手动模式 100% 对应的速度 */
#define HEADING_KP           3.5f    /* 手动直行时的航向保持 P */
#define HEADING_W_MAX        30.0f   /* 航向保持最大修正角速度 */

#define DMP_HZ               50
#define Q30                  1073741824.0f
#define DEG2RAD              (3.1415926f / 180.0f)

/* 轮速 PID 参数（先按这套跑，抖了调小 kp，跟不上调大 kp） */
#define SPEED_KP             3.2f
#define SPEED_KI             0.35f
#define SPEED_KD             0.05f

/* ---- 运行模式 ---- */
#define MODE_STOP            0
#define MODE_MANUAL          1
#define MODE_GOTO            2

/* ============================================================
 *  全局状态
 * ============================================================ */
static uint8_t  g_mode      = MODE_STOP;
static uint8_t  g_manualPct = 0;          /* 手动速度百分比 0~100 */
static float    g_manualYaw = 0.0f;       /* 手动直行时锁定的航向 */
static uint8_t  g_dmpOk     = 0;
static uint8_t  g_haveYaw   = 0;
static float    g_yaw       = 0.0f;
static uint16_t g_vbat      = 12000;
static uint8_t  g_lowBat    = 0;
static uint8_t  g_linkLost  = 0;

static PID pidL;
static PID pidR;

/* ============================================================
 *  小工具
 * ============================================================ */
static float Wrap180(float deg)
{
    while (deg > 180.0f) {
        deg -= 360.0f;
    }
    while (deg < -180.0f) {
        deg += 360.0f;
    }
    return deg;
}

static float ClampF(float v, float lo, float hi)
{
    if (v > hi) {
        return hi;
    }
    if (v < lo) {
        return lo;
    }
    return v;
}

/* 调试串口打印一个整数（不用 printf，省 flash 也省栈） */
static void PrintInt(int32_t v)
{
    char    buf[12];
    uint8_t n = 0;
    uint8_t neg = 0;

    if (v < 0) {
        neg = 1;
        v = -v;
    }
    do {
        buf[n] = (char)('0' + (uint8_t)(v % 10));
        v /= 10;
        n++;
    } while (v != 0 && n < 11U);

    if (neg) {
        Serial_SendByte('-');
    }
    while (n > 0U) {
        n--;
        Serial_SendByte((uint8_t)buf[n]);
    }
}

static const char *NavStateText(void)
{
    switch (Nav_GetState()) {
    case NAV_TURN:  return "TURN ";
    case NAV_DRIVE: return "DRIVE";
    case NAV_DONE:  return "DONE ";
    case NAV_IDLE:  return "IDLE ";
    default:        return "?    ";
    }
}

static const char *ModeText(void)
{
    switch (g_mode) {
    case MODE_MANUAL: return "MAN ";   /* 固定 4 字符，避免上一帧残留 */
    case MODE_GOTO:   return "GOTO";
    default:          return "STOP";
    }
}

/* ============================================================
 *  DMP 初始化（沿用二轮代码，参数一致）
 * ============================================================ */
static uint8_t DMP_Init(void)
{
    MyI2C_Init();

    if (mpu_init() != 0) {
        return 0;
    }
    mpu_set_sensors(INV_XYZ_GYRO | INV_XYZ_ACCEL);
    mpu_configure_fifo(INV_XYZ_GYRO | INV_XYZ_ACCEL);
    mpu_set_gyro_fsr(2000);
    mpu_set_accel_fsr(2);
    mpu_set_lpf(42);
    mpu_set_sample_rate(200);

    if (dmp_load_motion_driver_firmware() != 0) {
        return 0;
    }
    dmp_set_orientation(0x88);                  /* 必须是 0x88，不是 0 */

    if (dmp_enable_feature(DMP_FEATURE_6X_LP_QUAT | DMP_FEATURE_GYRO_CAL) != 0) {
        return 0;
    }
    if (dmp_set_fifo_rate(DMP_HZ) != 0) {
        return 0;
    }
    if (mpu_set_dmp_state(1) != 0) {
        return 0;
    }
    return 1;
}

static uint8_t DMP_ReadYaw(float *yaw)
{
    short         gyro[3], accel[3], sensors;
    unsigned char more;
    long          quat[4];
    unsigned long timestamp;
    float         q0, q1, q2, q3;

    if (dmp_read_fifo(gyro, accel, quat, &timestamp, &sensors, &more) != 0) {
        return 0;
    }
    if ((sensors & INV_WXYZ_QUAT) == 0) {
        return 0;
    }

    q0 = (float)quat[0] / Q30;
    q1 = (float)quat[1] / Q30;
    q2 = (float)quat[2] / Q30;
    q3 = (float)quat[3] / Q30;

    *yaw = atan2f(2.0f * q1 * q2 + 2.0f * q0 * q3,
                  -2.0f * q2 * q2 - 2.0f * q3 * q3 + 1.0f) * 57.29578f;
    return 1;
}

/* ============================================================
 *  OLED 显示（4 行 x 16 字符）
 * ============================================================ */
static void Display_Update(void)
{
    uint16_t vbat = g_vbat;

    /* 第 1 行：坐标 */
    OLED_ShowString(1, 1, "X");
    OLED_ShowSignedNum(1, 2, (int32_t)Odom_X(), 6);
    OLED_ShowString(1, 9, "Y");
    OLED_ShowSignedNum(1, 10, (int32_t)Odom_Y(), 6);

    /* 第 2 行：航向、速度、模式 */
    OLED_ShowString(2, 1, "H");
    OLED_ShowSignedNum(2, 2, (int32_t)g_yaw, 4);
    OLED_ShowString(2, 7, "V");
    OLED_ShowSignedNum(2, 8, (int32_t)WheelEncoder_SpeedAvg(), 4);
    OLED_ShowString(2, 13, (char *)ModeText());

    /* 第 3 行：导航状态 */
    OLED_ShowString(3, 1, "NAV");
    OLED_ShowString(3, 5, (char *)NavStateText());

    /* 第 4 行：电压 + 链路 */
    OLED_ShowNum(4, 1, (uint32_t)(vbat / 1000U), 2);
    OLED_ShowString(4, 3, ".");
    OLED_ShowNum(4, 4, (uint32_t)((vbat % 1000U) / 100U), 1);
    OLED_ShowString(4, 5, "V");
    if (g_lowBat) {
        OLED_ShowString(4, 7, "LOWBAT");
    } else if (g_linkLost) {
        OLED_ShowString(4, 7, "NOLINK");
    } else {
        OLED_ShowString(4, 7, "OK    ");
    }
}

/* ============================================================
 *  处理 PC 下发的命令
 * ============================================================ */
static void HandleCommand(void)
{
    uint8_t type = 0;
    int32_t tx = 0;
    int32_t ty = 0;
    uint8_t param = 0;

    while (Protocol_PollCommand(&type, &tx, &ty, &param)) {
        switch (type) {
        case CMD_GOTO:
            PID_Reset(&pidL);
            PID_Reset(&pidR);
            Nav_Start((float)tx, (float)ty,
                      Odom_X(), Odom_Y(), g_yaw);
            g_mode = MODE_GOTO;
            break;

        case CMD_MANUAL:
            if (param > 100U) {
                param = 100U;
            }
            g_manualPct = param;
            g_manualYaw = g_yaw;        /* 以当前航向为直行基准 */
            PID_Reset(&pidL);
            PID_Reset(&pidR);
            g_mode = MODE_MANUAL;
            break;

        case CMD_STOP:
        default:
            g_mode = MODE_STOP;
            Nav_Stop();
            Motor_Brake();
            PID_Reset(&pidL);
            PID_Reset(&pidR);
            break;

        case CMD_HEARTBEAT:
            /* 心跳只用来刷新 LinkTick，不动状态 */
            break;
        }
    }
}

/* ============================================================
 *  10ms 控制环
 * ============================================================ */
static void Control_Step(void)
{
    int16_t dL, dR;
    float   yawLocal;
    float   tv = 0.0f;
    float   tw = 0.0f;
    float   vL, vR;
    int16_t dutyL, dutyR;

    /* ---- 1. 编码器 ---- */
    WheelEncoder_Update();
    dL = WheelEncoder_DeltaL();
    dR = WheelEncoder_DeltaR();

    /* ---- 2. 航向 ---- */
    if (g_dmpOk && DMP_ReadYaw(&yawLocal)) {
        g_yaw     = yawLocal;
        g_haveYaw = 1;
    }

    /* ---- 3. 里程计 ---- */
    Odom_Update(dL, dR, g_yaw, WheelEncoder_GetPpm());

    /* ---- 4. 决定 v、w ---- */
    if (g_lowBat || g_linkLost) {
        g_mode = MODE_STOP;
        Nav_Stop();
    }

    switch (g_mode) {
    case MODE_GOTO:
        Nav_Update(Odom_X(), Odom_Y(), g_yaw);
        tv = Nav_V();
        tw = Nav_W();
        if (Nav_GetState() == NAV_DONE) {
            tv = 0.0f;
            tw = 0.0f;
        }
        break;

    case MODE_MANUAL: {
        float herr;
        tv = MANUAL_VMAX_MMS * (float)g_manualPct / 100.0f;
        herr = Wrap180(g_manualYaw - g_yaw);
        tw = ClampF(herr * HEADING_KP, -HEADING_W_MAX, HEADING_W_MAX);
        break;
    }

    case MODE_STOP:
    default:
        tv = 0.0f;
        tw = 0.0f;
        break;
    }

    /* ---- 5. v、w -> 左右轮目标线速度 ----
     * 差速运动学：转弯时外侧轮快、内侧轮慢
     *   vL = v - w * (L/2)，vR = v + w * (L/2)（w 换成 rad/s） */
    {
        float halfBase = ODOM_WHEEL_BASE_MM * 0.5f;
        float dw = tw * DEG2RAD;            /* deg/s -> rad/s */
        vL = tv - dw * halfBase;
        vR = tv + dw * halfBase;
    }

    /* ---- 6. 速度 PID ---- */
    if (g_mode == MODE_STOP) {
        PID_Reset(&pidL);
        PID_Reset(&pidR);
        Motor_Stop();
        return;
    }

    dutyL = (int16_t)PID_Update(&pidL, vL, WheelEncoder_SpeedL(),
                                (float)CTRL_PERIOD_MS / 1000.0f);
    dutyR = (int16_t)PID_Update(&pidR, vR, WheelEncoder_SpeedR(),
                                (float)CTRL_PERIOD_MS / 1000.0f);

    /* 原地转向时两轮反向，占空比很小，容易卡在死区，
     * 这里给一个下限保证能转起来 */
    if (tv == 0.0f) {
        if (dutyL > 0 && dutyL < 120)  { dutyL = 120; }
        if (dutyL < 0 && dutyL > -120) { dutyL = -120; }
        if (dutyR > 0 && dutyR < 120)  { dutyR = 120; }
        if (dutyR < 0 && dutyR > -120) { dutyR = -120; }
    }

    /* ---- 7. 输出 ---- */
    Motor_SetDuty(dutyL, dutyR);
}

/* ============================================================
 *  电机自检：不接串口也能确认接线正确
 * ============================================================ */
#if (SELFTEST_MODE == 1)
static void SelfTest_Step(uint32_t now)
{
    uint32_t phase = (now / 3000U) % 4U;     /* 每 3 秒一个阶段 */
    int16_t  duty;

    switch (phase) {
    case 0:  duty =  300; break;             /* 正转 */
    case 1:  duty =    0; break;             /* 停 */
    case 2:  duty = -300; break;             /* 反转 */
    default: duty =    0; break;
    }

    Motor_SetDuty(duty, duty);

    OLED_ShowString(1, 1, "SELFTEST        ");
    OLED_ShowString(2, 1, "DUTY ");
    OLED_ShowSignedNum(2, 6, duty, 4);
    OLED_ShowString(3, 1, "L1 PB6 PB12/13  ");
    OLED_ShowString(4, 1, "R2 PB7 PB14/15  ");
}
#endif

/* ============================================================
 *  主函数
 * ============================================================ */
int main(void)
{
    uint32_t now;
    uint32_t lastPoll  = 0;
    uint32_t lastCtrl  = 0;
    uint32_t lastRep   = 0;
    uint32_t lastDisp  = 0;
    uint32_t lastDebug = 0;
    uint32_t lastBat   = 0;
    uint32_t lastRetry = 0;

    Timer_Init();                /* SysTick 1ms 时基 */
    Serial_Init();               /* USART1 调试口 */
    Protocol_Init();             /* USART2 蓝牙 */

    WheelEncoder_Init();
    Motor_Init();
    Battery_Init();
    Encoder_Init();              /* EC11 旋钮（调手动速度档） */

    OLED_Init();
    OLED_Clear();
    OLED_ShowString(1, 1, "AEAI CAR v3     ");
    OLED_ShowString(2, 1, "DMP LOADING...  ");
    Serial_SendString("\r\n=== AEAI Car v3 ===\r\n");

    PID_Init(&pidL, SPEED_KP, SPEED_KI, SPEED_KD, -1000.0f, 1000.0f);
    PID_Init(&pidR, SPEED_KP, SPEED_KI, SPEED_KD, -1000.0f, 1000.0f);
    Nav_Init();
    Odom_Reset();

    g_dmpOk = DMP_Init();
    if (g_dmpOk) {
        Serial_SendString("DMP init OK\r\n");
    } else {
        OLED_ShowString(2, 1, "DMP INIT FAIL   ");
        OLED_ShowString(3, 1, "check PB10/PB11 ");
        Serial_SendString("DMP init FAILED\r\n");
    }
    OLED_Clear();

    g_mode     = MODE_STOP;
    g_vbat     = Battery_ReadMv();
    g_manualYaw = 0.0f;

    while (1) {
        now = Timer_GetTick();

        /* ---- EC11 1ms 轮询：转一格手动速度 ±1% ---- */
        if ((uint32_t)(now - lastPoll) >= 1U) {
            int16_t steps;

            lastPoll = now;
            Encoder_Poll();
            steps = Encoder_GetSteps();
            if (steps != 0 && g_mode == MODE_MANUAL) {
                int16_t pct = (int16_t)g_manualPct + steps;
                if (pct > 100) { pct = 100; }
                if (pct < 0)   { pct = 0; }
                g_manualPct = (uint8_t)pct;
            }
            if (Encoder_GetButton()) {
                g_mode = MODE_STOP;
                Nav_Stop();
                Motor_Brake();
            }
        }

        /* ---- 10ms 控制环 ---- */
        if ((uint32_t)(now - lastCtrl) >= CTRL_PERIOD_MS) {
            lastCtrl = now;

            HandleCommand();

            /* 失联判断：任何模式都要，防止蓝牙掉线后车还在跑 */
            if (g_mode != MODE_STOP) {
                if ((uint32_t)(now - Protocol_LastRxTick()) > LINK_TIMEOUT_MS) {
                    g_linkLost = 1;
                } else {
                    g_linkLost = 0;
                }
            } else {
                g_linkLost = 0;
                /* 停车状态下也允许心跳续命 */
                if ((uint32_t)(now - Protocol_LastRxTick()) > LINK_TIMEOUT_MS) {
                    g_linkLost = 1;
                }
            }

#if (SELFTEST_MODE == 1)
            SelfTest_Step(now);
#else
            Control_Step();
#endif
        }

        /* ---- 40ms 上报位姿 25Hz ---- */
        if ((uint32_t)(now - lastRep) >= REPORT_PERIOD_MS) {
            lastRep = now;
            Protocol_SendPose(Odom_X(), Odom_Y(), g_yaw,
                              WheelEncoder_SpeedAvg(),
                              0.0f, g_vbat);
        }

        /* ---- 100ms 读电池 + 刷新屏幕 ---- */
        if ((uint32_t)(now - lastBat) >= 100U) {
            lastBat = now;
            g_vbat  = Battery_ReadMv();
            g_lowBat = Battery_IsLow();
        }

        if ((uint32_t)(now - lastDisp) >= DISP_PERIOD_MS) {
            lastDisp = now;
            if (g_dmpOk) {
                Display_Update();
            }
        }

        /* ---- DMP 掉线重连 ---- */
        if (!g_dmpOk && (uint32_t)(now - lastRetry) >= 2000U) {
            lastRetry = now;
            g_dmpOk = DMP_Init();
            if (g_dmpOk) {
                OLED_Clear();
                Serial_SendString("DMP init OK (retry)\r\n");
            }
        }
#if (SELFTEST_MODE == 0)
        /* ---- 500ms 调试打印 ---- */
        if ((uint32_t)(now - lastDebug) >= DEBUG_PERIOD_MS) {
            lastDebug = now;
            Serial_SendString("x=");
            PrintInt((int32_t)Odom_X());
            Serial_SendString(" y=");
            PrintInt((int32_t)Odom_Y());
            Serial_SendString(" yaw=");
            PrintInt((int32_t)g_yaw);
            Serial_SendString(" vL=");
            PrintInt((int32_t)WheelEncoder_SpeedL());
            Serial_SendString(" vR=");
            PrintInt((int32_t)WheelEncoder_SpeedR());
            Serial_SendString(" vbat=");
            PrintInt((int32_t)g_vbat);
            Serial_SendString(" ok=");
            PrintInt((int32_t)Protocol_FrameOk());
            Serial_SendString(" bad=");
            PrintInt((int32_t)Protocol_FrameBad());
            Serial_SendString("\r\n");
        }
#endif
    }
}
