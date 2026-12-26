# -*- coding: utf-8 -*-
"""AEAI 三轮考核 · 地面站

三件事：
    1. 读串口（蓝牙虚拟串口）
    2. 按 protocol.py 的格式解出位姿
    3. 画地图 / 画曲线，并把鼠标点击变成一帧 GOTO 指令发回去

没有硬件也能跑：勾选"演示模式"，程序内部有一台仿真车。
"""

import sys
import os
import math
import time
import random
import argparse
from collections import deque

import serial
import serial.tools.list_ports

import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer, Signal, QPointF
from PySide6.QtGui import (QPainter, QPen, QColor, QFont, QPolygonF,
                           QBrush, QRadialGradient)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget,
                               QVBoxLayout, QHBoxLayout, QGridLayout,
                               QComboBox, QPushButton, QLabel, QCheckBox,
                               QSlider, QGroupBox, QFrame, QSizePolicy)

import protocol as P

# ---------------------------------------------------------------- 配色
C_BG        = '#0a0e13'
C_PANEL     = '#101820'
C_LINE      = '#1d3b36'
C_TEXT      = '#c8d6d2'
C_DIM       = '#5c7a74'
C_CAR       = '#ffd166'
C_TRAIL     = '#2ee6a8'
C_TARGET    = '#ff6b6b'
C_ACCENT    = '#2ee6a8'

MAP_SCALE   = 0.18      # 像素 / 毫米  （1 米 = 180 像素）


# ================================================================
#  仿真车：和固件里的导航逻辑同构，方便没硬件时调界面
# ================================================================
class SimCar(object):
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.yaw = 0.0
        self.v = 0.0
        self.seq = 0
        self.target = None
        self.manual_v = 0.0
        self.state = 'IDLE'

    def goto(self, tx, ty):
        self.target = (float(tx), float(ty))
        self.manual_v = 0.0
        self.state = 'TURN'

    def manual(self, percent):
        self.manual_v = percent / 100.0 * 500.0

    def stop(self):
        self.target = None
        self.manual_v = 0.0
        self.state = 'IDLE'
        self.v = 0.0

    @staticmethod
    def _wrap(deg):
        while deg > 180.0:
            deg -= 360.0
        while deg < -180.0:
            deg += 360.0
        return deg

    def step(self, dt):
        dt = min(dt, 0.2)

        if self.target is not None:
            tx, ty = self.target
            dx, dy = tx - self.x, ty - self.y
            dist = math.hypot(dx, dy)
            bearing = math.degrees(math.atan2(dy, dx))
            err = self._wrap(bearing - self.yaw)

            if dist < 40.0:
                self.target = None
                self.state = 'DONE'
                self.v = 0.0
            elif abs(err) > 3.0:
                self.state = 'TURN'
                self.yaw += max(-35.0, min(35.0, err * 1.5)) * dt
                self.v = 0.0
            else:
                self.state = 'DRIVE'
                self.v = 450.0 if dist > 350.0 else max(110.0, dist * 1.2)
                self.yaw += err * 3.0 * dt
                self.x += math.cos(math.radians(self.yaw)) * self.v * dt
                self.y += math.sin(math.radians(self.yaw)) * self.v * dt
                self.x += random.gauss(0, 0.8)      # 一点噪声，看起来真实
                self.y += random.gauss(0, 0.8)
        elif abs(self.manual_v) > 0.01:
            self.state = 'MANUAL'
            self.v = self.manual_v
            self.x += math.cos(math.radians(self.yaw)) * self.v * dt
            self.y += math.sin(math.radians(self.yaw)) * self.v * dt
            self.yaw += random.gauss(0, 0.25)
        else:
            self.v = 0.0
            self.state = 'IDLE'

    def pose(self):
        self.seq = (self.seq + 1) & 0xFFFF
        # 和固件一致：高 4 位 = 模式，低 4 位 = 导航状态
        nav = {'IDLE': 0, 'TURN': 1, 'DRIVE': 2, 'DONE': 3}.get(self.state, 0)
        mode = 1 if self.state == 'MANUAL' else (0 if self.state == 'IDLE' else 2)
        state = (mode << 4) | nav
        return P.Pose(self.seq, int(self.x), int(self.y),
                      self.yaw, int(self.v), 0.0, 11800, state,
                      int(self.v), int(self.v))


# ================================================================
#  数据源：仿真 / 串口
# ================================================================
class SimSource(object):
    is_serial = False

    def __init__(self):
        self.car = SimCar()
        self.last = time.time()

    def poll(self):
        now = time.time()
        dt = now - self.last
        self.last = now
        self.car.step(dt)
        return [self.car.pose()]

    def send(self, data):
        t = data[3]
        tx, ty = int.from_bytes(data[4:8], 'little', signed=True), \
                 int.from_bytes(data[8:12], 'little', signed=True)
        if t == P.CMD_GOTO:
            self.car.goto(tx, ty)
        elif t == P.CMD_MANUAL:
            self.car.manual(data[12])
        elif t == P.CMD_STOP:
            self.car.stop()
        elif t == P.CMD_RESET_POSE:
            self.car.stop()
            self.car.x = 0.0
            self.car.y = 0.0
            self.car.yaw = 0.0

    def close(self):
        pass


class SerialSource(object):
    is_serial = True

    def __init__(self, port, baud=115200):
        self.port = port
        self.ser = serial.Serial(port, baud, timeout=0)
        self.parser = P.FrameParser()

    def poll(self):
        n = self.ser.in_waiting
        data = self.ser.read(n) if n else b''
        return self.parser.feed(data) if data else []

    def send(self, data):
        self.ser.write(data)

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass


# ================================================================
#  雷达地图
# ================================================================
class RadarMap(QWidget):
    clicked = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(560, 560)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.trail = deque(maxlen=4000)
        self.pose = None
        self.target = None
        self.hint = '演示模式：点击地图任意处，仿真车会开过去'
        self.setMouseTracking(True)

    def reset(self):
        self.trail.clear()
        self.target = None

    # ---- 坐标变换：原点在画布中心，x 向右，y 向上 ----
    def w2s(self, x, y):
        return QPointF(self.width() / 2.0 + x * MAP_SCALE,
                       self.height() / 2.0 - y * MAP_SCALE)

    def s2w(self, px, py):
        return ((px - self.width() / 2.0) / MAP_SCALE,
                (self.height() / 2.0 - py) / MAP_SCALE)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            wx, wy = self.s2w(ev.position().x(), ev.position().y())
            self.target = (wx, wy)
            self.clicked.emit(wx, wy)
        super().mousePressEvent(ev)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0

        # 背景
        p.fillRect(self.rect(), QColor(C_BG))

        # 同心圆 + 角度刻度（雷达风格）
        p.setPen(QPen(QColor(C_LINE), 1))
        for r_mm in (500, 1000, 1500, 2000):
            r = r_mm * MAP_SCALE
            if r > min(w, h) / 2.0 + 40:
                continue
            p.drawEllipse(QPointF(cx, cy), r, r)
            p.setPen(QPen(QColor(C_DIM), 1))
            p.setFont(QFont('Consolas', 7))
            p.drawText(QPointF(cx + r * 0.7071 + 3, cy - r * 0.7071 - 3),
                       '%dm' % (r_mm // 1000) if r_mm % 1000 == 0
                       else '%.1fm' % (r_mm / 1000.0))
            p.setPen(QPen(QColor(C_LINE), 1))

        # 十字轴
        p.setPen(QPen(QColor(C_LINE), 1, Qt.DashLine))
        p.drawLine(QPointF(cx, 0), QPointF(cx, h))
        p.drawLine(QPointF(0, cy), QPointF(w, cy))

        # 轨迹
        if len(self.trail) > 1:
            poly = QPolygonF([self.w2s(x, y) for (x, y) in self.trail])
            p.setPen(QPen(QColor(C_TRAIL), 1.6))
            p.drawPolyline(poly)

        # 目标点
        if self.target is not None:
            tp = self.w2s(*self.target)
            p.setPen(QPen(QColor(C_TARGET), 1.6))
            p.drawEllipse(tp, 9, 9)
            p.drawLine(QPointF(tp.x() - 13, tp.y()), QPointF(tp.x() + 13, tp.y()))
            p.drawLine(QPointF(tp.x(), tp.y() - 13), QPointF(tp.x(), tp.y() + 13))
            if self.pose is not None:
                d = math.hypot(self.target[0] - self.pose.x,
                               self.target[1] - self.pose.y)
                p.setFont(QFont('Consolas', 8))
                p.drawText(QPointF(tp.x() + 14, tp.y() - 10),
                           '%.2fm' % (d / 1000.0))

        # 车：三角形，尖端朝 yaw 方向
        if self.pose is not None:
            cp = self.w2s(self.pose.x, self.pose.y)
            ang = math.radians(self.pose.yaw)
            pts = []
            for (dx, dy) in ((14, 0), (-9, 8), (-9, -8)):
                rx = dx * math.cos(ang) - dy * math.sin(ang)
                ry = dx * math.sin(ang) + dy * math.cos(ang)
                pts.append(QPointF(cp.x() + rx, cp.y() - ry))

            glow = QRadialGradient(cp, 26)
            glow.setColorAt(0.0, QColor(255, 209, 102, 90))
            glow.setColorAt(1.0, QColor(255, 209, 102, 0))
            p.setBrush(QBrush(glow))
            p.setPen(Qt.NoPen)
            p.drawEllipse(cp, 26, 26)

            p.setBrush(QBrush(QColor(C_CAR)))
            p.setPen(QPen(QColor('#1a1a1a'), 1))
            p.drawPolygon(QPolygonF(pts))

            # 朝向线
            p.setPen(QPen(QColor(C_CAR), 1, Qt.DotLine))
            p.drawLine(cp, QPointF(cp.x() + math.cos(ang) * 40,
                                   cp.y() - math.sin(ang) * 40))

        # 左下提示
        p.setPen(QPen(QColor(C_DIM), 1))
        p.setFont(QFont('Microsoft YaHei', 8))
        p.drawText(QPointF(12, h - 14), self.hint)
        p.drawText(QPointF(12, h - 32),
                   '1 格 = 0.5 m    比例 %.0f px/m' % (MAP_SCALE * 1000))

        p.end()


# ================================================================
#  主窗口
# ================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('AEAI 三轮考核 · 地面站')
        self.resize(1180, 720)

        self.source = None
        self.pose = None
        self.last_seq = None
        self.rx_frames = 0
        self.lost = 0
        self._serial_fails = 0
        self.rate_buf = deque(maxlen=50)
        self.data_v = deque(maxlen=400)
        self.data_yaw = deque(maxlen=400)
        self.t0 = time.time()

        # 5m 直线自测 / 自动演示 的状态
        self.test5m = None
        self.demo_pts = None
        self.demo_idx = 0
        self.demo_t0 = 0.0
        self.demo_armed = False

        self._build_ui()
        self._start_sim()          # 默认进演示模式，先看界面

        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self._tick)
        self.ui_timer.start(40)

        self.hb_timer = QTimer(self)
        self.hb_timer.timeout.connect(self._heartbeat)
        self.hb_timer.start(100)

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        root = QWidget()
        root.setStyleSheet(self._style())
        self.setCentralWidget(root)

        lay = QHBoxLayout(root)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        lay.addWidget(self._left_panel())
        self.map = RadarMap()
        self.map.clicked.connect(self._on_map_click)
        lay.addWidget(self.map, 1)
        lay.addWidget(self._right_panel())

    def _left_panel(self):
        box = QGroupBox('连接')
        box.setFixedWidth(250)
        v = QVBoxLayout(box)

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(210)
        v.addWidget(self.port_combo)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton('刷新')
        self.btn_refresh.clicked.connect(self._refresh_ports)
        self.btn_conn = QPushButton('连接')
        self.btn_conn.clicked.connect(self._toggle_conn)
        row.addWidget(self.btn_refresh)
        row.addWidget(self.btn_conn)
        v.addLayout(row)

        self.chk_demo = QCheckBox('演示模式（不需要硬件）')
        self.chk_demo.setChecked(True)
        self.chk_demo.stateChanged.connect(self._on_demo_changed)
        v.addWidget(self.chk_demo)

        v.addSpacing(8)

        g = QGroupBox('手动控制')
        vv = QVBoxLayout(g)

        self.lbl_speed = QLabel('速度  0 %')
        vv.addWidget(self.lbl_speed)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.valueChanged.connect(self._on_speed)
        vv.addWidget(self.slider)

        self.btn_manual = QPushButton('直行（发送手动指令）')
        self.btn_manual.clicked.connect(self._send_manual)
        vv.addWidget(self.btn_manual)

        self.btn_raw = QPushButton('开环占空比（标定用）')
        self.btn_raw.clicked.connect(self._send_raw)
        vv.addWidget(self.btn_raw)

        self.btn_stop = QPushButton('急  停')
        self.btn_stop.setObjectName('danger')
        self.btn_stop.clicked.connect(self._send_stop)
        vv.addWidget(self.btn_stop)

        self.btn_reset = QPushButton('归零（位置 + 航向）')
        self.btn_reset.clicked.connect(self._send_reset)
        vv.addWidget(self.btn_reset)

        v.addWidget(g)
        v.addSpacing(6)

        g2 = QGroupBox('测试 / 演示')
        vv2 = QVBoxLayout(g2)
        self.btn_test5m = QPushButton('5m 直线（5.05m 停）')
        self.btn_test5m.clicked.connect(self._start_5m_test)
        vv2.addWidget(self.btn_test5m)
        self.btn_demo = QPushButton('自动演示（走一圈）')
        self.btn_demo.clicked.connect(self._start_auto_demo)
        vv2.addWidget(self.btn_demo)
        self.btn_circle = QPushButton('自动画圆（半径25cm）')
        self.btn_circle.clicked.connect(self._start_auto_circle)
        vv2.addWidget(self.btn_circle)
        self.lbl_test = QLabel('—')
        self.lbl_test.setWordWrap(True)
        self.lbl_test.setObjectName('tip')
        vv2.addWidget(self.lbl_test)
        v.addWidget(g2)
        v.addSpacing(6)

        tip = QLabel('提示：点击中间地图任意位置，\n车会开向该点。')
        tip.setWordWrap(True)
        tip.setObjectName('tip')
        v.addWidget(tip)
        v.addStretch(1)
        return box

    def _right_panel(self):
        box = QWidget()
        box.setFixedWidth(300)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)

        g = QGroupBox('数据')
        grid = QGridLayout(g)
        self.lbls = {}
        rows = [('x', 'X 位置'), ('y', 'Y 位置'), ('yaw', '航向'),
                ('v', '速度'), ('vbat', '电池'), ('state', '导航状态'),
                ('fps', '帧率'), ('lost', '丢包率'), ('total', '总帧数'),
                ('cnt', '计数 L/R')]
        for i, (key, name) in enumerate(rows):
            grid.addWidget(QLabel(name), i // 2, (i % 2) * 2)
            lb = QLabel('--')
            lb.setObjectName('value')
            grid.addWidget(lb, i // 2, (i % 2) * 2 + 1)
            self.lbls[key] = lb
        v.addWidget(g)

        self.plot_v = pg.PlotWidget(title='速度 mm/s')
        self.curve_v = self.plot_v.plot(pen=pg.mkPen(C_ACCENT, width=2))
        self.plot_v.setYRange(-600, 600)
        self.plot_v.showGrid(x=False, y=True, alpha=0.2)
        self.plot_v.setFixedHeight(180)
        v.addWidget(self.plot_v)

        self.plot_yaw = pg.PlotWidget(title='航向 °')
        self.curve_yaw = self.plot_yaw.plot(pen=pg.mkPen(C_CAR, width=2))
        self.plot_yaw.setYRange(-190, 190)
        self.plot_yaw.showGrid(x=False, y=True, alpha=0.2)
        self.plot_yaw.setFixedHeight(180)
        v.addWidget(self.plot_yaw)

        v.addStretch(1)
        return box

    def _style(self):
        return """
        QWidget { background: %s; color: %s;
                  font-family: 'Microsoft YaHei'; font-size: 12px; }
        QGroupBox { border: 1px solid %s; border-radius: 6px;
                    margin-top: 14px; padding-top: 8px; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px;
                           color: %s; }
        QComboBox, QSlider { background: %s; border: 1px solid %s;
                             border-radius: 4px; padding: 3px; }
        QPushButton { background: #17252e; border: 1px solid %s;
                      border-radius: 4px; padding: 6px; }
        QPushButton:hover { background: #1f3541; }
        QPushButton#danger { background: #4a1f22; border-color: #ff6b6b;
                             color: #ffb3b3; font-weight: bold; }
        QLabel#value { color: %s; font-family: Consolas; font-size: 14px; }
        QLabel#tip { color: %s; }
        QCheckBox { color: %s; }
        """ % (C_BG, C_TEXT, C_LINE, C_ACCENT, C_PANEL, C_LINE, C_LINE,
               C_CAR, C_DIM, C_TEXT)

    # ---------------------------------------------------------- 数据源
    def _start_sim(self):
        self._close_source()
        self.source = SimSource()
        self.map.hint = '演示模式：点击地图任意处，仿真车会开过去'
        self.map.reset()
        self.map.update()

    def _refresh_ports(self):
        self.port_combo.clear()
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            self.port_combo.addItem('%s  (%s)' % (p.device, p.description), p.device)
        if not ports:
            self.port_combo.addItem('没找到串口', None)

    def _on_demo_changed(self, state):
        if state:
            self._start_sim()
            self.btn_conn.setText('连接')
        else:
            self._close_source()
            self.source = None
            self._refresh_ports()
            self.map.hint = '未连接：插上蓝牙接收模块，刷新串口后点"连接"'
            self.map.update()

    def _toggle_conn(self):
        if self.source is not None and self.source.is_serial:
            self._close_source()
            self.source = None
            self.btn_conn.setText('连接')
            self.map.hint = '已断开'
            return

        if self.chk_demo.isChecked():
            self.chk_demo.setChecked(False)
            self._refresh_ports()

        port = self.port_combo.currentData()
        if not port:
            self.map.hint = '没有可用串口：先装 CH340 驱动并插上模块'
            self.map.update()
            return

        try:
            self.source = SerialSource(port)
        except Exception as e:
            self.map.hint = '打开 %s 失败：%s' % (port, e)
            self.map.update()
            return

        self.btn_conn.setText('断开')
        self.map.reset()
        self.last_seq = None
        self.lost = 0
        self.rx_frames = 0
        self.map.hint = '已连接 %s' % port
        self.map.update()

    def _close_source(self):
        if self.source is not None:
            self.source.close()

    # ------------------------------------------------------------ 交互
    def _on_map_click(self, x, y):
        if self.source is None:
            return
        self.source.send(P.pack_command(P.CMD_GOTO, int(x), int(y)))
        self.map.target = (x, y)

    def _on_speed(self, v):
        self.lbl_speed.setText('速度 %3d %%' % v)
        # 直行中拖动滑条 → 实时改速度（CMD_SET_SPEED 只改目标速度，不动航向基准）
        try:
            if (self.source is not None and getattr(self.source, 'is_serial', False)
                    and self.pose is not None
                    and ((self.pose.state >> 4) & 0x0F) == 1):
                self.source.send(P.pack_command(P.CMD_SET_SPEED, 0, 0, v))
        except Exception:
            pass

    def _send_manual(self):
        if self.source is None:
            return
        self.source.send(P.pack_command(P.CMD_MANUAL, 0, 0,
                                        self.slider.value()))

    def _send_raw(self):
        """开环占空比：直接用滑条的百分比当占空比（绕开 PID）"""
        if self.source is None:
            return
        self.source.send(P.pack_command(P.CMD_RAW, 0, 0, self.slider.value()))

    def _send_stop(self):
        self.test5m = None
        self.demo_pts = None
        if hasattr(self, 'lbl_test'):
            self.lbl_test.setText('—')
        if self.source is None:
            return
        self.source.send(P.pack_command(P.CMD_STOP))
        self.map.target = None
        self.slider.setValue(0)

    def _send_reset(self):
        """告诉固件把里程计和 yaw 清零（CMD_RESET_POSE），地面站同时清轨迹"""
        if self.source is None:
            return
        # 先把手头正在跑的 5m 自测 / 自动演示取消，否则它们还会继续发指令把车开走
        self.test5m = None
        self.demo_pts = None
        self.lbl_test.setText('已归零')
        self.source.send(P.pack_command(P.CMD_RESET_POSE))
        self.map.reset()
        self.data_v.clear()
        self.data_yaw.clear()
        self.last_seq = None
        self.map.hint = '已归零：位置与航向清零'
        self.map.update()

    # ---------------------------------------------- 5m 直线自测
    def _start_5m_test(self):
        """记下起点 → 发 直行 100% → 每帧算投影距离/横向偏移 → 到 5.05m 自动停并报 δ"""
        if self.source is None or self.pose is None:
            return
        p = self.pose
        self.test5m = {'x0': p.x, 'y0': p.y, 'yaw0': p.yaw,
                       'maxyaw': 0.0, 'done': False, 't0': time.time()}
        self.demo_pts = None
        self.slider.setValue(100)
        self.source.send(P.pack_command(P.CMD_MANUAL, 0, 0, 100))
        self.lbl_test.setText('5m 直线中…（到 5.05m 自动停）')

    def _update_5m_test(self):
        t = self.test5m
        if t is None or t['done']:
            return
        dx = self.pose.x - t['x0']
        dy = self.pose.y - t['y0']
        a = math.radians(t['yaw0'])
        s = dx * math.cos(a) + dy * math.sin(a)          # 沿初始航向的投影
        d = -dx * math.sin(a) + dy * math.cos(a)         # 横向偏移
        dev = abs(((self.pose.yaw - t['yaw0'] + 180.0) % 360.0) - 180.0)
        if dev > t['maxyaw']:
            t['maxyaw'] = dev
        if s >= 5050.0:          # 到 5.05m 自动停
            if self.source is not None:
                self.source.send(P.pack_command(P.CMD_STOP))
            t['done'] = True
            delta = math.degrees(math.atan2(abs(d), s))
            self.lbl_test.setText(
                '5m 直线（5.05m 停）：s=%.2fm  横偏 %.1fcm\nδ=%.2f°（最大航向偏差 %.1f°）'
                % (s / 1000.0, abs(d) / 10.0, delta, t['maxyaw']))
        elif time.time() - t['t0'] > 30.0:
            t['done'] = True
            self.lbl_test.setText('5m 自测超时（30s 只走了 %.2fm）' % (s / 1000.0))

    # ---------------------------------------------- 自动演示
    def _start_auto_demo(self):
        """从当前位置出发，沿车头方向画一个 60cm 的正方形，依次走完 4 个点"""
        if self.source is None or self.pose is None:
            return
        p = self.pose
        a = math.radians(p.yaw)
        fx, fy = math.cos(a), math.sin(a)       # 车头方向
        lx, ly = -math.sin(a), math.cos(a)      # 左侧方向
        side = 600.0
        pts = []
        for u, v in ((side, 0.0), (side, side), (0.0, side), (0.0, 0.0)):
            pts.append((p.x + u * fx + v * lx, p.y + u * fy + v * ly))
        self.test5m = None
        self.demo_pts = pts
        self.demo_idx = 0
        self._goto_demo(0)

    def _start_auto_circle(self):
        """从当前位置出发，绕左侧的圆心画一个半径 25cm 的圆（12 个路点，回到起点）"""
        if self.source is None or self.pose is None:
            return
        p = self.pose
        a = math.radians(p.yaw)
        fx, fy = math.cos(a), math.sin(a)        # 车头方向
        lx, ly = -math.sin(a), math.cos(a)       # 左侧方向
        R = 250.0                                 # 半径 25cm
        cx = p.x + R * lx
        cy = p.y + R * ly                         # 圆心在车左侧 R 处（车在圆周上，车头是切线）
        n = 12
        pts = []
        for i in range(1, n + 1):
            phi = 2.0 * math.pi * i / n
            pts.append((cx - R * lx * math.cos(phi) + R * fx * math.sin(phi),
                        cy - R * ly * math.cos(phi) + R * fy * math.sin(phi)))
        self.test5m = None
        self.demo_pts = pts
        self.demo_idx = 0
        self._goto_demo(0)

    def _goto_demo(self, i):
        x, y = self.demo_pts[i]
        self.source.send(P.pack_command(P.CMD_GOTO, int(x), int(y)))
        self.demo_t0 = time.time()
        self.demo_armed = False
        self.lbl_test.setText('自动演示 %d/%d → (%d, %d)'
                              % (i + 1, len(self.demo_pts), int(x), int(y)))

    def _demo_step(self):
        if self.demo_pts is None:
            return
        code = self.pose.state
        mode = (code >> 4) & 0x0F
        nav = code & 0x0F
        if mode == 2 and nav in (1, 2):
            self.demo_armed = True       # 看到 TURN/DRIVE 才认后面的 DONE
        elif mode == 2 and nav == 3 and self.demo_armed:
            self.demo_armed = False
            self.demo_idx += 1
            if self.demo_idx >= len(self.demo_pts):
                self.demo_pts = None
                self.lbl_test.setText('自动演示完成 ✓')
            else:
                self._goto_demo(self.demo_idx)
        elif time.time() - self.demo_t0 > 40.0:
            self.demo_pts = None
            self.lbl_test.setText('自动演示超时，已中止')

    def _heartbeat(self):
        if self.source is not None and self.source.is_serial:
            try:
                self.source.send(P.pack_command(P.CMD_HEARTBEAT))
            except Exception:
                pass

    # ------------------------------------------------------------ 刷新
    def _tick(self):
        if self.source is None:
            return

        try:
            poses = self.source.poll()
            self._serial_fails = 0
        except Exception as e:
            # 偶发的 ClearCommError / PermissionError：连续失败 5 次就尝试自动重开串口
            self._serial_fails += 1
            self.map.hint = '串口读取出错：%s' % e
            self.map.update()
            if self._serial_fails >= 5 and getattr(self.source, 'is_serial', False):
                self._serial_fails = 0
                port = getattr(self.source, 'port', None)
                try:
                    self.source.close()
                except Exception:
                    pass
                try:
                    self.source = SerialSource(port)
                    self.map.hint = '串口已自动重连 %s' % port
                except Exception as e2:
                    self.map.hint = '串口重连失败：%s' % e2
                self.map.update()
            return

        for p in poses:
            if self.last_seq is not None:
                gap = (p.seq - self.last_seq) & 0xFFFF
                # 正常丢失：gap 是几百以内。gap 极大说明板子重启/重连过，
                # seq 从 0 重新计数，这时不能算丢包，直接重新同步。
                if 1 < gap < 500:
                    self.lost += gap - 1
            self.last_seq = p.seq
            self.rx_frames += 1
            self.pose = p

            self.map.pose = p
            self.map.trail.append((p.x, p.y))

            self.data_v.append(p.v)
            self.data_yaw.append(p.yaw)

        if poses:
            now = time.time()
            self.rate_buf.append(now)

            self.lbls['x'].setText('%+7d mm' % self.pose.x)
            self.lbls['y'].setText('%+7d mm' % self.pose.y)
            self.lbls['yaw'].setText('%+7.1f °' % self.pose.yaw)
            self.lbls['v'].setText('L%+4d R%+4d' % (self.pose.vL, self.pose.vR))
            self.lbls['vbat'].setText('%.2f V' % (self.pose.vbat / 1000.0))
            self.lbls['total'].setText('%d' % self.rx_frames)
            self.lbls['cnt'].setText('%d / %d' % (self.pose.cntL, self.pose.cntR))

            code = self.pose.state
            mode = (code >> 4) & 0x0F
            nav = code & 0x0F
            names = ['IDLE', 'TURN', 'DRIVE', 'DONE']
            if mode == 2:
                txt = 'GOTO:' + (names[nav] if nav < 4 else '?')
            elif mode == 1:
                txt = 'MANUAL'
            elif mode == 3:
                txt = 'RAW'
            else:
                txt = 'STOP'
            self.lbls['state'].setText(txt)

            try:
                self._update_5m_test()
                self._demo_step()
            except Exception:
                pass          # 创意功能出错绝不能影响主显示

            total = self.rx_frames + self.lost
            self.lbls['lost'].setText('%.2f %%' % (100.0 * self.lost / max(1, total)))

            if len(self.rate_buf) > 1:
                span = self.rate_buf[-1] - self.rate_buf[0]
                fps = (len(self.rate_buf) - 1) / span if span > 0 else 0
                self.lbls['fps'].setText('%.1f Hz' % fps)

            self.curve_v.setData(list(self.data_v))
            self.curve_yaw.setData(list(self.data_yaw))

            self.map.update()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args()

    if args.selftest:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

    pg.setConfigOptions(antialias=True, background=C_BG, foreground=C_DIM)

    app = QApplication(sys.argv)
    app.setFont(QFont('Microsoft YaHei', 9))

    win = MainWindow()
    win.show()

    if args.selftest:
        # 无人值守自检：跑 2 秒，点两个目标点，然后退出
        QTimer.singleShot(300, lambda: win._on_map_click(800, 0))
        QTimer.singleShot(3300, app.quit)

    app.exec()

    if args.selftest:
        print('frames=%d lost=%d pose=%s' % (win.rx_frames, win.lost, win.pose))
        ok = (win.rx_frames > 20 and win.pose is not None
              and win.pose.x > 100)
        print('SELFTEST', 'OK' if ok else 'FAIL')
        return 0 if ok else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
