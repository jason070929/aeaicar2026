#ifndef __BATTERY_H
#define __BATTERY_H

#include <stdint.h>

/* ============================================================
 *  电池电压检测（ADC1_IN4 -> PA4）
 *
 *  为什么必须测电压：
 *      3S 锂电池满电 12.6V，放到 10.5V 以下就会鼓包损坏；
 *      而且电压掉到 10.8V 左右时电机已经没劲，PID 会不停加大
 *      占空比，表现为"越跑越慢还越来越热"。提前报警比跑废
 *      一组电池划算得多。
 *
 *  分压：Vbat --[100k]--+--[10k]-- GND
 *                       |
 *                      PA4（并在 0.1uF 电容到地）
 *      PA4 电压 = Vbat * 10/110，所以换算回去要乘 11
 *      12.6V -> 1.14V，安全低于 3.3V
 * ============================================================ */

#define BATTERY_DIVIDER_RATIO   11.0f
#define BATTERY_LOW_MV          10800U    /* 低于这个值报警停车 */
#define BATTERY_WARN_MV         11300U

void     Battery_Init(void);
uint16_t Battery_ReadMv(void);      /* 电池端电压，毫伏 */
uint8_t  Battery_IsLow(void);

#endif
