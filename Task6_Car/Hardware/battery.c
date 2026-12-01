#include "stm32f10x.h"
#include "battery.h"

/* ============================================================
 *  ADC1_IN4 (PA4) 单次转换读电池电压
 *
 *  用单次转换 + 8 次平均，而不是连续扫描：
 *      电池电压变化很慢，没必要占着 DMA，每 100ms 读一次足够。
 *      8 次平均是为了压掉电机 PWM 带来的电源纹波。
 * ============================================================ */

static uint16_t lastMv = 12000U;

void Battery_Init(void)
{
    GPIO_InitTypeDef      GPIO_InitStructure;
    ADC_InitTypeDef       ADC_InitStructure;

    RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA | RCC_APB2Periph_ADC1, ENABLE);
    RCC_ADCCLKConfig(RCC_PCLK2_Div6);          /* 72/6 = 12MHz，低于 14MHz 上限 */

    /* PA4 模拟输入 */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_AIN;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_4;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    ADC_DeInit(ADC1);
    ADC_InitStructure.ADC_Mode               = ADC_Mode_Independent;
    ADC_InitStructure.ADC_ScanConvMode       = DISABLE;
    ADC_InitStructure.ADC_ContinuousConvMode = DISABLE;
    ADC_InitStructure.ADC_ExternalTrigConv   = ADC_ExternalTrigConv_None;
    ADC_InitStructure.ADC_DataAlign          = ADC_DataAlign_Right;
    ADC_InitStructure.ADC_NbrOfChannel       = 1;
    ADC_Init(ADC1, &ADC_InitStructure);

    ADC_Cmd(ADC1, ENABLE);

    /* 校准，否则读数会偏几十毫伏 */
    ADC_ResetCalibration(ADC1);
    while (ADC_GetResetCalibrationStatus(ADC1) == SET) {
    }
    ADC_StartCalibration(ADC1);
    while (ADC_GetCalibrationStatus(ADC1) == SET) {
    }
}

static uint16_t Battery_ReadRaw(void)
{
    ADC_RegularChannelConfig(ADC1, ADC_Channel_4, 1, ADC_SampleTime_55Cycles5);
    ADC_SoftwareStartConvCmd(ADC1, ENABLE);
    while (ADC_GetFlagStatus(ADC1, ADC_FLAG_EOC) == RESET) {
    }
    return ADC_GetConversionValue(ADC1);
}

uint16_t Battery_ReadMv(void)
{
    uint32_t sum = 0;
    uint8_t  i;

    for (i = 0; i < 8U; i++) {
        sum += Battery_ReadRaw();
    }
    sum /= 8U;

    /* 12 位 ADC：raw / 4095 * 3300mV，再乘分压比 */
    lastMv = (uint16_t)((float)sum * 3300.0f / 4095.0f
                        * BATTERY_DIVIDER_RATIO);
    return lastMv;
}

uint8_t Battery_IsLow(void)
{
    return (uint8_t)(lastMv < BATTERY_LOW_MV);
}
