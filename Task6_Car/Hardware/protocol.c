#include "stm32f10x.h"
#include "protocol.h"
#include "Timer.h"

/* ============================================================
 *  USART2 + 蓝牙透传协议实现
 *
 *  接线：
 *      PA2 (USART2_TX) -> HC-05 的 RXD
 *      PA3 (USART2_RX) <- HC-05 的 TXD
 *      HC-05 VCC -> 5V（模块自带稳压，别接 3.3V，可能不启动）
 *      HC-05 GND -> GND（必须共地）
 *
 *  HC-05 是 3.3V 逻辑，但它的 RXD 内部有分压/容忍，直连 STM32 的
 *  3.3V 电平 TX 是安全的；反过来模块 TX(3.3V) 接 PA3 也安全。
 * ============================================================ */

#define PROTO_RX_BUF_SIZE   256U

static volatile uint8_t  rxBuf[PROTO_RX_BUF_SIZE];
static volatile uint16_t rxHead = 0;
static volatile uint16_t rxTail = 0;

static volatile uint32_t frameOk    = 0;
static volatile uint32_t frameBad   = 0;
static volatile uint32_t lastRxTick = 0;

static uint16_t seq = 0;

/* ============================================================
 *  CRC16-CCITT
 * ============================================================ */
uint16_t Protocol_Crc16(const uint8_t *data, uint16_t len)
{
    uint16_t crc = 0xFFFFU;
    uint8_t  i;

    while (len-- != 0U) {
        crc ^= (uint16_t)((uint16_t)(*data) << 8);
        data++;
        for (i = 0; i < 8U; i++) {
            if ((crc & 0x8000U) != 0U) {
                crc = (uint16_t)((crc << 1) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

/* ============================================================
 *  发送一个字节（带超时保护）
 * ============================================================ */
static void Protocol_SendByte(uint8_t byte)
{
    uint32_t guard = 0;

    USART_SendData(USART2, byte);
    while (USART_GetFlagStatus(USART2, USART_FLAG_TXE) == RESET) {
        if (++guard > 100000U) {
            break;
        }
    }
}

static void Protocol_SendBuf(const uint8_t *buf, uint16_t len)
{
    uint16_t i;

    for (i = 0; i < len; i++) {
        Protocol_SendByte(buf[i]);
    }
}

/* ============================================================
 *  初始化 USART2
 * ============================================================ */
void Protocol_Init(void)
{
    GPIO_InitTypeDef  GPIO_InitStructure;
    USART_InitTypeDef USART_InitStructure;
    NVIC_InitTypeDef  NVIC_InitStructure;

    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA, ENABLE);
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_USART2, ENABLE);

    /* PA2 TX 复用推挽 */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_AF_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_2;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    /* PA3 RX 上拉输入（模块没接时不会收到乱码） */
    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_IPU;
    GPIO_InitStructure.GPIO_Pin  = GPIO_Pin_3;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    USART_InitStructure.USART_BaudRate            = 115200;
    USART_InitStructure.USART_WordLength          = USART_WordLength_8b;
    USART_InitStructure.USART_StopBits            = USART_StopBits_1;
    USART_InitStructure.USART_Parity              = USART_Parity_No;
    USART_InitStructure.USART_HardwareFlowControl = USART_HardwareFlowControl_None;
    USART_InitStructure.USART_Mode                = USART_Mode_Tx | USART_Mode_Rx;
    USART_Init(USART2, &USART_InitStructure);

    USART_ITConfig(USART2, USART_IT_RXNE, ENABLE);

    NVIC_InitStructure.NVIC_IRQChannel                   = USART2_IRQn;
    NVIC_InitStructure.NVIC_IRQChannelPreemptionPriority = 1;
    NVIC_InitStructure.NVIC_IRQChannelSubPriority        = 1;
    NVIC_InitStructure.NVIC_IRQChannelCmd                = ENABLE;
    NVIC_Init(&NVIC_InitStructure);

    USART_Cmd(USART2, ENABLE);
}

/* ============================================================
 *  接收中断：只往环形缓冲区里搬字节
 * ============================================================ */
void USART2_IRQHandler(void)
{
    if (USART_GetITStatus(USART2, USART_IT_RXNE) != RESET) {
        uint8_t  data = (uint8_t)USART_ReceiveData(USART2);
        uint16_t next = (uint16_t)((rxHead + 1U) % PROTO_RX_BUF_SIZE);

        if (next != rxTail) {
            rxBuf[rxHead] = data;
            rxHead = next;
        }
    }
}

/* ============================================================
 *  发一帧位姿
 * ============================================================ */
void Protocol_SendPose(float xMm, float yMm, float yawDeg,
                       float vMms, float wDps, uint16_t vbatMv,
                       uint8_t state, int16_t vL, int16_t vR,
                       int32_t cntL, int32_t cntR)
{
    uint8_t  buf[PROTO_UPLINK_LEN];
    int32_t  x, y;
    int16_t  yaw, v, w;
    uint16_t crc;

    x = (int32_t)xMm;
    y = (int32_t)yMm;
    yaw = (int16_t)(yawDeg * 10.0f);
    v   = (int16_t)vMms;
    w   = (int16_t)(wDps * 10.0f);

    buf[0] = 0xAA;
    buf[1] = 0x55;
    buf[2] = (uint8_t)PROTO_UPLINK_LEN;
    buf[3] = PROTO_TYPE_POSE;

    buf[4] = (uint8_t)(seq & 0xFF);
    buf[5] = (uint8_t)((seq >> 8) & 0xFF);

    buf[6]  = (uint8_t)((uint32_t)x & 0xFF);
    buf[7]  = (uint8_t)(((uint32_t)x >> 8) & 0xFF);
    buf[8]  = (uint8_t)(((uint32_t)x >> 16) & 0xFF);
    buf[9]  = (uint8_t)(((uint32_t)x >> 24) & 0xFF);

    buf[10] = (uint8_t)((uint32_t)y & 0xFF);
    buf[11] = (uint8_t)(((uint32_t)y >> 8) & 0xFF);
    buf[12] = (uint8_t)(((uint32_t)y >> 16) & 0xFF);
    buf[13] = (uint8_t)(((uint32_t)y >> 24) & 0xFF);

    buf[14] = (uint8_t)((uint16_t)yaw & 0xFF);
    buf[15] = (uint8_t)(((uint16_t)yaw >> 8) & 0xFF);

    buf[16] = (uint8_t)((uint16_t)v & 0xFF);
    buf[17] = (uint8_t)(((uint16_t)v >> 8) & 0xFF);

    buf[18] = (uint8_t)((uint16_t)w & 0xFF);
    buf[19] = (uint8_t)(((uint16_t)w >> 8) & 0xFF);

    buf[20] = (uint8_t)(vbatMv & 0xFF);
    buf[21] = (uint8_t)((vbatMv >> 8) & 0xFF);

    buf[22] = state;

    buf[23] = (uint8_t)((uint16_t)vL & 0xFF);
    buf[24] = (uint8_t)(((uint16_t)vL >> 8) & 0xFF);
    buf[25] = (uint8_t)((uint16_t)vR & 0xFF);
    buf[26] = (uint8_t)(((uint16_t)vR >> 8) & 0xFF);

    buf[27] = (uint8_t)((uint32_t)cntL & 0xFF);
    buf[28] = (uint8_t)(((uint32_t)cntL >> 8) & 0xFF);
    buf[29] = (uint8_t)(((uint32_t)cntL >> 16) & 0xFF);
    buf[30] = (uint8_t)(((uint32_t)cntL >> 24) & 0xFF);
    buf[31] = (uint8_t)((uint32_t)cntR & 0xFF);
    buf[32] = (uint8_t)(((uint32_t)cntR >> 8) & 0xFF);
    buf[33] = (uint8_t)(((uint32_t)cntR >> 16) & 0xFF);
    buf[34] = (uint8_t)(((uint32_t)cntR >> 24) & 0xFF);

    crc = Protocol_Crc16(buf, 35);
    buf[35] = (uint8_t)(crc & 0xFF);
    buf[36] = (uint8_t)((crc >> 8) & 0xFF);

    Protocol_SendBuf(buf, PROTO_UPLINK_LEN);

    seq++;
}

/* ============================================================
 *  解析下行帧
 *
 *  用状态机逐个字节推进，即使中间丢了一个字节，最多丢一帧，
 *  下一个 0xAA 0x55 会重新对齐，不会像文本协议那样一直错位。
 * ============================================================ */
uint8_t Protocol_PollCommand(uint8_t *type, int32_t *tx, int32_t *ty,
                             uint8_t *param)
{
    static uint8_t  frame[PROTO_DOWNLINK_LEN];
    static uint16_t idx = 0;
    uint8_t         got = 0;

    while ((rxTail != rxHead) && (got == 0U)) {
        uint8_t c = rxBuf[rxTail];

        rxTail = (uint16_t)((rxTail + 1U) % PROTO_RX_BUF_SIZE);

        if (idx == 0U) {
            if (c == 0xAAU) {
                frame[0] = c;
                idx = 1;
            }
        } else if (idx == 1U) {
            if (c == 0x55U) {
                frame[1] = c;
                idx = 2;
            } else if (c == 0xAAU) {
                frame[0] = c;       /* 还是 0xAA，重新等 0x55 */
                idx = 1;
            } else {
                idx = 0;
            }
        } else {
            frame[idx] = c;
            idx++;

            if (idx >= PROTO_DOWNLINK_LEN) {
                uint16_t crcCalc;
                uint16_t crcRecv;

                idx = 0;

                if (frame[2] != (uint8_t)PROTO_DOWNLINK_LEN) {
                    frameBad++;
                    continue;
                }

                crcCalc = Protocol_Crc16(frame, 14);
                crcRecv = (uint16_t)(frame[14] | ((uint16_t)frame[15] << 8));

                if (crcCalc != crcRecv) {
                    frameBad++;
                    continue;
                }

                frameOk++;
                lastRxTick = Timer_GetTick();

                *type  = frame[3];
                *tx    = (int32_t)((uint32_t)frame[4]
                        | ((uint32_t)frame[5]  << 8)
                        | ((uint32_t)frame[6]  << 16)
                        | ((uint32_t)frame[7]  << 24));
                *ty    = (int32_t)((uint32_t)frame[8]
                        | ((uint32_t)frame[9]  << 8)
                        | ((uint32_t)frame[10] << 16)
                        | ((uint32_t)frame[11] << 24));
                *param = frame[12];
                got = 1;
            }
        }
    }

    return got;
}

uint32_t Protocol_FrameOk(void)
{
    return frameOk;
}

uint32_t Protocol_FrameBad(void)
{
    return frameBad;
}

uint32_t Protocol_LastRxTick(void)
{
    return lastRxTick;
}
