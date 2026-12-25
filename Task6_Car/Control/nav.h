#ifndef __NAV_H
#define __NAV_H

#include <stdint.h>

/* ============================================================
 *  点位导航：让车走到地图上被点击的那个点
 *
 *  ------------------------------------------------------------
 *  为什么用"分段式"而不是平滑曲线：
 *      差速车能原地转向。先转到目标方位，再直行，到位停车——
 *      每段只做一件事，出问题一眼就知道是哪段错了。
 *      平滑曲线（纯追踪）看着漂亮，但参数一多就难调，
 *      考核现场没时间试。
 *
 *      IDLE ──开始──> TURN ──对准──> DRIVE ──到位──> DONE
 *                       ↑                            │
 *                       └──────── 新目标 ────────────┘
 *
 *  输出不是占空比，而是"想要的前进速度 mm/s + 角速度 deg/s"，
 *  再由主循环换算成左右轮目标速度，交给轮速 PID。
 *  这样导航算法和电机完全解耦，改导航不用碰电机代码。
 * ============================================================ */

typedef enum {
    NAV_IDLE  = 0,      /* 没任务，停着 */
    NAV_TURN  = 1,      /* 原地转向目标方位 */
    NAV_DRIVE = 2,      /* 直行接近目标 */
    NAV_DONE  = 3       /* 已到位 */
} NavState;

/* ---- 调参区：现场只动这几个 ---- */
#define NAV_VMAX_MMS        450.0f   /* 巡航速度 */
#define NAV_VMIN_MMS        320.0f   /* 最低速度，太小会走走停停 */
#define NAV_SLOW_DIST_MM    180.0f   /* 距目标多远开始减速 */
#define NAV_DIST_TOL_MM      70.0f   /* 到位容差（4cm 算到） */
#define NAV_YAW_TOL_DEG       2.5f   /* 转向完成容差 */
#define NAV_KP_TURN           2.0f   /* 转向 P：每度误差给多少 deg/s */
#define NAV_KP_HEADING        5.0f   /* 直行纠偏 P（对齐手动航向环的 5.0） */
#define NAV_KI_HEADING        2.5f   /* 直行纠偏 I（对齐手动航向环的 2.5） */
#define NAV_W_TURN_MAX_DPS   50.0f   /* 原地转向最大角速度 */
#define NAV_W_MAX_DPS        35.0f   /* 直行时最大纠偏角速度 */
#define NAV_TIMEOUT_MS      30000U   /* 一段导航最多 30 秒，超时停车 */

void     Nav_Init(void);
void     Nav_Start(float tx, float ty, float x, float y, float yaw);
void     Nav_Stop(void);
void     Nav_Update(float x, float y, float yaw);

float    Nav_V(void);              /* 目标前进速度 mm/s */
float    Nav_W(void);              /* 目标角速度 deg/s */
NavState Nav_GetState(void);
float    Nav_TargetX(void);
float    Nav_TargetY(void);
uint8_t  Nav_IsTimeout(void);

#endif
