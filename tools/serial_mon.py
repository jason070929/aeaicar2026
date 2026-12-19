# -*- coding: utf-8 -*-
"""
串口调试小工具（替代"没有发送新行选项"的串口助手）

用法：
    python serial_mon.py COM12 38400

输入：
    AT                 -> 自动补上回车换行（\r\n）后发送
    hex 41 54 0D 0A    -> 按十六进制原样发送
    baud 115200        -> 改波特率（重开串口）
    /hex               -> 切换"接收显示"为十六进制
    /quit              -> 退出
"""

import sys
import threading
import time

import serial
from serial.tools import list_ports


def list_ports_text():
    out = []
    for p in list_ports.comports():
        out.append("  %-8s %s" % (p.device, p.description))
    return "\n".join(out) if out else "  (没有找到串口)"


class Monitor(object):
    def __init__(self, port, baud):
        self.port = port
        self.baud = baud
        self.hex_recv = False
        self.ser = None
        self.alive = True

    def open(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = serial.Serial(self.port, self.baud, timeout=0.05)
        print("[已打开] %s @ %d" % (self.port, self.baud))

    def read_loop(self):
        buf = bytearray()
        while self.alive:
            try:
                data = self.ser.read(64)
            except Exception as e:
                print("\n[读错误] %s" % e)
                time.sleep(0.5)
                continue
            if not data:
                continue

            if self.hex_recv:
                print(" ".join("%02X" % b for b in data), flush=True)
                continue

            # 文本模式：按行输出，非 ASCII 用 ? 代替
            buf.extend(data)
            while b"\n" in buf:
                line, buf = bytes(buf).split(b"\n", 1)
                buf = bytearray(buf)
                text = line.decode("utf-8", "replace").rstrip("\r")
                if any(ord(c) > 126 for c in text):
                    print("[HEX] " + " ".join("%02X" % b for b in line), flush=True)
                else:
                    print("<< " + text, flush=True)

    def send(self, payload):
        self.ser.write(payload)
        print(">> " + " ".join("%02X" % b for b in payload), flush=True)

    def run(self):
        self.open()
        t = threading.Thread(target=self.read_loop, daemon=True)
        t.start()

        print("命令：直接输入内容回车发送（自动加 \\r\\n）；"
              "hex 41 54 0D 0A；baud 115200；/hex；/quit")
        while True:
            try:
                line = input()
            except (EOFError, KeyboardInterrupt):
                break

            s = line.strip()
            if not s:
                continue
            low = s.lower()

            if low in ("/quit", "quit", "exit"):
                break
            if low == "/hex":
                self.hex_recv = not self.hex_recv
                print("[接收模式] %s" % ("HEX" if self.hex_recv else "文本"))
                continue
            if low.startswith("baud "):
                try:
                    self.baud = int(s.split()[1])
                    self.open()
                except Exception as e:
                    print("[错误] %s" % e)
                continue
            if low.startswith("hex "):
                try:
                    payload = bytes.fromhex(s[4:].replace(",", " "))
                    self.send(payload)
                except Exception as e:
                    print("[错误] 不是合法的十六进制：%s" % e)
                continue

            # 普通文本：自动补 \r\n
            self.send(s.encode("utf-8") + b"\r\n")


def main():
    if len(sys.argv) < 2:
        print("用法：python serial_mon.py <端口> [波特率]")
        print("当前串口：")
        print(list_ports_text())
        return

    port = sys.argv[1]
    baud = int(sys.argv[2]) if len(sys.argv) > 2 else 38400
    try:
        Monitor(port, baud).run()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print("[错误] %s" % e)
        print("当前串口：")
        print(list_ports_text())


if __name__ == "__main__":
    main()
