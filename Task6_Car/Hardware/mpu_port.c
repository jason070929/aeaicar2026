#include "stm32f10x.h"
#include "MyI2C.h"
#include "stm32_mpu6050.h"

/* ============================================================
 *  DMP 库的 I2C 适配层
 *
 *  库里面调用 i2c_write / i2c_read 的格式是：
 *      先写寄存器地址，再连续读/写 length 个字节
 *  这里用江协的软件 I2C 基本操作（Start/Stop/SendByte/ReceiveAck…）
 *  把这个时序拼出来。
 *
 *  返回值约定（和库一致）：0 = 成功，非 0 = 失败（NACK）
 * ============================================================ */

/* ============================================================
 *  写：Start -> 设备地址(写) -> 寄存器地址 -> data[0..len-1] -> Stop
 * ============================================================ */
uint8_t i2cWrite(unsigned char slave_addr, unsigned char reg_addr,
                 unsigned char length, unsigned char const *data)
{
    uint8_t i;

    MyI2C_Start();

    MyI2C_SendByte((uint8_t)(slave_addr << 1));         /* 7 位地址左移，最低位 0 = 写 */
    if (MyI2C_ReceiveAck() != 0) {
        MyI2C_Stop();
        return 1;                                       /* 从机没应答，直接放弃 */
    }

    MyI2C_SendByte(reg_addr);
    if (MyI2C_ReceiveAck() != 0) {
        MyI2C_Stop();
        return 1;
    }

    for (i = 0; i < length; i++) {
        MyI2C_SendByte(data[i]);
        if (MyI2C_ReceiveAck() != 0) {
            MyI2C_Stop();
            return 1;
        }
    }

    MyI2C_Stop();
    return 0;
}

/* ============================================================
 *  读：Start -> 设备地址(写) -> 寄存器地址
 *      -> 重复 Start -> 设备地址(读) -> 读 len 字节 -> Stop
 *      前 len-1 个字节回 ACK，最后一个回 NACK
 * ============================================================ */
uint8_t i2cRead(unsigned char slave_addr, unsigned char reg_addr,
                unsigned char length, unsigned char *data)
{
    uint8_t i;

    MyI2C_Start();

    MyI2C_SendByte((uint8_t)(slave_addr << 1));         /* 写 */
    if (MyI2C_ReceiveAck() != 0) {
        MyI2C_Stop();
        return 1;
    }

    MyI2C_SendByte(reg_addr);
    if (MyI2C_ReceiveAck() != 0) {
        MyI2C_Stop();
        return 1;
    }

    MyI2C_Start();                                      /* 重复起始条件 */
    MyI2C_SendByte((uint8_t)((slave_addr << 1) | 0x01));/* 读 */
    if (MyI2C_ReceiveAck() != 0) {
        MyI2C_Stop();
        return 1;
    }

    for (i = 0; i < length; i++) {
        data[i] = MyI2C_ReceiveByte();
        MyI2C_SendAck((uint8_t)((i == (uint8_t)(length - 1)) ? 1 : 0));
    }

    MyI2C_Stop();
    return 0;
}
