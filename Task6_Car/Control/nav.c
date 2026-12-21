#include <math.h>
#include "stm32f10x.h"
#include "nav.h"
#include "Timer.h"

/* ============================================================
 *  点位导航状态机
 * ============================================================ */

#define NAV_PI       3.1415926f
#define NAV_RAD2DEG  (180.0f / NAV_PI)

static NavState state   = NAV_IDLE;
static float    targetX = 0.0f;
static float    targetY = 0.0f;
static float    targetYaw = 0.0f;
static float    outV    = 0.0f;
static float    outW    = 0.0f;
static float    headI   = 0.0f;   /* 直行段航向积分（消静差） */
static uint8_t  turnSettle = 0;   /* 对准后的停稳计时（10ms/次） */
static uint32_t startTick = 0;
static uint8_t  timeout = 0;

/* 把角度归一化到 -180 ~ +180 */
static float Nav_Wrap180(float deg)
{
    while (deg > 180.0f) {
        deg -= 360.0f;
    }
    while (deg < -180.0f) {
        deg += 360.0f;
    }
    return deg;
}

static float Nav_Clamp(float v, float lo, float hi)
{
    if (v > hi) {
        return hi;
    }
    if (v < lo) {
        return lo;
    }
    return v;
}

void Nav_Init(void)
{
    Nav_Stop();
}

void Nav_Stop(void)
{
    state   = NAV_IDLE;
    outV    = 0.0f;
    outW    = 0.0f;
    timeout = 0;
}

void Nav_Start(float tx, float ty, float x, float y, float yaw)
{
    float dx    = tx - x;
    float dy    = ty - y;

    targetX = tx;
    targetY = ty;

    /* 目标方位（数学角，逆时针为正，和里程计坐标系一致） */
    targetYaw = atan2f(dy, dx) * NAV_RAD2DEG;

    state     = NAV_TURN;
    startTick = Timer_GetTick();
    timeout   = 0;
}

void Nav_Update(float x, float y, float yaw)
{
    float dx;
    float dy;
    float dist;
    float bearing;
    float err;

    /* 超时保护：卡住了或者被挡住，不要一直顶着电机 */
    if ((state == NAV_TURN || state == NAV_DRIVE) &&
        (uint32_t)(Timer_GetTick() - startTick) > NAV_TIMEOUT_MS) {
        Nav_Stop();
        timeout = 1;
        return;
    }

    switch (state) {
    case NAV_TURN: {
        /* 用当前点到目标的实时方位（原代码用开机时算的 targetYaw，临近目标重对准会指错） */
        dx      = targetX - x;
        dy      = targetY - y;
        bearing = atan2f(dy, dx) * NAV_RAD2DEG;
        err     = Nav_Wrap180(bearing - yaw);

        if (err < NAV_YAW_TOL_DEG && err > -NAV_YAW_TOL_DEG) {
            /* 进容差后先停 150ms 让转动惯性停下（outV=outW=0），
               再确认还对准才进直行段；否则高速旋转时穿过了容差就切走会冲过头 */
            if (turnSettle < 15) {
                turnSettle++;
                outV = 0.0f;
                outW = 0.0f;
            } else {
                turnSettle = 0;
                state = NAV_DRIVE;          /* 对准并停稳了，进入直行段 */
                headI = 0.0f;
                outV  = 0.0f;
                outW  = 0.0f;
            }
        } else {
            turnSettle = 0;
            outV = 0.0f;
            outW = Nav_Clamp(-err * NAV_KP_TURN,   /* 和手动航向环一致：取负号 */
                             -NAV_W_TURN_MAX_DPS, NAV_W_TURN_MAX_DPS);
        }
        break;
    }

    case NAV_DRIVE: {
        dx   = targetX - x;
        dy   = targetY - y;
        dist = sqrtf(dx * dx + dy * dy);

        if (dist < NAV_DIST_TOL_MM) {
            state = NAV_DONE;           /* 到位 */
            outV  = 0.0f;
            outW  = 0.0f;
            break;
        }

        /* 边走边纠偏：目标方位会随位置变化，所以每周期重算 */
        bearing = atan2f(dy, dx) * NAV_RAD2DEG;
        err     = Nav_Wrap180(bearing - yaw);

        /* 快到目标但偏得太多：转弯半径不够就会绕着目标转圈 → 先停车原地对准，再重走 */
        if (dist < 320.0f && (err > 30.0f || err < -30.0f)) {
            state = NAV_TURN;
            headI = 0.0f;
            outV  = 0.0f;
            outW  = 0.0f;
            break;
        }

        outV = NAV_VMAX_MMS;
        if (dist < NAV_SLOW_DIST_MM) {
            outV = NAV_VMIN_MMS +
                   (NAV_VMAX_MMS - NAV_VMIN_MMS) * dist / NAV_SLOW_DIST_MM;
        }
        if (outV < NAV_VMIN_MMS) {
            outV = NAV_VMIN_MMS;
        }

        /* 偏得太多先减速再拐，不然会冲过头 */
        if (err > 25.0f || err < -25.0f) {
            outV *= 0.35f;
        }

        headI += err * 0.01f * NAV_KI_HEADING;
        headI = Nav_Clamp(headI, -NAV_W_MAX_DPS, NAV_W_MAX_DPS);
        outW = Nav_Clamp(-(err * NAV_KP_HEADING + headI),   /* 同上，取负号；+I 消静差 */
                         -NAV_W_MAX_DPS, NAV_W_MAX_DPS);
        break;
    }

    case NAV_DONE:
    case NAV_IDLE:
    default:
        outV = 0.0f;
        outW = 0.0f;
        break;
    }
}

float Nav_V(void)
{
    return outV;
}

float Nav_W(void)
{
    return outW;
}

NavState Nav_GetState(void)
{
    return state;
}

float Nav_TargetX(void)
{
    return targetX;
}

float Nav_TargetY(void)
{
    return targetY;
}

uint8_t Nav_IsTimeout(void)
{
    return timeout;
}
