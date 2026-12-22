"""Bounded Java NBT reader. Keep numeric arrays packed to avoid expanding terrain."""
import struct
import zlib
from pathlib import Path

LIMIT = 32 * 1024 * 1024


def unpack(raw, codec):
    if codec == 3:
        if len(raw) > LIMIT:
            raise ValueError("未压缩数据超限")
        return raw
    if codec not in (1, 2):
        raise ValueError(f"不支持的压缩方式 {codec}")
    stream = zlib.decompressobj(31 if codec == 1 else 15)
    data = stream.decompress(raw, LIMIT + 1)
    if len(data) > LIMIT or not stream.eof or stream.unused_data:
        raise ValueError("压缩数据不完整、超限或有多余内容")
    return data


class Reader:
    def __init__(self, data):
        self.buf = memoryview(data)
        self.i = 0
        self.budget = 1500000

    def take(self, n):
        i = self.i
        self.i += n
        if n < 0 or self.i > len(self.buf):
            raise ValueError("NBT 长度错误")
        return self.buf[i:self.i]

    def number(self, n):
        return int.from_bytes(self.take(n), 'big', signed=True)

    def string(self):
        b = bytes(self.take(int.from_bytes(self.take(2), 'big')))
        # Java modified UTF-8 represents supplementary characters as surrogate pairs.
        s = b.replace(b'\xc0\x80', b'\0').decode('utf-8', 'surrogatepass')
        if b'\xed' in b:
            s = s.encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'replace')
        return s

    def tag(self, kind, depth=0):
        self.budget -= 1
        if self.budget < 0 or depth > 96:
            raise ValueError("NBT 结构超过限制")
        if 1 <= kind <= 4:
            return self.number(1 << (kind-1))
        if kind in (5,6):
            return struct.unpack('>f' if kind == 5 else '>d', self.take(4 if kind == 5 else 8))[0]
        if kind == 8:
            return self.string()
        if kind == 10:
            obj = {}
            while code := self.take(1)[0]:
                key = self.string()
                if key in obj:
                    raise ValueError("NBT 重复字段")
                obj[key] = self.tag(code, depth+1)
            return obj
        if kind == 9:
            code = self.take(1)[0]
            n = self.number(4)
            if not 0 <= n <= self.budget:
                raise ValueError("NBT 列表长度错误")
            return [self.tag(code, depth+1) for _ in range(n)]
        if kind in (7,11,12):
            return self.take(self.number(4) * {7:1,11:4,12:8}[kind])
        raise ValueError(f"未知 NBT 标签 {kind}")

    def root(self):
        if self.take(1)[0] != 10:
            raise ValueError("NBT 根节点错误")
        self.string()
        result = self.tag(10)
        if self.i != len(self.buf):
            raise ValueError("NBT 尾部数据异常")
        return result


def linked(p):
    return p.is_symlink() or getattr(p,'is_junction',lambda:False)()


def dat(p):
    if linked(p) or not p.is_file() or p.stat().st_size > LIMIT:
        raise ValueError("文件不存在、过大或为链接")
    return Reader(unpack(p.read_bytes(),1)).root()


ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, zlib.error, struct.error)


def region(p, rx, rz, warn):
    """Read one chunk at a time. A corrupt slot must not hide the rest of a file."""
    size = p.stat().st_size
    with p.open('rb') as f:
        table = f.read(8192)
        if len(table) < 8192:
            raise ValueError("区域文件头不完整")
        used = set()
        for slot, (entry,) in enumerate(struct.iter_unpack('>I',table[:4096])):
            if not entry:
                continue
            x,z = rx*32+slot%32, rz*32+slot//32
            off,sectors = entry >> 8, entry & 255
            try:
                if off < 2 or not sectors or (off+sectors)*4096 > size:
                    raise ValueError("区块索引超出文件")
                span = range(off,off+sectors)
                if used.intersection(span):
                    raise ValueError("区块扇区重叠")
                used.update(span)
                f.seek(off*4096)
                n, codec = struct.unpack('>IB',f.read(5))
                if n < 1 or n+4 > sectors*4096:
                    raise ValueError("区块长度错误")
                if codec & 128:
                    ext = p.with_name(f'c.{x}.{z}.mcc')
                    if linked(ext) or not ext.is_file() or ext.stat().st_size > LIMIT:
                        raise ValueError("外置区块不完整或不受支持")
                    raw = ext.read_bytes()
                else:
                    raw = f.read(n-1)
                chunk = Reader(unpack(raw,codec&127)).root()
            except ERRORS as exc:
                warn(f'{x},{z}',exc)
                continue
            yield x,z,chunk
