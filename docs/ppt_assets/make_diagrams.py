# -*- coding: utf-8 -*-
"""生成 PPT 用的系统框图（深色背景）。"""
from PIL import Image, ImageDraw, ImageFont
import math

BG = "#0C141B"
BOX = "#15242F"
BOX2 = "#173038"
BORDER = "#2C4557"
ACC = "#3FDBA4"
TXT = "#E8F2F8"
DIM = "#8FA6B5"

F = "C:/Windows/Fonts/msyh.ttc"
FB = "C:/Windows/Fonts/msyhbd.ttc"


def font(sz, bold=False):
    return ImageFont.truetype(FB if bold else F, sz)


def rrect(d, box, fill=BOX, outline=BORDER, width=3, r=18):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def ctext(d, cx, words, sz=30, color=TXT, bold=False):
    """words: list of (text, size, color, bold)"""
    pass


def box_text(d, box, lines, align="center"):
    """lines: [(text, size, color, bold)]"""
    x0, y0, x1, y1 = box
    heights = [sz + 8 for (_, sz, _, _) in lines]
    total = sum(heights)
    y = (y0 + y1) / 2 - total / 2
    for i, (t, sz, color, bold) in enumerate(lines):
        f = font(sz, bold)
        bb = d.textbbox((0, 0), t, font=f)
        w = bb[2] - bb[0]
        x = (x0 + x1) / 2 - w / 2 if align == "center" else x0 + 16
        d.text((x, y), t, font=f, fill=color)
        y += heights[i]


def arrow(d, p1, p2, color=ACC, width=5, head=20, dash=False):
    x1, y1 = p1
    x2, y2 = p2
    ang = math.atan2(y2 - y1, x2 - x1)
    # 缩短终点，给箭头留位置
    xe = x2 - head * math.cos(ang)
    ye = y2 - head * math.sin(ang)
    if dash:
        n = int(math.hypot(xe - x1, ye - y1) // 26)
        for i in range(0, n, 2):
            a = i / max(n, 1)
            b = min((i + 1) / max(n, 1), 1)
            d.line([(x1 + (xe - x1) * a, y1 + (ye - y1) * a),
                    (x1 + (xe - x1) * b, y1 + (ye - y1) * b)], fill=color, width=width)
    else:
        d.line([(x1, y1), (xe, ye)], fill=color, width=width)
    # 箭头
    a1 = ang + math.radians(152)
    a2 = ang - math.radians(152)
    p3 = (x2 + head * math.cos(a1), y2 + head * math.sin(a1))
    p4 = (x2 + head * math.cos(a2), y2 + head * math.sin(a2))
    d.polygon([(x2, y2), p3, p4], fill=color)


def make_arch():
    W, H = 2000, 900
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    # --- 第一排：数据链路 ---
    b_pc = (30, 210, 350, 390)
    b_ch = (410, 250, 560, 350)
    b_m = (620, 210, 830, 390)
    b_s = (1010, 210, 1220, 390)
    b_stm = (1250, 180, 1590, 420)
    b_l = (1620, 180, 1850, 300)
    b_mot = (1620, 330, 1850, 420)

    rrect(d, b_pc)
    box_text(d, b_pc, [("电脑 · 地面站", 34, TXT, True),
                       ("雷达图 / 遥测曲线", 24, DIM, False),
                       ("点击地图 = 发目标", 24, DIM, False)])
    rrect(d, b_ch)
    box_text(d, b_ch, [("CH340", 28, TXT, True), ("USB-TTL", 20, DIM, False)])
    rrect(d, b_m)
    box_text(d, b_m, [("HC-05", 32, TXT, True), ("主机", 28, TXT, True)])
    rrect(d, b_s)
    box_text(d, b_s, [("HC-05", 32, TXT, True), ("从机", 28, TXT, True)])
    rrect(d, b_stm, fill=BOX2, outline=ACC, width=4)
    box_text(d, b_stm, [("STM32F103C8T6", 34, TXT, True),
                        ("10ms 控制环", 26, ACC, False),
                        ("40ms 遥测 · 100ms 显示", 24, DIM, False)])
    rrect(d, b_l)
    box_text(d, b_l, [("L298N 双 H 桥", 28, TXT, True)])
    rrect(d, b_mot)
    box_text(d, b_mot, [("左电机 · 右电机", 26, TXT, True)])

    # 连线
    arrow(d, (352, 300), (408, 300))
    arrow(d, (562, 300), (618, 300))
    arrow(d, (832, 300), (1008, 300), color=ACC, dash=True, width=5)
    d.text((850, 230), "蓝牙 115200", font=font(24), fill=ACC)
    arrow(d, (1222, 300), (1268, 300))
    arrow(d, (1572, 250), (1618, 240))
    arrow(d, (1735, 302), (1735, 328))

    # --- 第二排：传感器与显示 ---
    b_enc = (880, 560, 1170, 690)
    b_imu = (1210, 560, 1440, 690)
    b_oled = (1480, 560, 1700, 690)

    rrect(d, b_enc)
    box_text(d, b_enc, [("编码器 × 2（A/B 相）", 28, TXT, True),
                        ("左 A0/A1 · 右 A6/A7", 24, DIM, False),
                        ("→ 测速度、测里程", 24, DIM, False)])
    rrect(d, b_imu)
    box_text(d, b_imu, [("MPU6050", 30, TXT, True),
                        ("DMP → yaw", 24, DIM, False), ("I²C B10/B11", 21, DIM, False)])
    rrect(d, b_oled)
    box_text(d, b_oled, [("OLED", 30, TXT, True),
                        ("I²C B8/B9", 21, DIM, False)])
    # 传感器 → STM32（向上）
    arrow(d, (1010, 558), (1305, 424))
    arrow(d, (1320, 558), (1370, 424))
    # STM32 → OLED
    arrow(d, (1520, 424), (1585, 556))

    # 连线标注
    d.text((940, 500), "反馈：速度 / 里程", font=font(24), fill=DIM)

    # --- 底部：供电链 ---
    d.rounded_rectangle((30, 780, 1970, 865), radius=16, fill="#101E27", outline=BORDER, width=2)
    d.text((52, 800),
           "供电链：3S 锂电池 12V → L298N（+12V / GND）→ L298N 自带 5V 稳压 → STM32 5V → 板载 3.3V → MPU6050 / OLED / 编码器",
           font=font(26), fill=DIM)
    im.save(r"C:\Users\19672\Desktop\AEAL三轮\docs\ppt_assets\arch.png")
    print("arch saved", im.size)


if __name__ == "__main__":
    make_arch()
