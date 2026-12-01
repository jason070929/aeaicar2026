#ifndef __PID_H
#define __PID_H

#include <stdint.h>

/* ============================================================
 *  通用 PID 控制器（位置式，带积分限幅和输出限幅）
 *
 *  三轮要用两处：
 *      1) 轮速环：目标 mm/s，反馈 mm/s，输出占空比 -1000~1000
 *      2) 航向环：目标角度，反馈角度，输出角速度 deg/s
 *
 *  ------------------------------------------------------------
 *  调参顺序（先内后外，别一起调）：
 *      P 从 0 慢慢加，加到"能跟上但有点抖"
 *      D 加上去压抖动（一般 P 的 0.05~0.3 倍）
 *      I 最后加，只用来消除稳态误差（比如总差 3% 速度上不去）
 *
 *  积分限幅很重要：车被挡住时误差会一直累积，
 *  不限制的话一松手车会猛地窜出去。
 * ============================================================ */

typedef struct {
    float kp;
    float ki;
    float kd;
    float integral;        /* 积分累加值 */
    float lastError;       /* 上一次误差，算微分用 */
    float outMin;
    float outMax;
    float integralMax;     /* 积分限幅（防止积分饱和） */
    uint8_t firstRun;      /* 第一次调用时不做微分 */
} PID;

void  PID_Init(PID *pid, float kp, float ki, float kd,
               float outMin, float outMax);
void  PID_Reset(PID *pid);
float PID_Update(PID *pid, float target, float actual, float dt);

/* 运行时改参数（调参时用） */
void  PID_SetGains(PID *pid, float kp, float ki, float kd);

#endif
