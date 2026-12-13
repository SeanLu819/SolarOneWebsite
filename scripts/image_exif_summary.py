#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXIF 元数据分类汇总 + 与生产静态目录交叉比对
用法: python scripts/image_exif_summary.py
"""
import os
import re
from collections import Counter, defaultdict

from PIL import Image
from PIL.ExifTags import TAGS

MASTER = r"D:\外贸项目\website\正式产品素材"
PROD_STATIC = r"E:\Python\PROJECT\website\static\images"
KNOWN_EXT = {'webp', 'png', 'jpg', 'jpeg', 'svg', 'avif', 'gif'}

# 需要关注的隐私/噪声字段
NOISE = {'Make', 'Model', 'Software', 'DateTime', 'DateTimeOriginal',
         'Artist', 'Copyright', 'ImageDescription', 'GPSInfo',
         'XPTitle', 'XPComment', 'XPAuthor', 'XPKeywords'}


def collect_prod_names(root):
    """生产静态目录里所有已部署图片文件名集合"""
    names = set()
    if not os.path.isdir(root):
        return names
    for cur, _, fs in os.walk(root):
        if '_variants' in cur or '_source' in cur:
            continue
        for f in fs:
            if f.lower().rsplit('.', 1)[-1] in KNOWN_EXT:
                names.add(f.lower())
    return names


def main():
    prod = collect_prod_names(PROD_STATIC)
    print(f"生产静态目录图片名(去重): {len(prod)}")

    rows = []
    for root, _, files in os.walk(MASTER):
        for f in files:
            if f.lower().rsplit('.', 1)[-1] in KNOWN_EXT:
                rows.append(os.path.join(root, f))

    cat_counter = Counter()
    detail = defaultdict(list)
    used_in_prod = 0
    unused = []
    for full in rows:
        fn = os.path.basename(full)
        if fn.lower() in prod:
            used_in_prod += 1
        else:
            unused.append(os.path.relpath(full, MASTER))
        try:
            im = Image.open(full)
            fmt = im.format
            tags = set()
            try:
                ex = im.getexif()
                for k, v in ex.items():
                    n = TAGS.get(k, str(k))
                    if n in NOISE:
                        tags.add(n)
            except Exception:
                pass
            if 'exif' in im.info:
                tags.add('EXIF_BLK')
            if 'icc_profile' in im.info:
                tags.add('ICC')
            if im.format == 'PNG':
                for k in im.info:
                    kl = k.lower()
                    if kl in ('software', 'creation time', 'title', 'author',
                              'description', 'comment', 'copyright', 'aigc'):
                        tags.add(f'PNG:{k}')
                    if 'xmp' in kl:
                        tags.add('XMP')
                try:
                    txt = getattr(im, 'text', None)
                    if isinstance(txt, dict):
                        for k in txt:
                            tags.add(f'PNGTEXT:{k}')
                except Exception:
                    pass
            if im.format == 'WEBP':
                for k in im.info:
                    if 'xmp' in k.lower():
                        tags.add('XMP')
                    if k.lower() == 'aigc':
                        tags.add('AIGC')
            if not tags:
                cat_counter['无元数据(干净)'] += 1
            else:
                for t in sorted(tags):
                    cat_counter[t] += 1
                    detail[t].append(os.path.relpath(full, MASTER))
            cat_counter[f'__fmt:{fmt}'] += 1
        except Exception as e:
            cat_counter['__打开失败'] += 1

    print(f"\n母素材图片总数: {len(rows)}")
    print(f"  在生产静态目录有同名文件: {used_in_prod}")
    print(f"  生产未见同名(疑为编辑稿/未上站): {len(unused)}")

    print("\n--- 元数据字段命中统计 ---")
    for k, v in sorted(cat_counter.items()):
        if k.startswith('__fmt:'):
            continue
        print(f"  {k}: {v}")
    print("\n--- 格式分布 ---")
    for k, v in sorted(cat_counter.items()):
        if k.startswith('__fmt:'):
            print(f"  {k[6:]}: {v}")

    print("\n--- 敏感/高优先级待清理样例 ---")
    for key in ('Software', 'DateTimeOriginal', 'DateTime', 'Creation Time',
                'PNG:Software', 'PNG:Creation Time', 'AIGC', 'XMP',
                'Make', 'Model', 'Artist', 'Copyright'):
        lst = detail.get(key, [])
        if lst:
            print(f"  [{key}] {len(lst)} 个, 例: {lst[:4]}")


if __name__ == '__main__':
    main()
