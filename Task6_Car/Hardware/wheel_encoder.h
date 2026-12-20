#ifndef __WHEEL_ENCODER_H
#define __WHEEL_ENCODER_H

#include <stdint.h>

/* ============================================================
 *  车轮编码器（左轮 TIM2 / 右轮 TIM3，编码器接口模式，4 倍频）
 *
 *  ------------------------------------------------------------
 *  和二轮的 Encoder.c 不是一回事：
 *      Encoder.c 是 EC11 手拧旋钮（PB0/PB1，GPIO 轮询，用来调档位）
 *      本文件是电机尾部的霍尔编码器（AB 相，直接进定时器硬件计数）
 *      两者都在工程里，名字不同，别混。
 *
 *  ------------------------------------------------------------
 *  接线：
 *      左轮  A -> PA0 (TIM2_CH1)   B -> PA1 (TIM2_CH2)
 *      右轮  A -> PA6 (TIM3_CH1)   B -> PA7 (TIM3_CH2)
 *      编码器 VCC -> 3.3V 或 5V（看电机规格，霍尔一般 5V）
 *      编码器 GND -> GND（必须和主控共地，否则计数乱跳）
 *
 *  ------------------------------------------------------------
 *  4 倍频：A、B 两相都上下沿都计数，所以一圈脉冲 = PPR * 4 * 减速比
 *  默认参数按 JGB37-520 / 11 线霍尔 / 1:18 / 65mm 轮 计算，
 *  实际值请用车轮走 2m 数脉冲的方式标定（见 WheelEncoder_SetPpm）
 * ============================================================ */

/* ---- 机械参数（换成别的电机/轮子只改这几行） ---- */
#define ENC_PPR              11.0f      /* 霍尔编码器每转脉冲数 */
#define ENC_GEAR_RATIO       30.0f      /* 减速比 */
#define ENC_WHEEL_DIAM_MM    65.0f      /* 轮子直径 mm */
#define ENC_PERIOD_MS        10.0f      /* 采样周期，和主控制环一致 */

/* ---- 安装方向：如果某侧正转时计数变小，把对应的改成 -1 ---- */
#define ENC_LEFT_DIR         (+1)
#define ENC_RIGHT_DIR        (-1)

/* 一圈多少计数、一米多少计数（默认值，可被标定覆盖） */
#define ENC_COUNTS_PER_REV   (ENC_PPR * 4.0f * ENC_GEAR_RATIO)
#define ENC_WHEEL_CIRC_MM    (3.1415926f * ENC_WHEEL_DIAM_MM)
#define ENC_PPM_DEFAULT      (ENC_COUNTS_PER_REV / ENC_WHEEL_CIRC_MM * 1000.0f)

void    WheelEncoder_Init(void);

/* 每 ENC_PERIOD_MS 调一次：读硬件计数器、算增量与速度 */
void    WheelEncoder_Update(void);

int16_t WheelEncoder_DeltaL(void);      /* 上一个周期左轮脉冲增量（带符号） */
int16_t WheelEncoder_DeltaR(void);
float   WheelEncoder_SpeedL(void);      /* 左轮线速度 mm/s */
float   WheelEncoder_SpeedR(void);
float   WheelEncoder_SpeedAvg(void);    /* 两轮平均，就是车的实际前进速度 */

int32_t WheelEncoder_TotalL(void);      /* 上电以来累计脉冲，标定用 */
int32_t WheelEncoder_TotalR(void);

void    WheelEncoder_Reset(void);       /* 累计量清零（不清标定值） */
void    WheelEncoder_SetPpm(float v);   /* 标定：一米多少计数 */
float   WheelEncoder_GetPpm(void);

#endif
