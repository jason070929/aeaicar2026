#ifndef __TIMER_H
#define __TIMER_H

#include <stdint.h>

/* ============================================================
 *  TIM2 做 1ms 系统时基
 *
 *  为什么不用 SysTick：
 *      Delay.c 里的 Delay_ms 已经在独占 SysTick 做忙等待，
 *      如果再开 SysTick 中断会互相打架。
 *  为什么单独给 1ms 时基：
 *      串口判断"一条命令收完了没有"需要时间参考，
 *      任务2 的计时器更是必须有一个绝对时间轴。
 * ============================================================ */

void     Timer_Init(void);
uint32_t Timer_GetTick(void);       /* 上电以来经过的毫秒数，约 49 天溢出一次 */

#endif
