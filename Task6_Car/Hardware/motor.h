#ifndef __MOTOR_H
#define __MOTOR_H

#include <stdint.h>

/* ============================================================
 *  电机驱动（L298N，TIM4 双路 PWM）
 *
 *  ------------------------------------------------------------
 *  接线（L298N 是螺丝压线端子，全程不用焊）：
 *      L298N  ENA  <- PB6   (TIM4_CH1)   左轮调速
 *      L298N  IN1  <- PB12               左轮方向
 *      L298N  IN2  <- PB13
 *      L298N  ENB  <- PB7   (TIM4_CH2)   右轮调速
 *      L298N  IN3  <- PB14               右轮方向
 *      L298N  IN4  <- PB15
 *      L298N  +12V <- 电池正极（串 5A 保险）
 *      L298N  GND  <- 电池负极 + 主控 GND（必须共地！）
 *      L298N  OUT1/OUT2 -> 左电机 M+ / M-
 *      L298N  OUT3/OUT4 -> 右电机 M+ / M-
 *      L298N  5V   -> 空着不接（那是它的输出，不是输入）
 *
 *  ------------------------------------------------------------
 *  为什么 PWM 放在 TIM4：
 *      C8T6 只有 4 个定时器。TIM1 的 CH2/CH3 是调试串口的
 *      PA9/PA10，CH4 是 USB 的 PA11，实际只剩 CH1 能用；
 *      TIM2/TIM3 又被两个编码器占了。所以两路 PWM 统一放
 *      TIM4 的 PB6/PB7 —— 同一个定时器，频率天然一致，
 *      不会出现"左右轮 PWM 频率不同导致抖动不一致"的问题。
 *
 *  PWM 频率 20kHz，超出人耳听觉范围，电机不会啸叫。
 * ============================================================ */

#define MOTOR_PWM_PERIOD     3599U    /* 72MHz/(3599+1) = 20kHz */

/* L298N 死区：占空比小于这个值时电机不转（约 8%）
 * 轮子悬空时慢慢加大占空比，记下刚开始转的那个值，填到这里 */
#define MOTOR_DEADZONE       290

void Motor_Init(void);

/* duty 范围 -1000 ~ +1000，正数前进，负数后退，0 是滑行
 * 内部会自动做死区补偿，所以传 1 也能让轮子动起来 */
void Motor_SetDuty(int16_t left, int16_t right);

void Motor_Stop(void);       /* 滑行停止：断电，车会自己溜一点 */
void Motor_Brake(void);      /* 刹车停止：短接电机两端，立刻停 */
void Motor_SetDeadzone(int16_t dz);

#endif
