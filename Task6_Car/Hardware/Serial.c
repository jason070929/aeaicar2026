#include "stm32f10x.h"
#include "Serial.h"
#include "Timer.h"

/* ============================================================
 *  接收缓冲区
 *  RxBuf 是中断和主循环之间的"传送带"：中断只管往里放，
 *  主循环只管从另一头取，两边互不阻塞
 * ============================================================ */
#define RX_BUF_SIZE     256
#define LINE_BUF_SIZE   64

/* 收完最后一个字节后静默这么久，就把已收到的内容当成一条完整命令。
 * 这一步是为了兼容"不发换行符"的串口助手：你发完 A,100 停手，
 * 30ms 后固件自己就把这条命令交出去执行了。 */
#define CMD_IDLE_MS     30

static volatile uint8_t  RxBuf[RX_BUF_SIZE];
static volatile uint16_t RxHead = 0;        /* 中断写入位置 */
static volatile uint16_t RxTail = 0;        /* 主循环读取位置 */

/* ============================================================
 *  初始化 USART1 + 接收中断
 * ============================================================ */
void Serial_Init(void)
{
    GPIO_InitTypeDef  GPIO_InitStructure;
    USART_InitTypeDef USART_InitStructure;
    NVIC_InitTypeDef  NVIC_InitStructure;

    RCC_APB2PeriphClockCmd(RCC_APB2Periph_USART1 | RCC_APB2Periph_GPIOA, ENABLE);

    /* PA9  TX  复用推挽输出 */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_AF_PP;
    GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_9;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    /* PA10 RX  上拉输入（悬空时不会被干扰成随机数据） */
    GPIO_InitStructure.GPIO_Mode  = GPIO_Mode_IPU;
    GPIO_InitStructure.GPIO_Pin   = GPIO_Pin_10;
    GPIO_Init(GPIOA, &GPIO_InitStructure);

    USART_InitStructure.USART_BaudRate            = 115200;
    USART_InitStructure.USART_WordLength          = USART_WordLength_8b;
    USART_InitStructure.USART_StopBits            = USART_StopBits_1;
    USART_InitStructure.USART_Parity              = USART_Parity_No;
    USART_InitStructure.USART_HardwareFlowControl = USART_HardwareFlowControl_None;
    USART_InitStructure.USART_Mode                = USART_Mode_Tx | USART_Mode_Rx;
    USART_Init(USART1, &USART_InitStructure);

    /* 开启接收非空中断 */
    USART_ITConfig(USART1, USART_IT_RXNE, ENABLE);

    NVIC_InitStructure.NVIC_IRQChannel                   = USART1_IRQn;
    NVIC_InitStructure.NVIC_IRQChannelPreemptionPriority = 1;
    NVIC_InitStructure.NVIC_IRQChannelSubPriority        = 0;
    NVIC_InitStructure.NVIC_IRQChannelCmd                = ENABLE;
    NVIC_Init(&NVIC_InitStructure);

    USART_Cmd(USART1, ENABLE);
}

/* ============================================================
 *  发送一个字节（带超时，万一串口线掉了也不会死等）
 * ============================================================ */
void Serial_SendByte(uint8_t byte)
{
    uint32_t guard = 0;

    USART_SendData(USART1, byte);
    while (USART_GetFlagStatus(USART1, USART_FLAG_TXE) == RESET) {
        if (++guard > 200000u) {
            break;
        }
    }
}

/* ============================================================
 *  发送字符串
 * ============================================================ */
void Serial_SendString(const char *str)
{
    while (*str != '\0') {
        Serial_SendByte((uint8_t)(*str));
        str++;
    }
}

/* ============================================================
 *  接收中断：只做"搬字节"这一件事
 *  绝对不要在中断里解析字符串、刷 OLED、调 Delay
 * ============================================================ */
void USART1_IRQHandler(void)
{
    if (USART_GetITStatus(USART1, USART_IT_RXNE) != RESET) {
        uint8_t  data = (uint8_t)USART_ReceiveData(USART1);
        uint16_t next = (uint16_t)((RxHead + 1) % RX_BUF_SIZE);

        if (next != RxTail) {           /* 缓冲区没满才存，满了就丢弃 */
            RxBuf[RxHead] = data;
            RxHead = next;
        }
        /* 读 DR 已经清掉了 RXNE，不需要再手动清标志 */
    }
}

/* ============================================================
 *  非阻塞取一行
 *  两种情况都认为"取到了一条命令"：
 *    1. 收到了 \r 或 \n              （串口助手勾了"发送新行"）
 *    2. 收完最后一个字节后静默超过 CMD_IDLE_MS 毫秒（没勾发送新行）
 *  返回 1 表示 buf 里是一条完整命令
 * ============================================================ */
uint8_t Serial_GetLine(char *buf, uint16_t maxLen)
{
    static char     line[LINE_BUF_SIZE];
    static uint16_t lineLen = 0;
    static uint32_t lastByteTick = 0;
    uint8_t         finished = 0;
    uint16_t        i;

    while (RxTail != RxHead) {
        uint8_t c = RxBuf[RxTail];
        RxTail = (uint16_t)((RxTail + 1) % RX_BUF_SIZE);
        lastByteTick = Timer_GetTick();

        if (c == '\r' || c == '\n') {
            if (lineLen > 0) {          /* 空行直接忽略 */
                line[lineLen] = '\0';
                finished = 1;
                break;
            }
        } else if (lineLen < (LINE_BUF_SIZE - 1)) {
            line[lineLen] = (char)c;
            lineLen++;
        }
        /* 超过 LINE_BUF_SIZE 的多余字符直接丢掉 */
    }

    /* 没有换行符时，靠"静默超时"把命令切出来 */
    if (!finished && lineLen > 0 &&
        (uint32_t)(Timer_GetTick() - lastByteTick) >= CMD_IDLE_MS) {
        line[lineLen] = '\0';
        finished = 1;
    }

    if (finished) {
        for (i = 0; i < lineLen && i < (maxLen - 1); i++) {
            buf[i] = line[i];
        }
        buf[i] = '\0';
        lineLen = 0;
        return 1;
    }
    return 0;
}
