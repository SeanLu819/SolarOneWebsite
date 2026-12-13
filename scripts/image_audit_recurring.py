#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
母素材库复核脚本: 文件名合规 + EXIF 元数据残留
用法: python scripts/image_audit_recurring.py [--dir 路径]
"""
import os
import re
import sys
import json
from datetime import datetime

try:
    from PIL import Image
    from PIL.ExifTags import TAGS
except ImportError:
    Image = None

DIRS = [
    r"D:\外贸项目\website\正式产品素材",
    r"D:\外贸项目\website\正式项目素材",
]

KNOWN_EXT = {'webp', 'svg', 'png', 'jpg', 'jpeg', 'avif', 'gif'}
RES = re.compile(r'(?<!\d)\d{3,4}p\b')
COMPLIANT = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*\.(?:webp|svg|png|jpg|jpeg|avif|gif)$')

# 禁止废词 (spec 第4节)
BAN_WORDS = ['img', 'image', 'photo', 'pic', 'picture', 'screenshot', 'dsc',
             'wechat-image', 'tmp', 'copy', 'untitled', 'new']

EXIF_KEYS = {
    270: 'ImageDescription', 271: 'Make', 272: 'Model', 274: 'Orientation',
    305: 'Software', 306: 'DateTime', 315: 'Artist', 33432: 'Copyright',
    36867: 'DateTimeOriginal', 34853: 'GPSInfo', 274: 'Orientation',
}


def has_cjk(s):
    return any(ord(c) > 127 for c in s)


def check_name(fn):
    """返回 (是否合规, 问题列表)"""
    issues = []
    if has_cjk(fn):
        issues.append('中文')
    base, ext = os.path.splitext(fn)
    ext_l = ext.lower().lstrip('.')
    if ext_l not in KNOWN_EXT:
        issues.append(f'扩展名非标准({ext})')
    if ext != ext.lower():
        issues.append('扩展名大写')
    stem = base
    if stem != stem.lower():
        issues.append('含大写')
    if ' ' in fn:
        issues.append('含空格')
    if '_' in fn:
        issues.append('含下划线')
    if RES.search(stem.lower()):
        issues.append('分辨率token')
    if re.search(r'[^a-z0-9.\-]', fn.lower()):
        issues.append('含非法字符')
    # 废词 (按 - 切分后整词匹配)
    toks = re.split(r'[-._]', stem.lower())
    for t in toks:
        if t in BAN_WORDS:
            issues.append(f'废词({t})')
    compliant = COMPLIANT.match(fn) is not None and not issues
    return compliant, issues


def scan_exif(path):
    """返回 (是否有元数据, 摘要dict)"""
    if Image is None:
        return None, {}
    try:
        im = Image.open(path)
        meta = {}
        # EXIF
        try:
            ex = im.getexif()
            if ex:
                for k, v in ex.items():
                    name = TAGS.get(k, str(k))
                    if name in ('Make', 'Model', 'Software', 'DateTime',
                                'DateTimeOriginal', 'Artist', 'Copyright',
                                'ImageDescription', 'GPSInfo', 'Orientation', 'XPTitle',
                                'XPComment', 'XPAuthor', 'XPKeywords'):
                        sv = str(v)
                        if len(sv) > 60:
                            sv = sv[:60] + '...'
                        meta.setdefault('EXIF', {})[name] = sv
        except Exception:
            pass
        # PNG text chunks / webp info
        for k in ('exif', 'icc_profile', 'dpi', 'transparency', 'gamma'):
            if k in im.info:
                v = im.info[k]
                size = len(v) if isinstance(v, (bytes, str)) else str(v)
                meta.setdefault('INFO', {})[k] = f'present({size})'
        # PNG 文本块
        if im.format == 'PNG':
            for k, v in im.info.items():
                if k.lower() in ('title', 'author', 'description', 'comment',
                                 'copyright', 'software', 'creation time',
                                 'disclaimer', 'warning', 'source'):
                    meta.setdefault('PNGTEXT', {})[k] = str(v)[:60]
            # tEXt/zTXt 原始
            try:
                txt = getattr(im, 'text', None)
                if isinstance(txt, dict):
                    for k, v in txt.items():
                        meta.setdefault('PNGTEXT', {})[k] = str(v)[:60]
            except Exception:
                pass
        return (len(meta) > 0), meta
    except Exception as e:
        return None, {'ERROR': str(e)[:80]}


def main():
    target = None
    if '--dir' in sys.argv:
        target = sys.argv[sys.argv.index('--dir') + 1]
    dirs = [target] if target else DIRS

    for d in dirs:
        if not os.path.isdir(d):
            print(f"[跳过] 目录不存在: {d}")
            continue
        print(f"\n{'='*70}\n目录: {d}\n{'='*70}")
        rows = []
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().rsplit('.', 1)[-1] in KNOWN_EXT:
                    rows.append(os.path.join(root, f))
        total = len(rows)
        bad = []
        exif_hits = []
        for full in rows:
            fn = os.path.basename(full)
            ok, issues = check_name(fn)
            if not ok:
                bad.append((full, ', '.join(issues)))
            has_meta, meta = scan_exif(full)
            if has_meta:
                exif_hits.append((full, meta))

        print(f"图片总数: {total}")
        print(f"文件名不合规: {len(bad)}")
        print(f"含 EXIF/元数据: {len(exif_hits)}")

        print(f"\n--- 不合规明细 ({len(bad)}) ---")
        for full, iss in bad:
            rel = os.path.relpath(full, d)
            print(f"  [{iss}]  {rel}")

        print(f"\n--- EXIF/元数据明细 ({len(exif_hits)}) ---")
        for full, meta in exif_hits:
            rel = os.path.relpath(full, d)
            flat = []
            for grp, kv in meta.items():
                for k, v in kv.items():
                    flat.append(f"{k}={v}")
            print(f"  {rel}\n      {' | '.join(flat)}")


if __name__ == '__main__':
    main()
