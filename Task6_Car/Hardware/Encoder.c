#include "stm32f10x.h"
#include "Encoder.h"

#define ENC_PORT            GPIOB
#define ENC_RCC             RCC_APB2Periph_GPIOB
#define ENC_PIN_A           GPIO_Pin_0
#define ENC_PIN_B           GPIO_Pin_1
#define ENC_PIN_SW          GPIO_Pin_15

#define BTN_DEBOUNCE_MS     10

/* 四状态判向表：索引 = (上次状态 << 2) | 本次状态，状态 = (A << 1) | B */
static const int8_t EncTable[16] = {
     0, -1,  1,  0,
     1,  0,  0, -1,
    -1,  0,  0,  1,
     0,  1, -1,  0
};

static uint8_t  Enc_Last = 0;
static int16_t  Enc_Sum = 0;

static uint8_t  Btn_Stable = 1;     /* 1 = 松开 */
static uint8_t  Btn_Count = 0;
static uint8_t  Btn_Event = 0;

/* ============================================================
 *  初始化：三个脚都配上拉输入
 * ============================================================ */
void Encoder_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStructure;

    RCC_APB2PeriphClockCmd(ENC_RCC, ENABLE);

    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_IPU;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_InitStructure.GPIO_Pin   = ENC_PIN_A | ENC_PIN_B | ENC_PIN_SW;
    GPIO_Init(ENC_PORT, &GPIO_InitStructure);

    Enc_Last = (uint8_t)(((GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_A) ? 1 : 0) << 1) |
                          (GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_B) ? 1 : 0));
    Enc_Sum  = 0;
    Btn_Stable = 1;
    Btn_Count  = 0;
    Btn_Event  = 0;
}

/* ============================================================
 *  每 1ms 调一次：读 A/B 解方向；顺便给按键消抖
 * ============================================================ */
void Encoder_Poll(void)
{
    uint8_t a = (uint8_t)(GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_A) ? 1 : 0);
    uint8_t b = (uint8_t)(GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_B) ? 1 : 0);
    uint8_t cur = (uint8_t)((a << 1) | b);

    if (cur != Enc_Last) {
        Enc_Sum = (int16_t)(Enc_Sum + EncTable[(uint8_t)((Enc_Last << 2) | cur)]);
        Enc_Last = cur;
    }

    /* ---- 按键消抖 ---- */
    if ((GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_SW) ? 1 : 0) != Btn_Stable) {
        Btn_Count++;
        if (Btn_Count >= BTN_DEBOUNCE_MS) {
            Btn_Count = 0;
            Btn_Stable = (uint8_t)((GPIO_ReadInputDataBit(ENC_PORT, ENC_PIN_SW) ? 1 : 0));
            if (Btn_Stable == 0) {
                Btn_Event = 1;          /* 刚按下 */
            }
        }
    } else {
        Btn_Count = 0;
    }
}

/* ============================================================
 *  取走转过的格数（正 = 一个方向，负 = 反方向）
 * ============================================================ */
int16_t Encoder_GetSteps(void)
{
    int16_t steps = (int16_t)(Enc_Sum / 4);

    Enc_Sum -= steps * 4;
    return steps;
}

/* ============================================================
 *  取按键事件
 * ============================================================ */
uint8_t Encoder_GetButton(void)
{
    uint8_t e = Btn_Event;

    Btn_Event = 0;
    return e;
}
