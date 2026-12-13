#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全站图片线上审计: 抓取 sitemap 所有页面, 抽取图片 URL, 逐张实测 HTTP 状态码。"""
import urllib.request, urllib.error, re, concurrent.futures, json, sys

SITEMAP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sitemap.xml"
BASE = "https://www.solaronelighting.com"
UA = "Mozilla/5.0 (compatible; ImageAudit/1.0)"

IMG_EXT = r"(?:webp|jpg|jpeg|png|gif|avif|svg|bmp)"
# 宽松抽取: 绝对或相对图片 URL
BROAD = re.compile(r'(?:https?://[^\s"\']+?|/(?:static|media)[^\s"\']*?)\.' + IMG_EXT + r'(?:\?[^\s"\']*)?', re.I)
SRCSET = re.compile(r'(?:srcset|data-srcset)=["\']([^"\']+)["\']', re.I)
SRC = re.compile(r'(?:src|data-src)=["\']([^"\']+\.' + IMG_EXT + r'(?:\?[^\s"\']*)?)["\']', re.I)
META = re.compile(r'(?:property|name)=["\'](og:image|twitter:image|image)["\'][^>]*content=["\']([^"\']+)', re.I)

def fetch(url, timeout=25, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if binary:
                return r.status, None
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return -1, ""

def extract_imgs(html):
    found = set()
    # src / data-src
    for m in SRC.finditer(html):
        found.add(m.group(1))
    # srcset 拆分
    for m in SRCSET.finditer(html):
        for part in m.group(1).split(","):
            part = part.strip()
            url = part.split()[0] if part else ""
            if url:
                found.add(url)
    # og/twitter image
    for m in META.finditer(html):
        found.add(m.group(2))
    # 兜底: 全文宽松抽取 (含 JSON-LD / 内联背景)
    for m in BROAD.finditer(html):
        u = m.group(0)
        if "solaronelighting.com" in u or u.startswith("/"):
            found.add(u)
    return found

def norm(url):
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("/"):
        url = BASE + url
    return url

def main():
    with open(SITEMAP, encoding="utf-8") as f:
        xml = f.read()
    pages = re.findall(r"<loc>([^<]+)</loc>", xml)
    # 处理 sitemap index
    sub = re.findall(r"<loc>([^<]+\.xml)</loc>", xml)
    for s in sub:
        if s.endswith(".xml") and "sitemap" in s:
            st, body = fetch(s)
            if st == 200:
                pages += re.findall(r"<loc>([^<]+)</loc>", body)
    pages = sorted(set(pages))
    print(f"[i] 页面数: {len(pages)}", flush=True)

    url_to_pages = {}
    def get_page(u):
        st, html = fetch(u)
        if st != 200 or not html:
            print(f"  ! 页面抓取失败 {st}: {u}", flush=True)
            return
        for img in extract_imgs(html):
            a = norm(img)
            url_to_pages.setdefault(a, set()).add(u)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(get_page, pages))

    all_imgs = sorted(url_to_pages.keys())
    print(f"[i] 抽取到的唯一图片 URL: {len(all_imgs)}", flush=True)

    results = {}
    def test(u):
        st, _ = fetch(u)
        return u, st
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for u, st in ex.map(test, all_imgs):
            results[u] = st

    broken = {u: st for u, st in results.items() if st >= 400 or st == -1}
    ok = sum(1 for st in results.values() if 200 <= st < 300)
    print(f"[i] 200 正常: {ok} | 异常(>=400或连接失败): {len(broken)}", flush=True)

    report = {
        "total_pages": len(pages),
        "total_images": len(all_imgs),
        "ok": ok,
        "broken_count": len(broken),
        "broken": [
            {"url": u, "status": st, "pages": sorted(url_to_pages[u])}
            for u, st in sorted(broken.items())
        ],
    }
    with open("/tmp/image_audit_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    if broken:
        print("\n=== 异常图片清单 ===")
        for b in report["broken"]:
            print(f"  [{b['status']}] {b['url']}")
            print(f"       引用页: {', '.join(p.replace(BASE,'') for p in b['pages'][:3])}")
    else:
        print("\n✅ 全站图片无异常 (全部 200)。")

if __name__ == "__main__":
    main()
