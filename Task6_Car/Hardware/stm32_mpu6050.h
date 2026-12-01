#ifndef _STM32_MPU6050_H_
#define _STM32_MPU6050_H_

/* ============================================================
 *  DMP 库的平台适配层
 *
 *  InvenSense 的 eMD 驱动（inv_mpu.c / inv_mpu_dmp_motion_driver.c）
 *  只要求平台提供下面四个东西，本文件把它们映射到我们自己的模块上：
 *
 *      i2c_write(addr, reg, len, data)   写寄存器，返回 0 表示成功
 *      i2c_read (addr, reg, len, data)   读寄存器，返回 0 表示成功
 *      delay_ms(ms)                      毫秒延时（复用 Delay.c）
 *      get_ms(&t)                        取毫秒时间戳（本移植里用不到）
 *
 *  注意：库里的 slave_addr 是 7 位地址（0x68），不是 8 位读/写地址
 * ============================================================ */

#include "stm32f10x.h"
#include "Delay.h"

uint8_t i2cWrite(unsigned char slave_addr, unsigned char reg_addr,
                 unsigned char length, unsigned char const *data);

uint8_t i2cRead(unsigned char slave_addr, unsigned char reg_addr,
                unsigned char length, unsigned char *data);

#define i2c_write   i2cWrite
#define i2c_read    i2cRead
#define delay_ms    Delay_ms
#define get_ms(x)   do { } while (0)
#define min(a,b)    ((a < b) ? a : b)

#endif
