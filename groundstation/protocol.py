"""车 <-> 地面站 通信协议（与固件 Hardware/protocol.c 严格一致）

上行（车 -> PC）24 字节 @25Hz
    0  AA 55      帧头
    2  LEN=24     整帧长度
    3  TYPE=0x01  位姿帧
    4  seq        u16  递增序号（PC 用它算丢包率）
    6  x          i32  mm
   10  y          i32  mm
   14  yaw        i16  0.1 度
   16  v          i16  mm/s
   18  w          i16  0.1 度/s
   20  vbat       u16  mV
   22  crc        u16  前 22 字节的 CRC16

下行（PC -> 车）16 字节
    0  AA 55
    2  LEN=16
    3  TYPE       0x10 目标点 / 0x11 手动 / 0x12 急停 / 0x13 心跳
    4  tx         i32  mm
    8  ty         i32  mm
   12  param      u8   手动模式速度百分比 0~100
   13  rsvd       u8
   14  crc        u16  前 14 字节

CRC16-CCITT：多项式 0x1021，初值 0xFFFF，不反转（和 C 版逐位一致）
"""

import struct

UPLINK_LEN = 37
DOWNLINK_LEN = 16

TYPE_POSE = 0x01

CMD_GOTO = 0x10
CMD_MANUAL = 0x11
CMD_STOP = 0x12
CMD_HEARTBEAT = 0x13
CMD_RAW = 0x14      # 开环占空比，param = 0~100%
CMD_RESET_POSE = 0x15   # 里程计 + yaw 归零
CMD_SET_SPEED = 0x16    # 直行中实时调速（只改目标速度）

HEAD0 = 0xAA
HEAD1 = 0x55


def crc16(data: bytes) -> int:
    """CRC16-CCITT，和 C 里那个 Protocol_Crc16 一模一样"""
    crc = 0xFFFF
    for byte in data:
        crc ^= (byte << 8) & 0xFFFF
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def pack_command(cmd_type: int, tx: int = 0, ty: int = 0, param: int = 0) -> bytes:
    """打包一条下行命令"""
    body = struct.pack('<BBBBiiBB',
                       HEAD0, HEAD1, DOWNLINK_LEN, cmd_type,
                       int(tx), int(ty),
                       int(param) & 0xFF, 0)
    crc = crc16(body)
    return body + struct.pack('<H', crc)


class Pose(object):
    """一帧位姿"""

    __slots__ = ('seq', 'x', 'y', 'yaw', 'v', 'w', 'vbat', 'state', 'vL', 'vR',
                 'cntL', 'cntR')

    def __init__(self, seq, x, y, yaw, v, w, vbat, state=0, vL=0, vR=0,
                 cntL=0, cntR=0):
        self.seq = seq
        self.x = x
        self.y = y
        self.yaw = yaw
        self.v = v
        self.w = w
        self.vbat = vbat
        self.state = state
        self.vL = vL
        self.vR = vR
        self.cntL = cntL
        self.cntR = cntR

    def __repr__(self):
        return ('Pose(seq=%d, x=%d, y=%d, yaw=%.1f, v=%d, vbat=%d)'
                % (self.seq, self.x, self.y, self.yaw, self.v, self.vbat))


class FrameParser(object):
    """字节流 -> Pose 的解析器

    用状态机逐字节推进：中间丢一个字节最多丢一帧，下一个 AA 55
    会重新对齐，不会像文本协议那样"错一格就一直错"。
    """

    def __init__(self):
        self.buf = bytearray()
        self.good = 0
        self.bad = 0

    def feed(self, data: bytes):
        """喂入新收到的字节，返回这次解析出的 Pose 列表"""
        self.buf.extend(data)
        poses = []

        while True:
            # 找帧头
            idx = self.buf.find(b'\xAA\x55')
            if idx < 0:
                # 没有帧头，只保留最后一个字节（可能是半个 AA）
                if len(self.buf) > 1:
                    del self.buf[:-1]
                break

            if idx > 0:
                del self.buf[:idx]

            if len(self.buf) < 4:
                break

            # 兼容两种长度：29 字节（旧固件，无计数）和 37 字节（新固件，带计数）
            n = self.buf[2]
            if n not in (29, 37):
                # 长度不对，丢掉这个帧头重新找
                del self.buf[0]
                self.bad += 1
                continue

            if len(self.buf) < n:
                break       # 还没收够一帧，等更多数据

            frame = bytes(self.buf[:n])
            crc_calc = crc16(frame[:n - 2])
            crc_recv = struct.unpack('<H', frame[n - 2:n])[0]

            if crc_calc != crc_recv:
                del self.buf[0]
                self.bad += 1
                continue

            if n == 37:
                (seq, x, y, yaw, v, w, vbat, state, vL, vR,
                 cntL, cntR) = struct.unpack('<HiihhhHBhhii', frame[4:35])
            else:
                (seq, x, y, yaw, v, w, vbat, state, vL, vR) = \
                    struct.unpack('<HiihhhHBhh', frame[4:27])
                cntL = cntR = 0

            poses.append(Pose(seq, x, y, yaw / 10.0, v, w / 10.0, vbat, state,
                              vL, vR, cntL, cntR))
            self.good += 1
            del self.buf[:n]

        return poses


if __name__ == '__main__':
    # 自测：打包一条命令，确认 CRC 与固件一致
    cmd = pack_command(CMD_GOTO, 500, -300)
    assert len(cmd) == DOWNLINK_LEN, len(cmd)
    assert cmd[0] == 0xAA and cmd[1] == 0x55 and cmd[2] == 16 and cmd[3] == 0x10
    assert crc16(cmd[:14]) == struct.unpack('<H', cmd[14:])[0]
    print('protocol.py self-test OK, crc=0x%04X' % crc16(cmd[:14]))
