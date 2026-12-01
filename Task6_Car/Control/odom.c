#include <math.h>
#include "odom.h"

/* ============================================================
 *  里程计实现
 * ============================================================ */

#define ODOM_PI   3.1415926f
#define ODOM_DEG2RAD (ODOM_PI / 180.0f)

static float posX = 0.0f;
static float posY = 0.0f;
static float yawDeg = 0.0f;
static float distanceAll = 0.0f;

void Odom_Init(void)
{
    Odom_Reset();
}

void Odom_Reset(void)
{
    posX        = 0.0f;
    posY        = 0.0f;
    yawDeg      = 0.0f;
    distanceAll = 0.0f;
}

void Odom_SetPose(float x, float y, float yaw)
{
    posX   = x;
    posY   = y;
    yawDeg = yaw;
}

void Odom_Update(int16_t dL, int16_t dR, float yawNow, float ppm)
{
    float mmL;
    float mmR;
    float ds;
    float midYawRad;

    if (ppm < 1.0f) {
        return;
    }

    /* 脉冲 -> 毫米 */
    mmL = (float)dL / ppm * 1000.0f;
    mmR = (float)dR / ppm * 1000.0f;

    ds = (mmL + mmR) * 0.5f;

    /* 航向直接采用陀螺仪的值（不用编码器推，抗打滑） */
    yawDeg = yawNow;

    midYawRad = yawDeg * ODOM_DEG2RAD;

    posX += ds * cosf(midYawRad);
    posY += ds * sinf(midYawRad);

    /* 累计路程只算大小，倒车也累加，用来做"跑了多远"的统计 */
    if (ds >= 0.0f) {
        distanceAll += ds;
    } else {
        distanceAll -= ds;
    }
}

float Odom_X(void)
{
    return posX;
}

float Odom_Y(void)
{
    return posY;
}

float Odom_Yaw(void)
{
    return yawDeg;
}

float Odom_Distance(void)
{
    return distanceAll;
}
