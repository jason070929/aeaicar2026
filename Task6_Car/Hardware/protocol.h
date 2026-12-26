#ifndef __PROTOCOL_H
#define __PROTOCOL_H

#include <stdint.h>

/* ============================================================
 *  车 <-> PC 二进制通信协议（USART2 + HC-05 蓝牙透传）
 *
 *  ------------------------------------------------------------
 *  为什么不用 printf 文本：
 *      文本帧长度不定，解析要拼字符串、还要处理浮点，CPU 开销大
 *      而且容易错位。二进制定长帧 + 帧头 + 长度 + CRC，接收端
 *      一个字节一个字节对齐，永远不会"错一格就一直错"。
 *
 *  ------------------------------------------------------------
 *  上行帧（车 -> PC）24 字节 @ 25Hz：
 *      偏移  字段    类型      说明
 *       0    AA 55   u8 x2     帧头
 *       2    LEN     u8        = 24（整帧长度）
 *       3    TYPE    u8        = 0x01 位姿帧
 *       4    seq     u16       递增序号，PC 用它算丢包率
 *       6    x       int32     mm
 *      10    y       int32     mm
 *      14    yaw     int16     0.1 度（-1800 ~ 1800）
 *      16    v       int16     mm/s
 *      18    w       int16     0.1 度/s
 *      20    vbat    u16       mV
 *      22    crc     u16       前 22 字节的 CRC16
 *
 *  下行帧（PC -> 车）16 字节：
 *      偏移  字段    类型      说明
 *       0    AA 55   u8 x2     帧头
 *       2    LEN     u8        = 16
 *       3    TYPE    u8        0x10 目标点 / 0x11 手动 / 0x12 急停 / 0x13 心跳
 *       4    tx      int32     mm（目标点）
 *       8    ty      int32     mm
 *      12    param   u8        手动模式的速度百分比 0~100
 *      13    rsvd    u8        保留
 *      14    crc     u16       前 14 字节的 CRC16
 *
 *  CRC16-CCITT：多项式 0x1021，初值 0xFFFF，不反转
 * ============================================================ */

#define PROTO_UPLINK_LEN      37U
#define PROTO_DOWNLINK_LEN    16U

#define PROTO_TYPE_POSE       0x01U

#define CMD_GOTO              0x10U
#define CMD_MANUAL            0x11U
#define CMD_STOP              0x12U
#define CMD_HEARTBEAT         0x13U
#define CMD_RAW               0x14U    /* 开环占空比（param=0~100%） */
#define CMD_RESET_POSE        0x15U    /* 里程计与航向归零 */
#define CMD_SET_SPEED         0x16U    /* 直行中实时调速（param=0~100%），只改 g_manualPct */

void     Protocol_Init(void);

/* 发一帧位姿（内部做单位换算与限幅） */
void     Protocol_SendPose(float xMm, float yMm, float yawDeg,
                           float vMms, float wDps, uint16_t vbatMv,
                           uint8_t state, int16_t vL, int16_t vR,
                           int32_t cntL, int32_t cntR);

/* 非阻塞取一条命令，取到返回 1 */
uint8_t  Protocol_PollCommand(uint8_t *type, int32_t *tx, int32_t *ty,
                              uint8_t *param);

uint16_t Protocol_Crc16(const uint8_t *data, uint16_t len);

uint32_t Protocol_FrameOk(void);       /* 收到并校验通过的总帧数 */
uint32_t Protocol_FrameBad(void);      /* 校验失败/错位的帧数 */
uint32_t Protocol_LastRxTick(void);    /* 最后一帧合法命令的毫秒时间戳 */

#endif
