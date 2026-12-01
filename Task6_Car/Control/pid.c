#include "pid.h"

/* ============================================================
 *  位置式 PID
 *
 *      out = kp*e + ki*∫e dt + kd*de/dt
 *
 *  三个限幅：
 *      积分限幅   防止长期间误差把积分撑爆（抗饱和）
 *      输出限幅   防止输出超过执行机构能力
 *      首次不微分 防止第一拍 lastError=0 造成一次巨大冲击
 * ============================================================ */

static float PID_Abs(float v)
{
    return (v < 0.0f) ? (-v) : v;
}

void PID_Init(PID *pid, float kp, float ki, float kd,
              float outMin, float outMax)
{
    pid->kp          = kp;
    pid->ki          = ki;
    pid->kd          = kd;
    pid->integral    = 0.0f;
    pid->lastError   = 0.0f;
    pid->outMin      = outMin;
    pid->outMax      = outMax;
    pid->integralMax = outMax;      /* 默认积分最多顶到输出上限 */
    pid->firstRun    = 1;
}

void PID_Reset(PID *pid)
{
    pid->integral  = 0.0f;
    pid->lastError = 0.0f;
    pid->firstRun  = 1;
}

void PID_SetGains(PID *pid, float kp, float ki, float kd)
{
    pid->kp = kp;
    pid->ki = ki;
    pid->kd = kd;
}

float PID_Update(PID *pid, float target, float actual, float dt)
{
    float error = target - actual;
    float derivative;
    float output;

    if (dt <= 0.0f) {
        dt = 0.01f;
    }

    /* ---- 积分项 ---- */
    pid->integral += error * dt;
    if (pid->integral > pid->integralMax) {
        pid->integral = pid->integralMax;
    }
    if (pid->integral < -pid->integralMax) {
        pid->integral = -pid->integralMax;
    }

    /* ---- 微分项 ---- */
    if (pid->firstRun) {
        derivative    = 0.0f;
        pid->firstRun = 0;
    } else {
        derivative = (error - pid->lastError) / dt;
    }
    pid->lastError = error;

    output = pid->kp * error
           + pid->ki * pid->integral
           + pid->kd * derivative;

    if (output > pid->outMax) {
        output = pid->outMax;
    }
    if (output < pid->outMin) {
        output = pid->outMin;
    }

    return output;
}
