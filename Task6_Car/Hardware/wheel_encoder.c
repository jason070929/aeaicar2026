#include "stm32f10x.h"
#include "wheel_encoder.h"

/* ============================================================
 *  车轮编码器驱动（定时器编码器接口模式）
 *
 *  原理：
 *      定时器工作在"编码器模式"时，硬件自己看 A/B 两相的相位关系，
 *      正转加、反转减，完全不用 CPU 参与，也不会丢脉冲。
 *      我们只要每 10ms 读一次计数器，和上次的值做差，就是这 10ms
 *      转过的脉冲数。
 *
 *  为什么可以放心用 int16_t 做差：
 *      计数器是 16 位的，10ms 内转不到 32767 个脉冲，
 *      所以 (int16_t)(now - last) 在计数器回绕时依然得到正确的增量。
 * ============================================================ */

static int16_t lastL    = 0;
static int16_t lastR    = 0;
static int16_t deltaL   = 0;
static int16_t deltaR   = 0;
static float   speedL   = 0.0f;
static float   speedR   = 0.0f;
static float   ppm      = ENC_PPM_DEFAULT;
static int32_t totalL   = 0;
static int32_t totalR   = 0;

/* ------------------------------------------------------------
 *  把某个定时器配成编码器接口模式
 * ------------------------------------------------------------ */
static void Encoder_TimInit(TIM_TypeDef *TIMx)
{
    TIM_TimeBaseInitTypeDef TIM_TimeBaseStructure;
    TIM_ICInitTypeDef       TIM_ICInitStructure;

    TIM_TimeBaseStructInit(&TIM_TimeBaseStructure);
    TIM_TimeBaseStructure.TIM_Prescaler     = 0;         /* 不分频，分辨率最高 */
    TIM_TimeBaseStructure.TIM_Period        = 65535;     /* 让计数器自然回绕 */
    TIM_TimeBaseStructure.TIM_CounterMode   = TIM_CounterMode_Up;
    TIM_TimeBaseStructure.TIM_ClockDivision = TIM_CKD_DIV1;
    TIM_TimeBaseInit(TIMx, &TIM_TimeBaseStructure);

    /* 先给两个通道配输入滤波，滤掉电机换向时的毛刺 */
    TIM_ICStructInit(&TIM_ICInitStructure);
    TIM_ICInitStructure.TIM_Channel  = TIM_Channel_1;
    TIM_ICInitStructure.TIM_ICFilter = 0x0F;
    TIM_ICInit(TIMx, &TIM_ICInitStructure);

    TIM_ICInitStructure.TIM_Channel  = TIM_Channel_2;
    TIM_ICInitStructure.TIM_ICFilter = 0x0F;
    TIM_ICInit(TIMx, &TIM_ICInitStructure);

    /* TI1 和 TI2 都参与计数 = 4 倍频（AB 相的上升沿下降沿都算） */
    TIM_EncoderInterfaceConfig(TIMx, TIM_EncoderMode_TI12,
                               TIM_ICPolarity_Rising, TIM_ICPolarity_Rising);

    TIM_SetCounter(TIMx, 0);
    TIM_Cmd(TIMx, ENABLE);
}

void WheelEncoder_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStructure;

    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA, ENABLE);
    RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM2 | RCC_APB1Periph_TIM3, ENABLE);

    /* PA0/PA1 左轮，PA6/PA7 右轮，上拉输入 */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_IPU;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_0 | GPIO_Pin_1;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    GPIO_InitStructure.GPIO_Pin = GPIO_Pin_6 | GPIO_Pin_7;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    Encoder_TimInit(TIM2);
    Encoder_TimInit(TIM3);

    WheelEncoder_Reset();
}

void WheelEncoder_Update(void)
{
    int16_t nowL = (int16_t)TIM_GetCounter(TIM2);
    int16_t nowR = (int16_t)TIM_GetCounter(TIM3);

    deltaL = (int16_t)(nowL - lastL);
    deltaR = (int16_t)(nowR - lastR);

    /* 抗干扰：10ms 内最多走 11mm（约 72 个脉冲），超过 100 的必然是
     * 电机换向时在编码器线上感应出的毛刺。直接丢弃，用上一次的正常值顶替
     * （限幅到 100 仍然会灌进一个假速度，PID 会猛打一鞭）。 */
    {
        static int16_t goodL = 0;
        static int16_t goodR = 0;

        if (deltaL > 100 || deltaL < -100) { deltaL = goodL; } else { goodL = deltaL; }
        if (deltaR > 100 || deltaR < -100) { deltaR = goodR; } else { goodR = deltaR; }
    }
    lastL  = nowL;
    lastR  = nowR;

    totalL += (int32_t)deltaL;
    totalR += (int32_t)deltaR;

    /* 脉冲 -> 毫米：delta / ppm * 1000 是这 10ms 走的毫米数，
     * 再乘 100 就是每秒毫米数 */
    {
        float rawL = (float)deltaL * (float)ENC_LEFT_DIR  / ppm * 1000.0f
                     * (1000.0f / ENC_PERIOD_MS);
        float rawR = (float)deltaR * (float)ENC_RIGHT_DIR / ppm * 1000.0f
                     * (1000.0f / ENC_PERIOD_MS);

        /* 一阶低通：单次 10ms 测量的量化噪声约 ±15mm/s，不滤的话
         * PID 会把噪声当成真实波动去追，表现就是"疙瘩疙瘩"地抖。 */
        speedL += 0.4f * (rawL - speedL);
        speedR += 0.4f * (rawR - speedR);
    }
}

int16_t WheelEncoder_DeltaL(void)
{
    return (int16_t)((float)deltaL * (float)ENC_LEFT_DIR);
}

int16_t WheelEncoder_DeltaR(void)
{
    return (int16_t)((float)deltaR * (float)ENC_RIGHT_DIR);
}

float WheelEncoder_SpeedL(void)
{
    return speedL;
}

float WheelEncoder_SpeedR(void)
{
    return speedR;
}

float WheelEncoder_SpeedAvg(void)
{
    return (speedL + speedR) * 0.5f;
}

int32_t WheelEncoder_TotalL(void)
{
    return (int32_t)((float)totalL * (float)ENC_LEFT_DIR);
}

int32_t WheelEncoder_TotalR(void)
{
    return (int32_t)((float)totalR * (float)ENC_RIGHT_DIR);
}

void WheelEncoder_Reset(void)
{
    lastL  = (int16_t)TIM_GetCounter(TIM2);
    lastR  = (int16_t)TIM_GetCounter(TIM3);
    deltaL = 0;
    deltaR = 0;
    speedL = 0.0f;
    speedR = 0.0f;
    totalL = 0;
    totalR = 0;
}

void WheelEncoder_SetPpm(float v)
{
    if (v > 1.0f) {
        ppm = v;
    }
}

float WheelEncoder_GetPpm(void)
{
    return ppm;
}
