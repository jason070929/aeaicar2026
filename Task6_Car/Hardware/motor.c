#include "stm32f10x.h"
#include "motor.h"

/* ============================================================
 *  L298N 双路电机驱动
 *
 *  一路电机需要 3 根线：
 *      EN  = PWM，决定"转多快"（占空比）
 *      IN1 = 方向
 *      IN2 = 方向
 *
 *      IN1=1 IN2=0  ->  正转
 *      IN1=0 IN2=1  ->  反转
 *      IN1=0 IN2=0  ->  断电滑行
 *      IN1=1 IN2=1  ->  刹车（电机两端被短接）
 *
 *  注意 L298N 内部有约 1.5~2V 的压降，12.6V 电池实际到电机只有
 *  10.5V 左右，车速比标称 333rpm 慢 10~15%，这是正常的，别为此换电机。
 * ============================================================ */

static int16_t deadzone = MOTOR_DEADZONE;

/* ------------------------------------------------------------
 *  死区补偿：占空比落在 0~deadzone 之间时电机根本不转，
 *  直接线性映射会把这一小段浪费掉。这里把它抬到 deadzone 以上。
 * ------------------------------------------------------------ */
static int16_t Motor_Compensate(int16_t duty)
{
    int16_t mag;
    int16_t sign;

    if (duty > 0) {
        sign = 1;
        mag  = duty;
    } else if (duty < 0) {
        sign = -1;
        mag  = (int16_t)(-duty);
    } else {
        return 0;
    }

    if (mag > 1000) {
        mag = 1000;
    }
    /* 死区补偿：线性抬升，不是放大
     *   输入 0    -> 输出 0（停）
     *   输入 1    -> 输出 deadzone（刚好起步）
     *   输入 1000 -> 输出 1000（满速）
     * 原先的写法是"整体放大"，最小指令也会给一大截，起步会猛冲一下。 */
    if (deadzone > 0 && deadzone < 900) {
        mag = (int16_t)(deadzone + ((int32_t)mag * (1000 - deadzone)) / 1000);
    }
    if (mag > 1000) {
        mag = 1000;
    }

    return (int16_t)(sign * mag);
}

/* 占空比 0~1000 -> 比较值 0~3599 */
static void Motor_SetCcr(uint16_t compare)
{
    TIM_SetCompare1(TIM4, compare);
}

static void Motor_SetCcr2(uint16_t compare)
{
    TIM_SetCompare2(TIM4, compare);
}

static uint16_t Motor_DutyToCcr(int16_t mag)
{
    return (uint16_t)((uint32_t)mag * (MOTOR_PWM_PERIOD + 1U) / 1000U);
}

void Motor_Init(void)
{
    GPIO_InitTypeDef        GPIO_InitStructure;
    TIM_TimeBaseInitTypeDef TIM_TimeBaseStructure;
    TIM_OCInitTypeDef       TIM_OCInitStructure;

    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB, ENABLE);
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM4, ENABLE);

    /* PB6/PB7 复用推挽输出，接 L298N 的 ENA/ENB */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_AF_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_6 | GPIO_Pin_7;
    GPIO_Init(GPIOB, &GPIO_InitStructure);

    /* PB12~PB15 普通推挽输出，接 IN1~IN4 */
    GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;
    GPIO_InitStructure.GPIO_Pin  = GPIO_Pin_12 | GPIO_Pin_13 |
                                   GPIO_Pin_14 | GPIO_Pin_15;
    GPIO_Init(GPIOB, &GPIO_InitStructure);
    GPIO_ResetBits(GPIOB, GPIO_Pin_12 | GPIO_Pin_13 |
                          GPIO_Pin_14 | GPIO_Pin_15);

    /* 72MHz 不分频，周期 3600 个数 = 20kHz */
    TIM_TimeBaseStructInit(&TIM_TimeBaseStructure);
    TIM_TimeBaseStructure.TIM_Prescaler     = 0;
    TIM_TimeBaseStructure.TIM_Period        = MOTOR_PWM_PERIOD;
    TIM_TimeBaseStructure.TIM_CounterMode   = TIM_CounterMode_Up;
    TIM_TimeBaseStructure.TIM_ClockDivision = TIM_CKD_DIV1;
    TIM_TimeBaseInit(TIM4, &TIM_TimeBaseStructure);

    TIM_OCStructInit(&TIM_OCInitStructure);
    TIM_OCInitStructure.TIM_OCMode      = TIM_OCMode_PWM1;
    TIM_OCInitStructure.TIM_OutputState = TIM_OutputState_Enable;
    TIM_OCInitStructure.TIM_OCPolarity  = TIM_OCPolarity_High;
    TIM_OCInitStructure.TIM_Pulse       = 0;

    TIM_OC1Init(TIM4, &TIM_OCInitStructure);
    TIM_OC1PreloadConfig(TIM4, TIM_OCPreload_Enable);

    TIM_OCInitStructure.TIM_Pulse = 0;
    TIM_OC2Init(TIM4, &TIM_OCInitStructure);
    TIM_OC2PreloadConfig(TIM4, TIM_OCPreload_Enable);

    TIM_ARRPreloadConfig(TIM4, ENABLE);
    TIM_Cmd(TIM4, ENABLE);

    Motor_Stop();
}

void Motor_SetDuty(int16_t left, int16_t right)
{
    int16_t l = Motor_Compensate(left);
    int16_t r = Motor_Compensate(right);

    /* ---- 左轮：PB12=IN1, PB13=IN2 ---- */
    if (l > 0) {
        GPIO_SetBits(GPIOB, GPIO_Pin_12);
        GPIO_ResetBits(GPIOB, GPIO_Pin_13);
        Motor_SetCcr(Motor_DutyToCcr(l));
    } else if (l < 0) {
        GPIO_ResetBits(GPIOB, GPIO_Pin_12);
        GPIO_SetBits(GPIOB, GPIO_Pin_13);
        Motor_SetCcr(Motor_DutyToCcr((int16_t)(-l)));
    } else {
        GPIO_ResetBits(GPIOB, GPIO_Pin_12 | GPIO_Pin_13);
        Motor_SetCcr(0);
    }

    /* ---- 右轮：PB14=IN3, PB15=IN4 ---- */
    if (r > 0) {
        GPIO_SetBits(GPIOB, GPIO_Pin_14);
        GPIO_ResetBits(GPIOB, GPIO_Pin_15);
        Motor_SetCcr2(Motor_DutyToCcr(r));
    } else if (r < 0) {
        GPIO_ResetBits(GPIOB, GPIO_Pin_14);
        GPIO_SetBits(GPIOB, GPIO_Pin_15);
        Motor_SetCcr2(Motor_DutyToCcr((int16_t)(-r)));
    } else {
        GPIO_ResetBits(GPIOB, GPIO_Pin_14 | GPIO_Pin_15);
        Motor_SetCcr2(0);
    }
}

void Motor_Stop(void)
{
    GPIO_ResetBits(GPIOB, GPIO_Pin_12 | GPIO_Pin_13 |
                          GPIO_Pin_14 | GPIO_Pin_15);
    Motor_SetCcr(0);
    Motor_SetCcr2(0);
}

void Motor_Brake(void)
{
    GPIO_SetBits(GPIOB, GPIO_Pin_12 | GPIO_Pin_13 |
                        GPIO_Pin_14 | GPIO_Pin_15);
    Motor_SetCcr(0);
    Motor_SetCcr2(0);
}

void Motor_SetDeadzone(int16_t dz)
{
    if (dz >= 0 && dz < 500) {
        deadzone = dz;
    }
}
