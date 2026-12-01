#ifndef __ODOM_H
#define __ODOM_H

#include <stdint.h>

/* ============================================================
 *  里程计：把左右轮脉冲积分成车的位置 (x, y) 和航向 yaw
 *
 *  ------------------------------------------------------------
 *  差速运动学：
 *      Δs = (ΔdL + ΔdR) / 2      走的距离 = 两轮平均
 *      Δθ = (ΔdR - ΔdL) / L      转的角度由左右轮差决定（L = 轮距）
 *
 *      x += Δs * cos(yaw + Δθ/2)
 *      y += Δs * sin(yaw + Δθ/2)
 *      用"中间航向"积分比用起始航向准，尤其是边走边转的时候。
 *
 *  ------------------------------------------------------------
 *  关键设计：航向优先信陀螺仪，不用编码器推
 *      编码器推航向对轮径误差、打滑极其敏感，走 3 米能偏 10 度；
 *      MPU6050 的 yaw 短期非常准（漂移是分钟级的）。
 *      所以这里 Δs 用编码器（准），yaw 直接用 DMP 算出来的（准），
 *      两者各取所长 —— 这就是"数据可信"的关键。
 *
 *  坐标系：x 向前、y 向左、yaw 逆时针为正，单位 mm 和 度
 *  原点：上电时车所在位置，车头方向 = +x
 * ============================================================ */

/* 轮距（左右轮中心距），用卷尺量，不同底盘不一样 */
#define ODOM_WHEEL_BASE_MM    150.0f

void  Odom_Init(void);
void  Odom_Reset(void);

/* 每 10ms 调一次
 * dL, dR  : 这 10ms 左右轮的脉冲增量（带符号，前进为正）
 * yawDeg  : 当前航向（来自 MPU6050），度
 * ppm     : 一米多少脉冲 */
void  Odom_Update(int16_t dL, int16_t dR, float yawDeg, float ppm);

float Odom_X(void);          /* mm */
float Odom_Y(void);          /* mm */
float Odom_Yaw(void);        /* 度，-180 ~ +180 */
float Odom_Distance(void);   /* 累计路程 mm */
void  Odom_SetPose(float x, float y, float yaw);

#endif
