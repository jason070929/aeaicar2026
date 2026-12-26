# -*- coding: utf-8 -*-
"""生成《AEAI 三轮考核 · 项目总结》PPT。深色主题，16:9。"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "AEAI三轮考核_项目总结_贾思恩.pptx")

BG = "0C141B"
PANEL = "15242F"
PANEL2 = "19323C"
BORDER = "2B4252"
ACC = "3FDBA4"
TXT = "E8F2F8"
DIM = "92A8B6"
DIM2 = "5E7686"
AMBER = "F2B64B"
RED = "F07C72"
FONT = "Microsoft YaHei"

W, H = 13.333, 7.5

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


def set_run(run, size=16, color=TXT, bold=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    run.font.name = FONT
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn('a:ea'))
    if ea is None:
        ea = rPr.makeelement(qn('a:ea'), {})
        rPr.append(ea)
    ea.set('typeface', FONT)


def new_slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = rgb(BG)
    bg.line.fill.background()
    bg.shadow.inherit = False
    return s


def add_text(s, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT):
    """paras: list of dict(text=..., size=..., color=..., bold=..., runs=[(t,size,color,bold)])"""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(0)
    tf.vertical_anchor = anchor
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = p.get('align', align)
        para.space_after = Pt(p.get('space_after', 4))
        para.space_before = Pt(p.get('space_before', 0))
        if 'line' in p:
            para.line_spacing = p['line']
        runs = p.get('runs')
        if runs is None:
            runs = [(p.get('text', ''), p.get('size', 16), p.get('color', TXT), p.get('bold', False))]
        for tup in runs:
            r = para.add_run()
            r.text = tup[0]
            set_run(r, tup[1], tup[2], tup[3])
    return tb


def P(text, size=16, color=TXT, bold=False, **kw):
    d = dict(text=text, size=size, color=color, bold=bold)
    d.update(kw)
    return d


def card(s, x, y, w, h, fill=PANEL, line=BORDER, radius=0.08, width=1.0):
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    shp.line.color.rgb = rgb(line)
    shp.line.width = Pt(width)
    shp.shadow.inherit = False
    try:
        shp.adjustments[0] = radius
    except Exception:
        pass
    return shp


def rect(s, x, y, w, h, color, line=None):
    shp = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(color)
    if line:
        shp.line.color.rgb = rgb(line)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def head(s, tag, title, sub=None):
    add_text(s, 0.65, 0.30, 10, 0.3, [P(tag, 10.5, ACC, True)])
    add_text(s, 0.65, 0.56, 12.0, 0.62, [P(title, 27, TXT, True)])
    ly = 1.20
    if sub:
        add_text(s, 0.65, 1.19, 12.0, 0.3, [P(sub, 12.5, DIM)])
        ly = 1.55
    bar = rect(s, 0.65, ly, 0.60, 0.05, ACC)
    return ly + 0.20


def footer(s):
    idx = len(prs.slides)
    add_text(s, 0.65, 7.13, 6.5, 0.25, [P('AEAI 三轮考核 · 地面小车 × 地面站 · 贾思恩', 8.5, DIM2)])
    add_text(s, 11.8, 7.13, 0.9, 0.25, [P('%02d' % idx, 9.5, DIM2, False, align=PP_ALIGN.RIGHT)])


def notes(s, text):
    s.notes_slide.notes_text_frame.text = text


def table(s, x, y, w, h, rows, col_w=None, fs=12.5, header=True, row_h=None):
    """rows: list of list of str 或 (text, color, bold)"""
    nr = len(rows)
    nc = len(rows[0])
    gf = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
    rh = row_h if row_h else (h / nr)
    for r in range(nr):
        tbl.rows[r].height = Inches(rh if isinstance(rh, (int, float)) else rh[r])
        for c in range(nc):
            cell = tbl.cell(r, c)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            v = rows[r][c]
            if isinstance(v, tuple):
                text, col, bold = v[0], v[1], v[2]
            else:
                text, col, bold = v, (ACC if (header and r == 0) else TXT), (header and r == 0)
            tf = cell.text_frame
            tf.word_wrap = True
            para = tf.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT
            run = para.add_run()
            run.text = text
            set_run(run, fs, col, bold)
            cell.fill.solid()
            if r == 0 and header:
                cell.fill.fore_color.rgb = rgb(PANEL2)
            else:
                cell.fill.fore_color.rgb = rgb(PANEL if r % 2 else "12202A")
    return tbl


def pic(s, name, x, y, w=None, h=None):
    path = os.path.join(HERE, name)
    if w is not None:
        return s.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
    return s.shapes.add_picture(path, Inches(x), Inches(y), height=Inches(h))


# =====================================================================
# 01 封面
# =====================================================================
s = new_slide()
add_text(s, 0.85, 0.72, 11, 0.35, [P('AEAI 具身智能部 · 无人机方向嵌入式软件组 · 终轮考核', 13, ACC, True)])
add_text(s, 0.82, 1.95, 11.8, 1.0, [P('从一块 STM32 到一辆会听话的小车', 46, TXT, True)])
add_text(s, 0.85, 3.20, 11, 0.5, [P('地面小车 × 地面站 · 三轮考核项目总结', 22, DIM)])
rect(s, 0.87, 4.05, 0.75, 0.06, ACC)
add_text(s, 0.85, 4.35, 11.5, 0.45,
         [P('贾思恩   |   2026.12.01 — 12.26   |   STM32F103C8T6 · L298N · JGB37-520 · MPU6050 · HC-05', 13.5, DIM)])
add_text(s, 8.7, 5.35, 4.0, 1.1, [P('26 天', 60, '1E3A44', True, align=PP_ALIGN.RIGHT)])
add_text(s, 8.7, 6.45, 4.0, 0.4, [P('任务书 → 跑起来', 12, DIM2, False, align=PP_ALIGN.RIGHT)])
notes(s, '开场：这是一次从零开始的项目。26 天里，我把一块 STM32 变成了一辆能测速、能走直、能被点击导航的小车，并且有一个实时显示它的地面站。')

# =====================================================================
# 02 目录
# =====================================================================
s = new_slide()
y0 = head(s, 'CONTENTS', '路线图')
items = [
    ('01', '拆题与选型', '把任务书变成一张能采购的硬件清单'),
    ('02', '先让轮子转起来', '电机 · 编码器 · 速度环'),
    ('03', '让它走直、走准', '航向环 · 点击导航'),
    ('04', '让它被看见、被指挥', '通信协议 · 地面站'),
    ('05', '复盘', '踩过的坑 · 学到的东西 · 反思'),
]
yy = y0 + 0.02
for num, tt, dd in items:
    add_text(s, 0.65, yy, 0.9, 0.6, [P(num, 30, ACC, True)])
    add_text(s, 1.55, yy + 0.02, 4.6, 0.42, [P(tt, 20, TXT, True)])
    add_text(s, 6.4, yy + 0.10, 6.3, 0.35, [P(dd, 14, DIM)])
    yy += 1.03
footer(s)
notes(s, '整份汇报按“先做什么、怎么做、踩了什么坑”的顺序展开，最后用数据对照任务书。')

# =====================================================================
# 03 时间线
# =====================================================================
s = new_slide()
y0 = head(s, 'TIMELINE — 12.01 → 12.26', '这 26 天，我做了什么')
tl = [
    ('12.01 – 12.03', '立项', ['拆任务书：车 / 站 / 交付', '选型下单、建 GitHub', 'Keil 工程 + 地面站雏形']),
    ('12.04 – 12.13', '硬件 · 执行', ['装底盘、接电源；电机自检', '编码器标定：PPM 6394', '开环表 → 速度环 500±10']),
    ('12.19 – 12.22', '感知 · 交互', ['DMP 出 yaw；蓝牙主从配对', '航向环 → 点击导航', '地面站：轨迹 / 曲线 / 控制']),
    ('12.23 – 12.25', '打磨', ['5m 自测改 5.05m 自动停', '直行中拖滑条实时调速', '纠偏增益对齐 · 自动走一圈']),
    ('12.26', '验收 · 收尾', ['5m 直线 10+ 次测量', '4 段验收视频录制 + 剪辑', '项目总结 PPT']),
]
x = 0.65
for date, tt, lines in tl:
    card(s, x, y0, 2.36, 4.15, PANEL, BORDER)
    add_text(s, x + 0.16, y0 + 0.22, 2.1, 0.3, [P(date, 10.5, ACC, True)])
    add_text(s, x + 0.16, y0 + 0.58, 2.1, 0.45, [P(tt, 18, TXT, True)])
    add_text(s, x + 0.16, y0 + 1.15, 2.1, 2.8,
             [P('· ' + l, 10.5, DIM, False, space_after=9) for l in lines])
    x += 2.41
add_text(s, 0.65, 6.72, 12.0, 0.3, [P('中间有两段因为上课 / 复习停过（12.07–11、12.14–18）——回来之后接着做。最后四天：打磨细节、拍验收视频、做 PPT。', 11.5, DIM2)])
footer(s)
notes(s, '几个关键节点：12.13 速度环稳定；12.19 拿到 yaw；12.20 蓝牙打通；12.21 航向环；12.22 导航闭环；12.23–26 打磨、录视频、做 PPT。')

# =====================================================================
# 04 拆题
# =====================================================================
s = new_slide()
y0 = head(s, '01 — 拆题', '任务书到底要什么？')
add_text(s, 0.65, y0, 12.0, 0.45,
         [P('“实现方式与界面风格不作统一要求，以功能正确、运行稳定、数据可靠为准。” —— 任务书', 13, AMBER)])
cards = [
    ('小车 · 执行端', ['直线行驶  δ < 1.0° / 5m', '自由控制 速度 / 转向 / 启停', '采集并回传 位置 · 方位 · 速度']),
    ('地面站 · 显示端', ['实时显示小车回传的信息', '图形化：位置 / 姿态 / 速度 / 轨迹', '点击界面任意处 → 小车前往该点']),
    ('工具 · 提交', ['VS Code + GitHub 管代码', '拍验证视频', '项目 URL 发到指定邮箱']),
]
x = 0.65
for tt, ls in cards:
    card(s, x, y0 + 0.65, 3.95, 3.05, PANEL, BORDER)
    add_text(s, x + 0.25, y0 + 0.85, 3.5, 0.4, [P(tt, 19, ACC, True)])
    add_text(s, x + 0.25, y0 + 1.42, 3.55, 2.0,
             [P('· ' + l, 13.5, TXT, False, space_after=12) for l in ls])
    x += 4.07
add_text(s, 0.65, y0 + 3.95, 12.0, 0.4,
         [P('我的理解：让车知道自己在哪、朝哪 → 让电脑知道车在哪、并且能指挥它。', 13.5, DIM)])
footer(s)
notes(s, '任务书讲了三个层面：小车、地面站、交付。硬指标只有一条：δ<1°/5m。其余按“功能正确、运行稳定、数据可靠”来做。')

# =====================================================================
# 05 硬件选型
# =====================================================================
s = new_slide()
y0 = head(s, '01 — 选型', '硬件：够用、好接、能测')
rows = [
    ['部件', '选型', '为什么选它'],
    ['电机', 'JGB37-520，12V，1:30 减速，11 线霍尔', '自带 AB 相编码器 → 能测速、能测距；配 65mm 橡胶轮'],
    ['驱动', 'L298N 双 H 桥', '2A/桥；板载 5V 稳压 → 直接给主控供电，少一个模块'],
    ['主控', 'STM32F103C8T6（Blue Pill）', '原计划 RCT6；写完代码核算资源后，发现 C8T6 够用'],
    ['姿态', 'MPU6050（GY-521）', '用片上 DMP 直接输出 yaw，省掉自己写姿态解算'],
    ['蓝牙', 'HC-05 × 2（一主一从）', '串口透传，电脑端就是一个普通 COM 口'],
    ['电池', '3S 锂电 2800mAh（12V）', '直接接 L298N；容量够跑一晚上测试'],
    ['显示', '0.96" OLED（SSD1306）', '在车上看模式、yaw、速度、电压'],
]
table(s, 0.65, y0, 12.0, 4.75, rows, col_w=[0.85, 3.05, 8.1], fs=12.5, row_h=[0.42, 0.6, 0.56, 0.6, 0.56, 0.56, 0.56, 0.56])
add_text(s, 0.65, y0 + 4.95, 12.0, 0.5,
         [P('原本还准备了降压模块——后来算了一下：L298N 板载的 5V 输出就够给主控供电，就没用它，还少一路接线。', 12, DIM)])
footer(s)
notes(s, '选型的原则：每一样都为了“能测、好接”。电机自带编码器；L298N 自带 5V；MPU6050 用 DMP 出 yaw；HC-05 当无线串口。')

# =====================================================================
# 06 C8T6 资源核算
# =====================================================================
s = new_slide()
y0 = head(s, '01 — 主控', '为什么最后用了 C8T6，而不是 RCT6')
# 左侧三个数字块
blocks = [('FLASH', '29.5 KB', '64 KB 的 46%', 0.46, ACC),
          ('RAM', '1.9 KB', '20 KB 的 9%', 0.09, ACC),
          ('外设', 'USART ×2 · 编码器接口 ×2 · PWM ×2', '够用', 0.0, AMBER)]
yy = y0
for name, big, sub, frac, col in blocks[:2]:
    card(s, 0.65, yy, 5.4, 1.35, PANEL, BORDER)
    add_text(s, 0.9, yy + 0.16, 1.3, 0.35, [P(name, 12, DIM, True)])
    add_text(s, 0.9, yy + 0.46, 2.3, 0.6, [P(big, 26, TXT, True)])
    add_text(s, 3.3, yy + 0.45, 2.5, 0.4, [P(sub, 13, DIM)])
    # 进度条
    rect(s, 0.9, yy + 1.02, 4.9, 0.10, '22343F')
    rect(s, 0.9, yy + 1.02, max(0.05, 4.9 * frac), 0.10, col)
    yy += 1.50
card(s, 0.65, yy, 5.4, 1.0, PANEL, BORDER)
add_text(s, 0.9, yy + 0.12, 1.3, 0.3, [P('外设', 12, DIM, True)])
add_text(s, 0.9, yy + 0.40, 5.0, 0.45, [P('2 路 USART · 2 个编码器接口 · 2 路 PWM · 软 I2C ×2', 13, TXT)])
# 右侧论述
add_text(s, 6.45, y0, 6.2, 4.8, [
    P('任务书推荐 STM32F103RCT6（至少）——一开始我也以为自己要换 RCT6。', 15, TXT, True, space_after=16),
    P('写完所有代码、编译一次之后，我算了一笔账：', 14, DIM, space_after=8),
    P('· Code 24.3 KB + RO 5.2 KB = 29.5 KB，64 KB Flash 用 46%；', 14, TXT, space_after=6),
    P('· ZI 1.9 KB，20 KB RAM 用 9%；', 14, TXT, space_after=6),
    P('· 两个 USART（调试 + 蓝牙）、两个定时器编码器接口、两路 PWM 全都装得下。', 14, TXT, space_after=16),
    P('结论：C8T6 刚好够用，不换板。省下了重新接线、迁移工程的时间；RCT6 留在抽屉里当升级备件。', 15, ACC, True),
])
footer(s)
notes(s, '这里讲的是“用数据做决定”：不是我非要省板子，而是编译结果显示资源够。Code=24260, RO=5228, ZI=1872。')

# =====================================================================
# 07 系统总览（架构图）
# =====================================================================
s = new_slide()
y0 = head(s, '02 — 系统总览', '一条链路：从点击鼠标，到轮子转起来')
pic(s, 'arch.png', 0.92, 1.42, w=11.5)
add_text(s, 0.65, 6.72, 12.0, 0.3,
         [P('上行：位置 / 姿态 / 速度 / 状态 —— 37 字节，16–21 Hz      下行：GOTO / MANUAL / STOP / 心跳 —— 16 字节，心跳 100 ms', 11.5, DIM2)])
footer(s)
notes(s, '整体结构：电脑的地面站通过 CH340 连 HC-05 主机，蓝牙无线到从机，再进 STM32 的 USART2。STM32 驱动 L298N，两个编码器和 MPU 把状态送回来。')

# =====================================================================
# 08 引脚分配
# =====================================================================
s = new_slide()
y0 = head(s, '02 — 接线', '引脚都接在哪（一张表能复现整个接线）')
rows = [
    ['模块', '信号', 'STM32 引脚', '备注'],
    ['L298N', 'ENA / ENB', 'B6 / B7', 'PWM 调速'],
    ['L298N', 'IN1 – IN4', 'B12 / B13 / B14 / B15', '转向'],
    ['左编码器', 'A / B', 'A0 / A1', 'TIM2 编码器接口'],
    ['右编码器', 'A / B', 'A6 / A7', 'TIM3 编码器接口'],
    ['MPU6050', 'SCL / SDA', 'B10 / B11', '软 I2C'],
    ['OLED', 'SCL / SDA', 'B8 / B9', '软 I2C'],
    ['HC-05 从机', 'TXD → A3 · RXD → A2', 'USART2', '115200'],
    ['CH340', 'TXD → A10 · RXD → A9', 'USART1', '115200 调试口'],
    ['EC11 旋钮', 'A / B / 按键', 'B0 / B1 / B5', '按键原本接 B15，撞 IN4'],
]
table(s, 0.65, y0, 12.0, 4.55, rows, col_w=[1.25, 2.75, 3.1, 4.9], fs=11.5, row_h=0.41)
add_text(s, 0.65, y0 + 4.7, 12.0, 0.4,
         [P('VCC：MPU / OLED / 编码器 = 3.3V，HC-05 = 5V；所有 GND 共地（面包板蓝色地轨统一汇一点）。', 12, DIM)])
footer(s)
notes(s, '这张表是接线的唯一依据。注意两处：编码器、MPU 都是 3.3V；HC-05 和 CH340 的 TX/RX 要交叉接。')

# =====================================================================
# 09 软件节拍
# =====================================================================
s = new_slide()
y0 = head(s, '02 — 软件架构', '没有 RTOS：四个时间片撑起整个系统')
beats = [
    ('10 ms', '控制环（最紧的截止期）', '编码器 → 速度 → 读 DMP yaw → 里程计 → 模式状态机 → v, w → 左右轮目标 → 前馈 + PID → PWM', ACC),
    ('40 ms', '遥测', '打包 37 字节上行帧 → USART2 → 蓝牙 → 地面站', TXT),
    ('100 ms', '显示', 'OLED 四行：X / Y、航向 / 速度 / 模式、导航状态、电压', TXT),
    ('随时', '命令', 'USART2 收到帧 → 校验 CRC → 解析命令 → 改状态机', DIM),
]
yy = y0
for t, tt, body, col in beats:
    card(s, 0.65, yy, 12.0, 0.98, PANEL, BORDER)
    add_text(s, 0.9, yy + 0.22, 1.1, 0.5, [P(t, 21, col, True)])
    add_text(s, 2.15, yy + 0.13, 2.6, 0.35, [P(tt, 14, TXT, True)])
    add_text(s, 2.15, yy + 0.50, 10.2, 0.35, [P(body, 12.5, DIM)])
    yy += 1.06
add_text(s, 0.65, yy + 0.08, 12.0, 0.35,
         [P('SysTick 1ms 提供节拍，DWT 周期计数器做微秒延时。主循环里用“时间戳差”决定该跑哪一块。', 12, DIM2)])
footer(s)
notes(s, '整个固件就是一个大循环 + 几个按时间戳分频的任务。控制环 10ms 跑一次，遥测 40ms，显示 100ms。')

# =====================================================================
# 10 复用二轮代码
# =====================================================================
s = new_slide()
y0 = head(s, '02 — 站在第二轮的肩膀上', '二轮写过的模块，这次直接拿来用')
rows = [
    ['二轮模块', '三轮里怎么用'],
    ['OLED.c / 字库', '直接复用，显示 X/Y、航向、速度、模式、状态'],
    ['MyI2C 软 I2C', '两路：B8/B9 给 OLED，B10/B11 给 MPU6050'],
    ['inv_mpu + dmp', '整包复用：dmp_read_fifo → 四元数 → yaw'],
    ['Serial.c（USART1）', '调试串口（115200）'],
    ['Servo / 云台单环', '删掉：从“舵机云台”变成“两轮差速 + 分层调度”'],
]
table(s, 0.65, y0, 8.2, 3.6, rows, col_w=[1.9, 6.3], fs=13, row_h=[0.45, 0.6, 0.6, 0.6, 0.6, 0.6])
card(s, 9.1, y0, 3.55, 3.6, PANEL2, ACC)
add_text(s, 9.35, y0 + 0.3, 3.1, 3.0, [
    P('复用的好处', 16, ACC, True, space_after=10),
    P('二轮驱动已经调通过，', 12.5, TXT, space_after=6),
    P('这次不用再踩 I2C、DMP 的坑，', 12.5, TXT, space_after=6),
    P('把时间留给真正的新问题：', 12.5, TXT, space_after=6),
    P('速度环、航向环、导航。', 12.5, ACC, True),
])
add_text(s, 0.65, y0 + 3.85, 12.0, 0.4,
         [P('新写的部分：编码器测速、里程计、速度环、航向环、导航状态机、协议帧、蓝牙、地面站。', 12, DIM)])
footer(s)
notes(s, '第二轮用的 OLED、软 I2C、MPU DMP、串口都是现成的。第三轮真正新写的是控制、导航和协议。')

# =====================================================================
# 11 开环 / 死区
# =====================================================================
s = new_slide()
y0 = head(s, '03 — 执行器', '第一关：让轮子听“占空比”的话')
add_text(s, 0.65, y0, 5.9, 3.6, [
    P('先让轮子转起来', 18, ACC, True, space_after=10),
    P('· 上电跑电机自检：确认左右轮能正转、反转，方向都对；', 13.5, TXT, space_after=10),
    P('· 死区：占空比低于 290 / 1000（29%）时电机不转 → 在 Motor_SetDuty 里做补偿；', 13.5, TXT, space_after=10),
    P('· 开环：D <占空比> 命令直接给 PWM，不看编码器——先摸清“给多少转多快”；', 13.5, TXT, space_after=10),
    P('· 测出的一张表，是后面速度环前馈的依据。', 13.5, TXT),
])
rows = [['命令', '实际 PWM', '实测速度'],
        ['D400', '57%', '215 mm/s  ⚠ 抖 ±30%'],
        ['D600', '72%', '478 mm/s'],
        ['D800', '86%', '778 mm/s'],
        ['D1000', '100%', '940 mm/s']]
table(s, 6.8, y0, 5.85, 2.7, rows, col_w=[1.0, 1.3, 3.55], fs=13, row_h=0.54)
add_text(s, 0.65, y0 + 3.85, 12.0, 0.75, [
    P('两个发现：① 满速只有 940 mm/s（理论约 1130）——L298N 压降 + 齿轮效率；', 13, DIM, space_after=4),
    P('② 低于约 57% PWM 是“粘滞区”，会抖 → 后面测试只用 500 mm/s 附近的速度。', 13, DIM),
])
footer(s)
notes(s, '开环是“不看反馈，直接给占空比”。实测发现死区 29%、满速 940、低速会抖。这张表直接决定了后面速度环怎么做。')

# =====================================================================
# 12 编码器
# =====================================================================
s = new_slide()
y0 = head(s, '03 — 传感器', '编码器：一个脉冲到底等于多少毫米？')
card(s, 0.65, y0, 6.0, 1.35, PANEL2, ACC)
add_text(s, 0.9, y0 + 0.22, 5.6, 0.9, [P('11 线 × 4 倍频 × 30 减速比 = 1320 计数 / 转', 22, ACC, True)])
add_text(s, 0.65, y0 + 1.55, 6.0, 2.4, [
    P('· 手转 5 圈 → 理论 6600 个计数', 14, TXT, space_after=5),
    P('   实测：cntL 6623，cntR 6556（误差 0.35% / 0.67%）', 13, DIM, space_after=12),
    P('· 推车 1 米 → 增量 6394 → 取 PPM = 6394', 14, TXT, space_after=5),
    P('   手转换算 6454，差 1% 是打滑', 13, DIM, space_after=12),
    P('· 之后：距离(mm) = 脉冲增量 ÷ 6394 × 1000', 14, TXT),
])
add_text(s, 6.95, y0, 5.7, 4.2, [
    P('手转那 5 圈，到底在干嘛？', 17, AMBER, True, space_after=10),
    P('1. 确认 A、B 两相都接对了——转一圈有数；', 13.5, TXT, space_after=8),
    P('2. 确认方向——向前推计数增加；', 13.5, TXT, space_after=8),
    P('3. 验证倍频和减速比：1320 × 5 = 6600 对不对；', 13.5, TXT, space_after=8),
    P('4. 算出 PPM，后面所有“位置”都从这个数来。', 13.5, TXT, space_after=14),
    P('位置是“算”的：', 14, ACC, True, space_after=6),
    P('每 10ms 取两轮增量 → 平均得 ds → 乘 cos/sin(yaw) → 累加 x、y', 12.5, TXT),
])
footer(s)
notes(s, '这一步最容易被跳过。手转五圈是为了做标定：确认倍频、方向，并得到 6394 脉冲每米，之后里程计才准。')

# =====================================================================
# 13 速度环
# =====================================================================
s = new_slide()
y0 = head(s, '03 — 速度环', '速度环：纯 PID 为什么会一直抖？')
card(s, 0.65, y0, 5.8, 2.35, PANEL, BORDER)
add_text(s, 0.9, y0 + 0.18, 5.3, 2.0, [
    P('第一版：只有 PID', 16, TXT, True, space_after=6),
    P('kp 3.2 · ki 0.35 · kd 0.05，输出限幅 ±1000', 12.5, DIM, space_after=8),
    P('结果：上电就“咕咕”抖，超调 → 反向修正 → 来回振荡 ±40%', 13, TXT, space_after=8),
    P('原因：死区占 29%，补偿后增益很陡；D 项被编码器毛刺放大（起步猛倒一下）。', 13, AMBER),
])
add_text(s, 6.7, y0, 6.0, 4.4, [
    P('第二版：查表前馈 + PI', 16, ACC, True, space_after=8),
    P('实测的“速度 → 占空比”前馈表：', 12.5, DIM, space_after=4),
    P('速度 mm/s   0      478     778     940', 13, TXT, space_after=2),
    P('占空比      281    600     800     1000', 13, ACC, True, space_after=8),
    P('· ff = 按目标速度在这张表里插值（“差不多对”的占空比）', 12.5, TXT, space_after=5),
    P('· PID 只修残差：kp 0.35 · ki 0.15 · kd 0 · 输出限幅 ±120', 12.5, TXT, space_after=5),
    P('· 前馈干大活，PID 干小活。', 14, AMBER, True),
])
add_text(s, 0.65, y0 + 3.95, 12.0, 0.4, [P('同样一套硬件，改了控制结构，振荡从 ±40% 缩到 ±2%。', 13, DIM)])
footer(s)
notes(s, '这是整个项目最重要的一个认识：执行器有非线性（死区），纯 PID 调不好；改成实测查表前馈，PID 只修小的残差。')

# =====================================================================
# 14 速度环实测截图
# =====================================================================
s = new_slide()
y0 = head(s, '03 — 速度环实测', '调好之后长什么样')
pic(s, 'gs_speedloop.png', 0.65, y0 + 0.05, w=7.5)
add_text(s, 8.45, y0 + 0.05, 4.2, 4.8, [
    P('目标 500 mm/s', 15, DIM, space_after=4),
    P('稳态 494 – 515', 30, ACC, True, space_after=4),
    P('误差 ±2%', 18, TXT, True, space_after=20),
    P('· 没有超调、没有持续振荡；', 13, TXT, space_after=8),
    P('· 停车时 391 → 270 → 246 → 41 → 0，平滑减速；', 13, TXT, space_after=8),
    P('· 截图里还能看到 "OK MANUAL 100"、"OK STOP" 的应答。', 13, TXT),
])
add_text(s, 0.65, 6.75, 12.0, 0.3, [P('串口助手截图：发 M100 → 连续输出 vL / vR / tgt；tgt=500 时两轮都在 500 左右。', 11, DIM2)])
footer(s)
notes(s, '这是串口助手里的真实输出。目标 500，实测 494 到 515，误差 2%。')

# =====================================================================
# 15 MPU6050 yaw
# =====================================================================
s = new_slide()
y0 = head(s, '04 — 航向', '航向：MPU6050 + DMP 给一个可信的 yaw')
add_text(s, 0.65, y0, 6.1, 4.5, [
    P('· 第二轮用过 MPU6050，这次直接复用 DMP：四元数 → yaw（度）', 13.5, TXT, space_after=12),
    P('· 上电第一帧记作零点（g_yawZero），从此显示从 0 开始', 13.5, TXT, space_after=12),
    P('· 手转验证：顺 90° → −80°；逆 90° → +100° → 增量 88~92°', 13.5, TXT, space_after=12),
    P('· 静止会漂 8~10° / 几分钟——没有磁力计，靠积分，正常', 13.5, TXT, space_after=12),
    P('· 坑：DMP 上电要先静止 8 秒，让它做完陀螺仪自校准', 13.5, AMBER),
])
card(s, 7.0, y0, 5.65, 3.4, PANEL2, ACC)
add_text(s, 7.3, y0 + 0.25, 5.1, 3.0, [
    P('yaw 是什么', 15, ACC, True, space_after=8),
    P('车头相对“起始方向”的夹角，逆时针为正，范围 ±180°。', 13, TXT, space_after=8),
    P('因为只用相对变化，零点选在哪不重要——但选一个固定零点，显示和里程计都好算。', 13, TXT, space_after=8),
    P('转 180° 后会从 +180 跳到 −180，这是正常的环绕。', 12.5, DIM),
])
footer(s)
notes(s, 'yaw 来自 MPU6050 的 DMP，上电第一帧作零点。手转 90 度看增量在 88 到 92 之间，说明可用。')

# =====================================================================
# 16 航向环
# =====================================================================
s = new_slide()
y0 = head(s, '04 — 航向环', '航向环：让车头一直指着目标方向')
card(s, 0.65, y0, 12.0, 1.25, PANEL2, BORDER)
add_text(s, 0.9, y0 + 0.18, 11.5, 0.95, [
    P('herr = wrap(目标航向 − yaw)     tw = clamp( −(Kp·herr + Ki·Σ herr·dt) , ±30°/s )', 13.5, TXT, True, space_after=5),
    P('vL = v − tw·b/2      vR = v + tw·b/2      （轮距 b = 150 mm）', 13.5, ACC, True),
])
cards2 = [
    ('坑 1：稳态总是偏 4°', '右轮比左轮弱约 10%，P 控制要“看到” 4° 的误差才能给出 13.5°/s 的修正量 → 加积分 I，把静差压到 0。'),
    ('坑 2：越纠越偏', '关掉环：27°/m；开着环：56°/m → 环在帮倒忙 → 符号取反（实测决定的）。'),
]
yy = y0 + 1.45
for tt, body in cards2:
    card(s, 0.65, yy, 12.0, 0.98, PANEL, BORDER)
    add_text(s, 0.9, yy + 0.12, 3.1, 0.4, [P(tt, 15, AMBER, True)])
    add_text(s, 4.05, yy + 0.14, 8.4, 0.75, [P(body, 12.5, TXT)])
    yy += 1.08
add_text(s, 0.65, yy + 0.05, 12.0, 0.45, [
    P('参数：KP 3.5 → 5.0，KI 0 → 2.5；限幅 ±30°/s    结果：三次直行 δ = 0.83° / 0.17° / 0.55°', 13, ACC, True)])
footer(s)
notes(s, '航向环是外环：算出想要转多快，再换算成左右轮差速。两个坑都是数据暴露出来的：稳态误差加积分；越纠越偏就取反。')

# =====================================================================
# 17 导航状态机
# =====================================================================
s = new_slide()
y0 = head(s, '04 — 导航', '点击地图之后，车做了什么')
steps = [('点击地图', '地面站发 GOTO(x, y)'), ('TURN', '原地转 · |误差|<2.5°'), ('停稳 350ms', '等惯性停下来'),
         ('DRIVE', '边走边算方位'), ('DONE', 'Motor_Stop()')]
x = 0.65
for i, (tt, dd) in enumerate(steps):
    card(s, x, y0, 2.2, 1.15, PANEL2 if i in (1, 3) else PANEL, ACC if i in (1, 3) else BORDER)
    add_text(s, x + 0.1, y0 + 0.17, 2.0, 0.4, [P(tt, 16, ACC if i in (1, 3) else TXT, True, align=PP_ALIGN.CENTER)])
    add_text(s, x + 0.1, y0 + 0.62, 2.0, 0.35, [P(dd, 10.5, DIM, False, align=PP_ALIGN.CENTER)])
    if i < 4:
        add_text(s, x + 2.2, y0 + 0.35, 0.4, 0.4, [P('→', 18, DIM2, True, align=PP_ALIGN.CENTER)])
    x += 2.42
add_text(s, 0.65, y0 + 1.45, 12.0, 3.7, [
    P('· Nav_Start：记下目标，用 atan2(dy, dx) 算出目标方位；', 13.5, TXT, space_after=9),
    P('· TURN：原地转，误差 < 2.5° 后先停 350ms（等惯性停住），再进 DRIVE；', 13.5, TXT, space_after=9),
    P('· DRIVE：每个周期重算方位与误差；距离 < 180 mm 开始减速（450→320 mm/s）；< 70 mm → DONE；', 13.5, TXT, space_after=9),
    P('· 临近目标若 |误差| > 30°（转不过弯）→ 回到 TURN 重新对准；', 13.5, TXT, space_after=9),
    P('· DONE → Motor_Stop()：直接关输出，不再让速度环去追“0 mm/s”。', 13.5, ACC),
])
footer(s)
notes(s, '导航就是一个状态机：先原地对准，停稳，再直行；每 10ms 用 atan2 重算方位。离目标 7cm 内算到位。')

# =====================================================================
# 18 导航调试
# =====================================================================
s = new_slide()
y0 = head(s, '04 — 导航调试', '三个“啊哈”时刻：不是调参，是找原因')
cases = [
    ('“点了右前方，TURN 了但车几乎不动”',
     'tv=0 时原地转的两轮目标只有 ±65 mm/s，掉进了粘滞区；反向轮前馈函数只算正数，给了 0。',
     '前馈支持负目标 + 原地转给最小占空比（450 → 后来 380）'),
    ('“到点了还在原地画圈”',
     'DONE 之后速度环还在追 “0 mm/s” → PID 反向猛给 → 轮子前后抽搐。',
     '到位直接 Motor_Stop()，不再让速度环追 0'),
    ('“转弯过头 / 绕着目标转”',
     '转得太快＋惯性；进了 ±2.5° 容差就立刻切走，冲过头；停车时又漂出容差被重新拉回 TURN。',
     '占空比 450→380；停稳 150→350ms；一旦开始停稳就走完；DRIVE 段也软启动'),
]
yy = y0
for tt, cause, fix in cases:
    card(s, 0.65, yy, 12.0, 1.28, PANEL, BORDER)
    add_text(s, 0.9, yy + 0.10, 3.9, 0.8, [P(tt, 13.5, AMBER, True)])
    add_text(s, 4.9, yy + 0.10, 7.5, 0.5, [P('原因：' + cause, 11.5, TXT)])
    add_text(s, 4.9, yy + 0.66, 7.5, 0.5, [P('修：' + fix, 11.5, ACC)])
    yy += 1.38
footer(s)
notes(s, '这三个都是通过看状态、看速度曲线、看占空比推出来的。不是盲目调参数。')

# =====================================================================
# 19 通信协议
# =====================================================================
s = new_slide()
y0 = head(s, '05 — 通信', '通信：37 字节里装下了整辆车的状态')
rows = [
    ['字节', '字段', '含义'],
    ['0–3', 'AA 55 25 01', '帧头 / 长度 37 / 类型 = 位姿帧'],
    ['4–5', 'seq', '序号 → 算丢包率'],
    ['6–13', 'x, y (int32 × 2)', 'mm'],
    ['14–15', 'yaw (int16)', '0.1° 为单位'],
    ['16–19', 'v, w (int16 × 2)', 'mm/s'],
    ['20–21', 'vbat (uint16)', 'mV'],
    ['22', 'state', '高 4 位模式 · 低 4 位导航状态'],
    ['23–26', 'vL, vR (int16 × 2)', '左右轮 mm/s'],
    ['27–34', 'cntL, cntR (int32 × 2)', '上电累计脉冲'],
    ['35–36', 'CRC16', 'CCITT 0x1021，初值 0xFFFF'],
]
table(s, 0.65, y0, 7.3, 4.7, rows, col_w=[0.9, 2.3, 4.1], fs=10.5, row_h=0.42)
add_text(s, 8.3, y0, 4.4, 4.6, [
    P('下行 16 字节', 14, ACC, True, space_after=4),
    P('AA 55 10 | type | tx int32 | ty int32 | param u8 | 0 | CRC16', 11, TXT, space_after=12),
    P('命令', 14, ACC, True, space_after=4),
    P('0x10 GOTO · 0x11 MANUAL · 0x12 STOP', 11.5, TXT, space_after=3),
    P('0x13 HEARTBEAT · 0x14 RAW · 0x15 RESET_POSE', 11.5, TXT, space_after=12),
    P('心跳 100ms 一次；1 秒收不到 → 自动停车（失联保护）。', 12, AMBER, True, space_after=8),
    P('实测：16–21 Hz，丢包 0.1–0.2%', 12, TXT),
])
footer(s)
notes(s, '协议是自己定的：帧头 AA 55、长度、类型、数据、CRC16。心跳每秒 10 次，超时就停车。')

# =====================================================================
# 20 地面站截图
# =====================================================================
s = new_slide()
y0 = head(s, '05 — 地面站', '地面站：把遥测变成看得懂的画面')
pic(s, 'gs_5m_1.png', 0.55, y0, w=7.9)
add_text(s, 8.65, y0 + 0.02, 4.2, 4.8, [
    P('它是什么', 14, ACC, True, space_after=5),
    P('Python + PySide6 + pyqtgraph，一个窗口。', 11, DIM, space_after=8),
    P('· 雷达图：0.5m 格 / 1.5m 量程；轨迹 + 车头箭头 + 目标点', 10.8, TXT, space_after=5),
    P('· 右上：X/Y、航向、L/R 速度、导航状态、帧率、丢包率、计数', 10.8, TXT, space_after=5),
    P('· 右下：速度曲线、航向曲线', 10.8, TXT, space_after=5),
    P('· 左：串口连接、演示模式、滑条、直行、开环、急停、归零', 10.8, TXT, space_after=5),
    P('· 测试 / 演示：5m 直线（5.05m 停）· 自动演示（走一圈）· 自动画圆（半径 25cm）', 10.8, ACC, True, space_after=5),
    P('· 点地图任意位置 = 发一个 GOTO', 10.8, ACC, True),
])
footer(s)
notes(s, '这张截图就是 5m 直线自测跑完的界面：中间是轨迹，左边有“测试 / 演示”的三个按钮，左下角是自动算出来的 s、横偏和 δ。')

# =====================================================================
# 21 地面站功能清单（更新）
# =====================================================================
s = new_slide()
y0 = head(s, '05 — 地面站', '功能清单：从“看得见”，到“点一下就跑”')
add_text(s, 0.65, y0, 5.8, 4.4, [
    P('基础功能', 16, ACC, True, space_after=7),
    P('· 串口连接 / 演示模式两种数据源；串口读错自动重开', 12, TXT, space_after=5),
    P('· 实时：位置 X/Y、航向、L/R 速度、状态、帧率、丢包率、计数', 12, TXT, space_after=5),
    P('· 图形化：雷达图 + 轨迹 + 速度曲线 + 航向曲线', 12, TXT, space_after=5),
    P('· 手动：滑条 0–100% 调速（直行中拖动立即生效）、直行、开环', 12, TXT, space_after=5),
    P('· 安全：急停、归零（里程计 + 航向清零，同时取消在跑的测试）', 12, TXT, space_after=5),
    P('· 点击地图 → GOTO：先原地转向，再直行', 12, TXT, space_after=5),
])
card(s, 6.7, y0, 5.95, 1.36, PANEL2, ACC)
add_text(s, 6.95, y0 + 0.10, 5.5, 1.2, [
    P('5m 直线（5.05m 停）', 14, ACC, True, space_after=3),
    P('点一下 → 自动 100% 直行 → 到 5.05m 自动停 → 显示 s / 横向偏移 / δ = atan(d/s) / 最大航向偏差', 10.5, TXT),
])
card(s, 6.7, y0 + 1.46, 5.95, 1.36, PANEL2, ACC)
add_text(s, 6.95, y0 + 1.56, 5.5, 1.2, [
    P('自动演示（走一圈）', 14, ACC, True, space_after=3),
    P('按当前车头方向生成 60cm 方框 4 个点 → 依次 GOTO → DONE 后自动下一个 → 回到起点', 10.5, TXT),
])
card(s, 6.7, y0 + 2.92, 5.95, 1.36, PANEL2, ACC)
add_text(s, 6.95, y0 + 3.02, 5.5, 1.2, [
    P('自动画圆（半径 25cm）', 14, ACC, True, space_after=3),
    P('车左侧 25cm 为圆心，12 个路点（每 30° 一个）→ 依次 GOTO → 最后回到起点', 10.5, TXT),
])
add_text(s, 0.65, 6.72, 12.0, 0.3, [P('新增功能都只改地面站 Python；新逻辑包在 try/except 里，出问题也不影响原有显示。', 10.5, DIM2)])
footer(s)
notes(s, '地面站的功能：基础显示与控制、点击导航，加上四个新按钮——5m 直线、自动走一圈、自动画圆，还有直行中拖动滑条实时调速。')

# =====================================================================
# 22 5m 直线验收数据（新增）
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 验收数据', '5m 直线：10+ 次测试，横偏都很小')
# 5 张地面站截图（用户指定）
xs = [0.65, 3.06, 5.47, 7.88, 10.29]
for i, fn in enumerate(['gs_5m_1.png', 'gs_5m_2.png', 'gs_5m_3.png', 'gs_5m_4.png', 'gs_5m_5.png']):
    pic(s, fn, xs[i], y0, w=2.30)
    add_text(s, xs[i] + 0.02, y0 + 1.50, 1.8, 0.25, [P('截图 %d' % (i + 1), 10, ACC, True)])
add_text(s, 0.65, y0 + 1.78, 12.0, 0.28,
         [P('5 次「5m 直线（5.05m 停）」的地面站截图：左下角是自动算出的 s、横偏和 δ；右上角是终点坐标。', 10.5, DIM)])
rows = [
    ['#', '行驶里程 (m)', '横偏 (cm)', 'δ (°)', '最大航向偏差 (°)', '终点 X / Y (mm)'],
    ['1', '5.26', '1.8', '0.20', '2.2', '+5261 / −20'],
    ['2', '5.30', '0.8', '0.09', '2.9', '+5295 / −9'],
    ['3', '5.31', '0.9', '0.10', '3.2', '+5305 / −14'],
    ['4', '5.30', '1.1', '0.13', '5.0', '+5304 / +28'],
    ['5', '5.29', '1.2', '0.14', '3.5', '+5291 / −12'],
]
table(s, 0.65, y0 + 2.10, 7.55, 2.10, rows, col_w=[0.42, 1.15, 1.05, 0.85, 1.55, 2.53], fs=10.5, row_h=0.35)
add_text(s, 8.45, y0 + 2.10, 4.3, 2.05, [
    P('10+ 次测试 · 达标率 >90%', 16, ACC, True, space_after=3),
    P('δ 0.09–0.20°   横偏 0.8–1.8 cm', 13, TXT, True, space_after=3),
    P('5 次平均：δ 0.13° · 横偏 1.2 cm', 11, DIM, space_after=6),
    P('标准允许 8.7 cm（1° @ 5m）→ 实测最大只有它的 1/5。', 10.5, TXT),
])
add_text(s, 0.65, y0 + 4.28, 12.0, 0.3,
         [P('验收视频里那一次是卷尺实测：行驶约 5.3 m，中轴线水平偏移 < 2 cm → δ ≈ 0.22°；其余 10+ 次用地面站截图留档。', 11.5, AMBER, True)])
add_text(s, 0.65, y0 + 4.68, 12.0, 0.3,
         [P('注：「行驶里程」取终点 X 坐标；按钮在 s = 5.05 m 时触发停止，之后还会滑行约 0.2 m。δ 由地面站按里程计 + yaw 计算。', 9.5, DIM2)])
footer(s)
notes(s, '5m 直线我测了十多次，>90% 都达标（δ<1°）。这里放的是 5 张完整的地面站截图：横偏 0.8 到 1.8 厘米，δ 0.09 到 0.20 度；实际行驶里程看终点 X，是 5.26 到 5.31 米（地面站 s=5.05m 时触发停车，之后还会滑行约 0.2m）。标准允许 8.7 厘米，所以余量很大。视频里那一次是唯一实拍，5.3 米、偏移不到 2 厘米。')

# =====================================================================
# 23 验收视频一览（新增，纯文字）
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 验收视频', '4 段验收视频，分别证明什么')
vids = [
    ('① 5m 直线', '把小车中轴线对准地板砖基准线 → 点「5m 直线」按钮开始自测 → 到终点自动停止 → 用尺子量中轴线水平偏移的距离，并算出偏移角。视频里那一趟：行驶约 5.3 m，水平偏移 < 2 cm（δ ≈ 0.22°）。'),
    ('② 导航', '在地面站地图上点击任意一点 → 小车自动前往：先原地转向、再直行；转向过程中反复确认几次并停一下，减小惯性与其它误差的影响 → 到达后自动停。'),
    ('③ 自动走一圈', '点「自动演示（走一圈）」按钮 → 小车自动按 60 cm 的矩形走一圈：4 个路点依次到达，最后回到起点。'),
    ('④ 调速度', '先以 100% 速度直行，然后切到 50%，再逐渐减小或增大速度，观察小车的速度响应（滑条实时调速）。'),
]
pos = [(0.65, y0), (6.75, y0), (0.65, y0 + 2.05), (6.75, y0 + 2.05)]
for (tt, body), (x, y) in zip(vids, pos):
    card(s, x, y, 5.95, 1.95, PANEL, BORDER)
    add_text(s, x + 0.24, y + 0.14, 5.5, 0.4, [P(tt, 16, ACC, True)])
    add_text(s, x + 0.24, y + 0.60, 5.5, 1.3, [P(body, 11, TXT)])
add_text(s, 0.65, y0 + 4.18, 12.0, 0.35,
         [P('4 段文件：验收视频/5M直线.mp4（83 MB）· 导航.mp4（45 MB）· 自动走一圈.mp4（28 MB）· 调速.mp4（7 MB）', 11.5, DIM)])
add_text(s, 0.65, y0 + 4.58, 12.0, 0.35,
         [P('说明：5m 直线只拍了一次实拍（配卷尺量偏移）；其余 10+ 次用第 22 页的地面站截图数据代替。', 11.5, AMBER)])
footer(s)
notes(s, '四段视频：5m 直线（卷尺实测）、点击导航、自动走一圈（矩形）、实时调速。拍视频、剪视频是最后这四天的主要工作。')

# =====================================================================
# 22 组装
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 组装', '组装：不会画 PCB，也要把车装牢')
pic(s, 'car_desk1.jpg', 0.65, y0, w=5.6)
pic(s, 'car_desk2.jpg', 6.35, y0, w=5.6)
add_text(s, 0.65, y0 + 4.28, 5.9, 1.25, [
    P('怎么固定的', 13, ACC, True, space_after=4),
    P('· 铜柱 + 螺丝：把 L298N 架在底盘上；电池：魔术贴 + 扎带', 10.5, TXT, space_after=3),
    P('· 面包板：3M 双面胶贴在底盘；小扎带理线，轮边留 3cm 净空', 10.5, TXT),
])
add_text(s, 6.75, y0 + 4.28, 5.95, 1.25, [
    P('为什么还是用面包板？', 13, ACC, True, space_after=4),
    P('不会画 PCB，也考虑过买扩展板，比较后觉得效果差不多。', 10.5, TXT, space_after=3),
    P('缺点：可能有接触不良的风险——目前还没碰到。', 10.5, TXT),
])
footer(s)
notes(s, '不会画电路板，所以用面包板做电源分配。固定靠铜柱、魔术贴、扎带和双面胶。')

# =====================================================================
# 23 踩坑
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 复盘', '踩坑实录：每一个坑都对应一组数据')
rows = [
    ['现象', '根因', '怎么修的'],
    ['一给速度就急停', 'EC11 按键和右电机 IN4 都接在 PB15', '按键改 PB5'],
    ['串口发指令 1 秒后停车', '失联保护把串口模式也停了', '加 g_srcSerial 标志'],
    ['速度来回振荡 ±40%', '纯 PID 对付不了 29% 的死区', '实测查表前馈 + PI'],
    ['vR = −7053 不可能值', 'PWM 干扰：编码器毛刺', '丢弃 >100 的样本 + 低通'],
    ['烧完固件没有数据', '下载之后没按复位键', '烧录后按复位键'],
    ['走 1~2 米忽然停', 'PA4 悬空 ADC 乱跳 → 误报低压', '暂时关闭低压保护'],
    ['航向越纠越偏', '航向环符号反了', '取负号（27°/m → 56°/m 的证据）'],
    ['到点原地画圈', 'DONE 后速度环还在追 0', '到位直接 Motor_Stop'],
]
table(s, 0.65, y0, 12.0, 4.65, rows, col_w=[2.25, 4.35, 5.4], fs=11.5, row_h=0.52)
footer(s)
notes(s, '这张表是这次最值钱的部分：每条都是真实发生的故障、根因和修复。比如 PB15 冲突、烧录没复位、航向环符号。')

# =====================================================================
# 24 验收对照
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 验收', '对照任务书：做到了什么程度')
rows = [
    ['任务书要求', '现在的状态'],
    ['直线行驶 δ < 1.0° / 5m', '10+ 次 5m 测试，达标率 >90%；δ 0.09–0.20°、横偏 0.8–1.8cm；视频实测 5.3m 偏移 <2cm'],
    ['自由控制 速度 / 转向 / 启停', '滑条 0–100%（0–500 mm/s，直行中实时可调）；点地图转向；急停 / 到位停 / 失联停'],
    ['采集并回传 位置 · 方位 · 速度', '37 字节遥测 16–21 Hz，丢包 0.1–0.2%'],
    ['实时显示，图形化 位置 / 姿态 / 速度 / 轨迹', '雷达图 + 轨迹 + 速度曲线 + 航向曲线 + 数字面板'],
    ['点击界面任意处 → 小车前往', 'GOTO 状态机：TURN → 停稳 → DRIVE → DONE；到位误差 0.05–0.10 m'],
    ['验证视频', '4 段：5m 直线 / 导航 / 自动走一圈 / 调速度'],
    ['VS Code + GitHub', '42 次提交，从第一行代码到最后一个按钮都有记录'],
]
table(s, 0.65, y0, 12.0, 4.25, rows, col_w=[3.2, 8.8], fs=11.5, row_h=[0.42, 0.62, 0.56, 0.45, 0.55, 0.62, 0.42, 0.45])
add_text(s, 0.65, y0 + 4.45, 12.0, 0.3, [P('注：δ 为地面站按里程计与 DMP 读数算得；实拍视频里另有卷尺实测（偏移 <2cm）。', 11, DIM2)])
footer(s)
notes(s, '逐条对照：直线、速度转向启停、遥测、地面站、点击导航、GitHub。数字都来自实测截图。')

# =====================================================================
# 25 学到什么
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 收获', '这 26 天，我真正学到的东西')
quads = [
    ('控制 · 从公式到车', ['P/I/D 各自在干嘛，为什么还要限幅、防积分饱和',
                          '前馈 + 反馈：执行器是非线性的，不能只靠 PID',
                          '差速运动学：vL = v − w·b/2，vR = v + w·b/2',
                          '死区补偿、软启动、停稳']),
    ('传感 · 把物理量变成数', ['编码器 AB 相、四倍频、1320 计数/转、PPM 6394',
                              'DMP：四元数 → yaw；零点、漂移、上电静止 8 秒',
                              '航位推算：ds、yaw → x/y，会漂但短期很准']),
    ('通信 · 让两块板子能说话', ['UART 中断 + 环形缓冲',
                              '自己定帧格式：帧头 / 长度 / 类型 / 数据 / CRC16',
                              'seq 丢包统计、100ms 心跳、1s 失联保护']),
    ('工程 · 做事的方法', ['时间片 + 状态机（没有 RTOS 也能有条理）',
                          '先测数据、再改参数：27°/m vs 56°/m',
                          'Git：42 次提交，改坏了能退回去',
                          '分而治之：先把轮子调会转，再谈走直线']),
]
pos = [(0.65, y0), (6.75, y0), (0.65, y0 + 2.1), (6.75, y0 + 2.1)]
for (tt, ls), (x, y) in zip(quads, pos):
    card(s, x, y, 5.95, 1.95, PANEL, BORDER)
    add_text(s, x + 0.22, y + 0.12, 5.5, 0.35, [P(tt, 15, ACC, True)])
    add_text(s, x + 0.22, y + 0.52, 5.55, 1.4,
             [P('· ' + l, 11, TXT, space_after=3) for l in ls])
add_text(s, 0.65, y0 + 4.12, 12.0, 0.3,
         [P('最大的收获：不是背下哪个参数，而是知道“为什么去调它、怎么用数据证明它”。', 12.5, AMBER, True)])
add_text(s, 0.65, y0 + 4.5, 12.0, 0.4,
         [P('还有一点：困难常常出人意料——只要坚持下去、开动脑筋、持续学习，大部分问题都能解决。', 12.5, ACC, True)])
footer(s)
notes(s, '四个方面的收获：控制、传感、通信、工程方法。最重要的体会是：参数是用数据推出来的，不是试出来的。')

# =====================================================================
# 26 不足与下一步
# =====================================================================
s = new_slide()
y0 = head(s, '06 — 反思', '不足与反思：还可以更好的地方')
items = [
    ('起步的随机偏航', '右轮偏弱 + 万向轮初始朝向随机 → 起步偶有偏。软启动 + 航向积分已缓解；5m 测试下来 δ 都在 0.2° 内。'),
    ('导航精度 5–10 cm', '到位后滑行、里程计漂移。已加停稳 350ms、临近重新对准、最低速度 320；到位误差 0.05–0.10 m。'),
    ('里程计是相对定位', '打滑、轮径差异让误差累积，没有外部参考。长时间/长距离需要重新归零。'),
    ('低压保护暂时关闭', 'PA4 的分压电阻还没焊 → 电池读数不可信（悬空 ADC 乱跳）；暂时关闭，以后补上分压电路再启用。'),
    ('面包板的隐患', '接触电阻 / 震动松动的风险；目前还没遇到问题，以后可换洞洞板或自制小板。'),
]
yy = y0
for tt, body in items:
    card(s, 0.65, yy, 12.0, 0.82, PANEL, BORDER)
    add_text(s, 0.85, yy + 0.18, 2.7, 0.45, [P(tt, 13.5, AMBER, True)])
    add_text(s, 3.65, yy + 0.14, 8.8, 0.6, [P(body, 11.5, TXT)])
    yy += 0.9
add_text(s, 0.65, yy + 0.05, 12.0, 0.3, [P('这些已知的局限都写在这里，留给以后的版本继续改进。', 12, ACC)])
footer(s)
notes(s, '坦诚讲不足：起步偏航、导航精度、里程计漂移、低压保护、面包板。这些是已知局限，留给以后改进。')

# =====================================================================
# 27 结尾
# =====================================================================
s = new_slide()
add_text(s, 0.85, 2.1, 11, 1.2, [P('谢谢！', 54, TXT, True)])
add_text(s, 0.88, 3.45, 11, 0.5, [P('从一块 STM32，到一条会思考的线。', 20, ACC)])
rect(s, 0.88, 4.25, 0.75, 0.06, ACC)
add_text(s, 0.88, 4.55, 11, 1.2, [
    P('github.com/jason070929/aeaicar2026', 14, TXT, True, space_after=6),
    P('贾思恩 · AEAI 具身智能部 无人机方向嵌入式软件组 · 2026.12', 12, DIM),
])
notes(s, '结束。谢谢大家，欢迎提问。')

prs.save(OUT)
print('saved', OUT, 'slides:', len(prs.slides))
