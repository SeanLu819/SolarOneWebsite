#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字节级 EXIF/元数据剥离器 — 零重编码、零画质损失、不撑大体积
- 剥离: EXIF / XMP / IPTC / PNG tEXt,zTXt,iTXt,eXIf,tIME / JPEG COM
- 保留: ICC 色彩配置 (iCCP / APP2)、图像压缩数据、动画帧
用法: python scripts/image_exif_strip.py [--apply]   (默认 dry-run)
"""
import os
import sys
import struct

try:
    from PIL import Image
except ImportError:
    Image = None

MASTER = r"D:\外贸项目\website\正式产品素材"

PNG_DROP = {b'tEXt', b'zTXt', b'iTXt', b'eXIf', b'tIME'}
WEBP_DROP = {b'EXIF', b'XMP '}
WEBP_EXIF_FLAG = 0x08
WEBP_XMP_FLAG = 0x04


def strip_png(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None, []
    out = bytearray(data[:8])
    pos, n, removed = 8, len(data), []
    while pos < n:
        if pos + 8 > n:
            out += data[pos:]
            break
        length = struct.unpack('>I', data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 8 + length + 4
        if end > n:
            out += data[pos:]
            break
        if ctype in PNG_DROP:
            removed.append(ctype.decode('latin1'))
        else:
            out += data[pos:end]
        pos = end
    return bytes(out), removed


def strip_jpeg(data):
    if data[:2] != b'\xff\xd8':
        return None, []
    out = bytearray(b'\xff\xd8')
    pos, n, removed = 2, len(data), []
    while pos < n:
        if data[pos] != 0xFF:
            out += data[pos:]
            break
        marker = data[pos + 1]
        if marker == 0xD9:          # EOI
            out += b'\xff\xd9'
            break
        if marker == 0xDA:          # SOS -> 之后的熵编码数据整段照抄
            out += data[pos:]
            break
        if pos + 4 > n:
            out += data[pos:]
            break
        seg_len = struct.unpack('>H', data[pos + 2:pos + 4])[0]
        seg_end = pos + 2 + seg_len
        if seg_end > n:
            out += data[pos:]
            break
        payload = data[pos + 4:pos + 4 + 30]
        drop, tag = False, ''
        if marker == 0xE1:          # APP1: EXIF 或 XMP
            if payload.startswith(b'Exif\x00\x00'):
                drop, tag = True, 'APP1:EXIF'
            elif b'xap' in payload or b'XMP' in payload:
                drop, tag = True, 'APP1:XMP'
        elif marker == 0xED:        # APP13: IPTC
            drop, tag = True, 'APP13:IPTC'
        elif marker == 0xFE:        # COM
            drop, tag = True, 'COM'
        if not drop:
            out += data[pos:seg_end]
        else:
            removed.append(tag)
        pos = seg_end
    return bytes(out), removed


def strip_webp(data):
    if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        return None, []
    out = bytearray(data[:12])
    pos, n, removed = 12, len(data), []
    while pos + 8 <= n:
        cc = data[pos:pos + 4]
        size = struct.unpack('<I', data[pos + 4:pos + 8])[0]
        end = pos + 8 + size
        if end > n:
            out += data[pos:]
            break
        pad = size & 1
        if cc in WEBP_DROP:
            removed.append(cc.decode('latin1').strip())
        else:
            chunk = bytearray(data[pos:end + pad])
            if cc == b'VP8X':
                # 清掉 VP8X 里的 EXIF / XMP 标志位，保持容器自洽
                chunk[8] &= ~WEBP_EXIF_FLAG
                chunk[8] &= ~WEBP_XMP_FLAG
            out += chunk
        pos = end + pad
    out[4:8] = struct.pack('<I', len(out) - 8)
    return bytes(out), removed


def detect(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return 'PNG'
    if data[:2] == b'\xff\xd8':
        return 'JPEG'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'WEBP'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return 'GIF'
    return None


def main():
    apply = '--apply' in sys.argv
    total = cleaned = skipped = failed = 0
    by_fmt = {}
    failures = []

    for root, _, files in os.walk(MASTER):
        for fn in files:
            path = os.path.join(root, fn)
            try:
                with open(path, 'rb') as fh:
                    data = fh.read()
            except Exception as e:
                failures.append((path, f'read: {e}'))
                continue
            fmt = detect(data)
            if fmt is None:
                continue
            total += 1
            if fmt == 'GIF':
                skipped += 1
                by_fmt.setdefault('GIF(skip)', 0)
                by_fmt['GIF(skip)'] += 1
                continue
            stripped, removed = {
                'PNG': strip_png, 'JPEG': strip_jpeg, 'WEBP': strip_webp
            }[fmt](data)
            if stripped is None:
                failures.append((path, 'parse failed'))
                continue
            if not removed or len(stripped) == len(data):
                skipped += 1
                by_fmt.setdefault(f'{fmt}(no-meta)', 0)
                by_fmt[f'{fmt}(no-meta)'] += 1
                continue

            # 校验: 用 Pillow 确认剥离后仍可正常解码、尺寸一致
            if Image is not None:
                import io
                try:
                    im_o = Image.open(io.BytesIO(data)); im_o.load()
                    im_n = Image.open(io.BytesIO(stripped)); im_n.load()
                    if im_o.size != im_n.size or im_o.format != im_n.format:
                        failures.append((path, f'size/fmt mismatch {im_o.size}{im_o.format} -> {im_n.size}{im_n.format}'))
                        failed += 1
                        continue
                except Exception as e:
                    failures.append((path, f'verify: {e}'))
                    failed += 1
                    continue

            if apply:
                tmp = path + '.strip-tmp'
                try:
                    with open(tmp, 'wb') as fh:
                        fh.write(stripped)
                    os.replace(tmp, path)
                except Exception as e:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                    failures.append((path, f'write: {e}'))
                    failed += 1
                    continue
            cleaned += 1
            by_fmt.setdefault(fmt, 0)
            by_fmt[fmt] += 1
            if not apply:
                print(f"  [DRY] {os.path.relpath(path, MASTER)}  去掉 {removed}  "
                      f"{len(data)} -> {len(stripped)} bytes")

    print(f"\n{'应用到磁盘' if apply else 'DRY-RUN 预览'}")
    print(f"扫描文件: {total} | 需清理: {cleaned} | 无需清理: {skipped} | 失败: {failed}")
    print("按格式:", by_fmt)
    if failures:
        print(f"\n失败明细 ({len(failures)}):")
        for p, r in failures[:20]:
            print(f"  {os.path.relpath(p, MASTER)} -> {r}")


if __name__ == '__main__':
    main()
