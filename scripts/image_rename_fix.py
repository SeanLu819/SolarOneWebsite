#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
母素材库图片命名修复脚本 (case-fix)
- 修复 NTFS 大小写不敏感导致的大写文件改名失败 (uuid 临时名中转)
- 仅处理已批准范围: 大写仅改大小写 / 空格等常规改名 / 排除中文 / 排除 baseball 冲突目录
- 所有改名记录到 CSV (可逆回退)
"""
import os
import re
import csv
import sys
import uuid
import hashlib
from datetime import datetime

DIRS = [
    r"D:\外贸项目\website\正式产品素材",
    r"D:\外贸项目\website\正式项目素材",
]
KNOWN_EXT = {'webp', 'svg', 'png', 'jpg', 'jpeg', 'avif', 'gif'}
# 分辨率 token: 1080p/855p/720p/540p/650p 等 (3-4 位数字 + p)
RES = re.compile(r'(?<!\d)\d{3,4}p\b')
# 合规正则: 全小写、连字符、已知扩展名 (不准用 re.I)
COMPLIANT = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*\.(?:webp|svg|png|jpg|jpeg|avif|gif)$')
# baseball 冲突目录: 用户待决定保留哪份, 整目录排除自动改名
EXCLUDE_DIR_KEYWORDS = ['baseball']
# 相机原片/废稿: 下划线前缀 + 字母 (如 _F6A2273), 用户已明确排除不动
RAW_JUNK = re.compile(r'^_[a-z]')


def has_cjk(s):
    return any(ord(c) > 127 for c in s)


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def proposed(fn):
    """返回按规范改名后的文件名, 不可改名(中文/非图)返回 None"""
    base, ext = os.path.splitext(fn)
    ext = ext.lower().lstrip('.')
    if ext not in KNOWN_EXT:
        return None
    if has_cjk(fn):
        return None
    # 双扩展名修正: .webp.png 实际是 png
    if base.lower().endswith(tuple('.' + e for e in KNOWN_EXT)):
        inner = base.lower().rsplit('.', 1)[-1]
        if inner in KNOWN_EXT and ext in KNOWN_EXT:
            base = base.rsplit('.', 1)[0]
            ext = inner
    stem = base.lower()
    stem = RES.sub('', stem)
    stem = re.sub(r'[^a-z0-9-]', '-', stem)
    stem = re.sub(r'-+', '-', stem).strip('-')
    if stem.endswith('-bar'):
        stem = stem[:-4] + '-banner'
    elif '-bar-' in stem:
        stem = stem.replace('-bar-', '-banner-')
    new = f"{stem}.{ext}"
    return new


def is_compliant(fn):
    return COMPLIANT.match(fn) is not None


def in_exclude_dir(root):
    rl = root.lower()
    return any(k in rl for k in EXCLUDE_DIR_KEYWORDS)


def scan():
    rows = []
    for d in DIRS:
        for root, dirs, files in os.walk(d):
            for f in files:
                if f.lower().rsplit('.', 1)[-1] in KNOWN_EXT:
                    rows.append((root, f))
    return rows


def categorize(rows):
    cat = {
        'compliant': [],
        'case_only': [],
        'rename': [],
        'chinese': [],
        'baseball_pending': [],
        'raw_excluded': [],
    }
    for root, f in rows:
        full = os.path.join(root, f)
        if in_exclude_dir(root):
            cat['baseball_pending'].append(full)
            continue
        if has_cjk(f):
            cat['chinese'].append(full)
            continue
        base0 = os.path.splitext(f)[0].lower()
        if RAW_JUNK.match(base0):
            cat['raw_excluded'].append(full)
            continue
        p = proposed(f)
        if p is None:
            # 非图或无法处理 -> 视作 chinese/junk 已排除; 这里不再单列
            cat['chinese'].append(full)
            continue
        if is_compliant(f):
            cat['compliant'].append(full)
            continue
        if p == f:
            cat['compliant'].append(full)
            continue
        if p.lower() == f.lower():
            # 仅大小写不同 -> 需要 uuid 中转
            cat['case_only'].append((full, p))
        else:
            cat['rename'].append((full, p))
    return cat


def do_rename(cat, log_path, dry_run=True):
    log = []
    # 1) case-only: uuid 临时名中转击败 NTFS 大小写不敏感
    for full, p in cat['case_only']:
        new_full = os.path.join(os.path.dirname(full), p)
        if dry_run:
            log.append((full, new_full, 'case_dry'))
            continue
        tmp = full + '.' + uuid.uuid4().hex + '.tmpcase'
        os.rename(full, tmp)
        os.rename(tmp, new_full)
        log.append((full, new_full, 'case'))

    # 2) rename: 常规改名 + MD5 去重
    for full, p in cat['rename']:
        new_full = os.path.join(os.path.dirname(full), p)
        if os.path.exists(new_full):
            if md5(full) == md5(new_full):
                log.append((full, new_full, 'dup_skip'))
                continue
            base, ext = os.path.splitext(new_full)
            cand = f"{base}-2{ext}"
            i = 2
            while os.path.exists(cand):
                i += 1
                cand = f"{base}-{i}{ext}"
            if dry_run:
                log.append((full, cand, 'rename_dry_collision'))
                continue
            os.rename(full, cand)
            log.append((full, cand, 'rename_collision'))
            continue
        if dry_run:
            log.append((full, new_full, 'rename_dry'))
            continue
        os.rename(full, new_full)
        log.append((full, new_full, 'rename'))

    if not dry_run and log:
        with open(log_path, 'a', newline='', encoding='utf-8-sig') as fh:
            w = csv.writer(fh)
            for old, new, op in log:
                w.writerow([old, new, op])
    return log


def main():
    dry = '--dry-run' in sys.argv
    rows = scan()
    cat = categorize(rows)
    total = len(rows)
    print(f"=== 母素材库命名诊断 ({'DRY-RUN' if dry else 'EXECUTE'}) ===")
    print(f"图片总数: {total}")
    print(f"  合规(全小写连字符): {len(cat['compliant'])}")
    print(f"  仅大小写需改 (case_only): {len(cat['case_only'])}")
    print(f"  常规改名 (空格/其它): {len(cat['rename'])}")
    print(f"  中文名(待定): {len(cat['chinese'])}")
    print(f"  baseball目录(待定): {len(cat['baseball_pending'])}")
    print(f"  相机原片/废稿排除(_F等): {len(cat['raw_excluded'])}")

    print("\n--- case_only 详细 (将用小写化+uuid中转) ---")
    for full, p in cat['case_only']:
        print(f"  {os.path.basename(full)}  ->  {p}")

    print("\n--- rename 详细 (常规改名) ---")
    for full, p in cat['rename']:
        print(f"  {os.path.basename(full)}  ->  {p}")

    if not dry:
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        log_path = r"D:\外贸项目\website\master-rename-casefix-" + stamp + ".csv"
        log = do_rename(cat, log_path, dry_run=False)
        done = [x for x in log if x[2] in ('case', 'rename', 'rename_collision')]
        skip = [x for x in log if x[2] in ('dup_skip',)]
        print(f"\n已执行改名: {len(done)} | 真重复跳过: {len(skip)}")
        print(f"日志: {log_path}")
        # 终态复扫
        rows2 = scan()
        cat2 = categorize(rows2)
        print(f"终态: 合规 {len(cat2['compliant'])} | case_only {len(cat2['case_only'])} | rename {len(cat2['rename'])} | 中文 {len(cat2['chinese'])} | baseball {len(cat2['baseball_pending'])} | 废稿排除 {len(cat2['raw_excluded'])}")
    else:
        do_rename(cat, '', dry_run=True)


if __name__ == '__main__':
    main()
