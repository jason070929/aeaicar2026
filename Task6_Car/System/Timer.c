#include "stm32f10x.h"
#include "Timer.h"

/* ============================================================
 *  1ms 系统时基（第三轮改动）
 *
 *  ------------------------------------------------------------
 *  为什么从 TIM2 换成 SysTick：
 *      三轮要同时用 2 个定时器做"编码器接口模式"（TIM2 左轮、
 *      TIM3 右轮），还要 1 个定时器出 2 路 PWM（TIM4）。
 *      C8T6 一共只有 TIM1~TIM4，TIM1 的 CH2/CH3 被调试串口的
 *      PA9/PA10 占着，所以 TIM2 必须让出来给编码器。
 *      SysTick 是内核自带的定时器，不占外设定时器，正好补位。
 *
 *  ------------------------------------------------------------
 *  为什么 Delay 不会再和 SysTick 打架：
 *      二轮的 Delay_us 是用 SysTick 忙等实现的，会把这个时基
 *      顶掉。三轮的 Delay.c 已改成用 DWT 周期计数器，两者互不
 *      干扰，可以放心开 SysTick 中断。
 * ============================================================ */

/* 上电以来的毫秒数，只在中断里加 1 */
static volatile uint32_t Timer_Tick = 0;

void Timer_Init(void)
{
    /* SystemCoreClock = 72MHz，/1000 就是 1ms 一次中断。
     * SysTick_Config 内部会把优先级设成最低（15），不会抢占
     * 串口和编码器相关的中断。 */
    if (SysTick_Config(SystemCoreClock / 1000U) != 0U) {
        /* 装不进去说明时钟配置异常，死等便于发现 */
        while (1) {
        }
    }
}

uint32_t Timer_GetTick(void)
{
    return Timer_Tick;
}

/* 1ms 中断：只做加一 */
void SysTick_Handler(void)
{
    Timer_Tick++;
}
