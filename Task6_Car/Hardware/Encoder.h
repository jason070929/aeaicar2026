#ifndef __ENCODER_H
#define __ENCODER_H

#include <stdint.h>

/* ============================================================
 *  EC11 旋转编码器（带按键）
 *
 *      A 相 -> PB0
 *      B 相 -> PB1
 *      按键 -> PB15
 *      另一端全部接 GND（内部上拉，按下为低电平）
 *
 *  解码用"四状态判向表"：把 A/B 两相看成 2 位格雷码，
 *  相邻两次采样的 4 位组合查表得 -1 / 0 / +1，
 *  这样既能判方向，又能自动滤掉抖动产生的非法跳变。
 *
 *  1 格 = 4 个正交状态，Encoder_GetSteps 已经换算好了
 * ============================================================ */

void    Encoder_Init(void);
void    Encoder_Poll(void);         /* 每 1ms 调一次 */
int16_t Encoder_GetSteps(void);     /* 取走这次转了几格，正负表示方向 */
uint8_t Encoder_GetButton(void);    /* 取一次"按下"事件，1 = 刚按下 */

#endif
