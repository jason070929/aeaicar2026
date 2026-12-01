#include "stm32f10x.h"
#include "Delay.h"

/* ============================================================
 *  微秒级延时（第三轮重写）
 *
 *  ------------------------------------------------------------
 *  为什么不用 SysTick 忙等了：
 *      三轮的 1ms 系统时基改由 SysTick 中断提供（Timer.c），
 *      如果 Delay_us 还去改 SysTick->LOAD/CTRL，两边会互相破坏，
 *      表现为"毫秒数乱跳、串口超时判断失灵"。
 *
 *  现在改用 Cortex-M3 内核自带的 DWT 周期计数器：
 *      它就是一个跟着 CPU 主频一直自增的 32 位寄存器，
 *      读两次做差就知道过了多少个 CPU 周期，换算成时间即可。
 *      不占用任何外设，也不产生中断，和 SysTick 完全互不干扰。
 *
 *  ------------------------------------------------------------
 *  为什么直接写寄存器地址，不用 <core_cm3.h> 里的 DWT 结构体：
 *      本工程用的是江协科技那套老版 CMSIS（core_cm3.h），
 *      里面没有定义 DWT 结构体，直接引用 DWT-> 会报未定义。
 *      所以这里按内核手册的固定地址自己定义，跟库版本无关，
 *      换 CMSIS 版本也不会坏。
 *
 *      0xE000EDFC  DEMCR   bit24 = TRCENA（允许访问 DWT）
 *      0xE0001000  DWT_CTRL  bit0 = CYCCNTENA（启动计数）
 *      0xE0001004  DWT_CYCCNT（自由运行的 32 位周期计数）
 * ============================================================ */

#define DEMCR_REG       (*(volatile uint32_t *)0xE000EDFCUL)
#define DWT_CTRL_REG    (*(volatile uint32_t *)0xE0001000UL)
#define DWT_CYCCNT_REG  (*(volatile uint32_t *)0xE0001004UL)

#define DEMCR_TRCENA    (1UL << 24)
#define DWT_CYCCNTENA   (1UL << 0)

static uint8_t DWT_Ready = 0;

static void Delay_DWT_Init(void)
{
    DEMCR_REG      |= DEMCR_TRCENA;
    DWT_CYCCNT_REG  = 0;
    DWT_CTRL_REG   |= DWT_CYCCNTENA;
    DWT_Ready       = 1;
}

void Delay_us(uint32_t xus)
{
    uint32_t start;
    uint32_t ticks;

    if (xus == 0U) {
        return;
    }
    if (!DWT_Ready) {
        Delay_DWT_Init();
    }

    ticks = xus * (SystemCoreClock / 1000000U);
    start = DWT_CYCCNT_REG;

    /* 无符号减法：计数回绕时差值依然正确 */
    while ((DWT_CYCCNT_REG - start) < ticks) {
    }
}

void Delay_ms(uint32_t xms)
{
    while (xms-- != 0U) {
        Delay_us(1000);
    }
}

void Delay_s(uint32_t xs)
{
    while (xs-- != 0U) {
        Delay_ms(1000);
    }
}
