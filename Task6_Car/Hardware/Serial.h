#ifndef __SERIAL_H
#define __SERIAL_H

#include <stdint.h>

/* ============================================================
 *  USART1 串口通信（115200 8N1）
 *
 *  接线：PA9  ->  USB-TTL 的 RXD
 *        PA10 <-  USB-TTL 的 TXD
 *        GND   --  USB-TTL 的 GND（必须共地）
 *        USB-TTL 的 VCC 不要接，避免和 ST-Link 的供电顶牛
 *
 *  接收方式：中断把字节塞进环形缓冲区，主循环去取
 *  好处是主循环在刷 OLED、算别的逻辑时也不会丢数据
 * ============================================================ */

void    Serial_Init(void);
void    Serial_SendByte(uint8_t byte);
void    Serial_SendString(const char *str);

/* 非阻塞取一行（以 \r 或 \n 结尾）。
 * 取到返回 1，没取到返回 0，主循环里轮询调用即可 */
uint8_t Serial_GetLine(char *buf, uint16_t maxLen);

#endif
