#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Visual Review — 本地可视化评审脚本（解决"改完只能靠部署才看得到"的黑盒问题）

做什么：
  1. 自动拉起 Django dev server（随机端口）
  2. 用 Playwright 驱动本机 Edge，按六档视口 × 深/浅双主题 × 脚本两轮
     （JS 开启 / JS 关闭）渲染指定页面（390 手机 / 768 平板 / 1024 导航收汉堡 /
     1025 全量导航 / 1200 三列网格 / 1280 桌面）
  3. 扫描"横向溢出"元素（元素级 scrollWidth > clientWidth，排除合法滚动容器）
  4. 校验 HTTP 状态与主题是否真的生效（避免静默产出一份"全是 404 / 全是深色"的假报告）
  5. 生成一份自包含 HTML 报告：每个主题六档截图并排 + 溢出元素清单 + 关键测量值

页面覆盖（P3-2 / P4）：默认路径覆盖**每一种页面模板** —— 首页 / 产品列表 / 产品详情
（product_detail.html）/ 系列首页（product_overview.html）/ 项目列表 / 项目详情
（project_detail.html）/ 新闻 / 关于 / 联系；且**每个页面都跑深色 + 浅色两套主题**。
P4 起额外覆盖 `/ar/`（RTL）、`/ar/products/`、`/ar/stadium-lighting/`、`/fr/`、
`/ru/products/` 这五个带语言前缀的路径 —— 阿拉伯语 RTL 与西里尔/拉丁扩展字符
只在这些路径上出现。脚本关闭（JS 关闭）那轮只采默认深色。

用法：
    python scripts/e2e/visual_review.py
    python scripts/e2e/visual_review.py --paths /products/rt400hb/ /products/
    python scripts/e2e/visual_review.py --paths /ar/ --widths 390 1024
    python scripts/e2e/visual_review.py --widths 390 768 --no-fullpage
    python scripts/e2e/visual_review.py --themes light                # 只跑浅色
    python scripts/e2e/visual_review.py --themes dark --widths 390 --no-fullpage   # 最快冒烟

产物：
    .workbuddy/preview/review_<时间戳>/index.html   ← 浏览器直接打开
    .workbuddy/preview/review_<时间戳>/shots/*.png

注意：本脚本在 scripts/e2e/ 下，项目根目录 = Path(__file__).resolve().parents[2]
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# P3-2：默认路径覆盖每一种页面模板（每条都实测 200，见 pages/tests.py 的
# P3VisualReviewCoverageTests 守卫）。顺序 = 报告里的顺序。
DEFAULT_PATHS = [
    "/",                                    # home
    "/products/",                           # 产品列表
    "/stadium-lighting/",                                 # 体育泛词落地页 v1.10.23 P4-A
    "/projects/football/",               # 足球场照明项目集合（真实案例页，Tier-2）
    "/projects/tennis/",                 # 网球场照明项目集合（真实案例页，Tier-2）
    "/products/rt400hb/",                   # product_detail.html
    "/products/rgb-rgbw/",                  # product_overview.html（另一套产品模板）
    "/projects/",                           # 项目列表
    "/projects/chunan-velodrome/",          # project_detail.html
    "/news/",                               # 新闻列表（v1.6.3 卡片网格）
    "/news/low-cct-high-cri-high-mast-led-retrofit/",  # news_detail.html
    "/about/",                              # 关于
    "/privacy/",                            # 隐私政策（B1/F1）
    "/terms/",                              # 服务条款（B1/F1）
    "/contact/",                            # 联系
    # P4（2026-12-14）：非英语语种此前从未被截图。阿语是 RTL（html dir="rtl"），
    # 卡片排版 / <bdi> 隔离 / 侧栏逻辑属性只能靠真渲染验证；/ru/ 吃 cyrillic
    # 字体子集，/fr/ 吃 latin-ext。英文仍是基线，这些排在后面。
    "/ar/",                                 # RTL 首页（阿拉伯语）
    "/ar/products/",                        # RTL 产品列表（卡片 + 侧栏）
    "/ar/stadium-lighting/",                # RTL 体育照明落地页
    "/fr/",                                 # latin-ext 字符集（法语）
    "/ru/products/",                        # cyrillic 字体子集（俄语）
]

# 视口定义：(标签, 宽, 高, 是否模拟移动端)
# P2（2026-12-13）：除三档布局档位外，必须采到**导航切换点两侧**。base.css 在
# ≤1024 收起 .nav-links 换成汉堡，≥1025 恢复全量导航；1200 起网格升三列。
# 1024 / 1025 只差 1px，却是回归最容易漏的一对：汉堡残留、抽屉遮住 CTA、
# sticky 侧栏 top 与真实导航高度错位，都只会在其中一侧出现。
VIEWPORTS = [
    ("mobile", 390, 844, True),
    ("tablet", 768, 1024, False),
    ("nav-collapsed", 1024, 768, False),
    ("nav-expanded", 1025, 768, False),
    ("grid-3col", 1200, 800, False),
    ("desktop", 1280, 800, False),
]

#: 报告里每个视口的说明。键必须与 VIEWPORTS 的标签一一对应
#: （守卫 P3VisualReviewCoverageTests.test_viewport_labels_match_viewports）。
VIEWPORT_LABELS = {
    "mobile": "iPhone 12",
    "tablet": "iPad",
    "nav-collapsed": "1024 · 导航收汉堡",
    "nav-expanded": "1025 · 全量导航",
    "grid-3col": "1200 · 三列网格",
    "desktop": "Desktop",
}

# 主题轴（P3-2）：dark 是 base.html 的默认主题，light 由用户切换。
THEMES = ("dark", "light")

# 脚本轴（P4，2026-12-14）：JS 关闭那一轮是「渐进增强」契约的唯一证据 ——
# 站内所有「先隐藏再由脚本显示」都必须由 html.js 门控（AGENTS §8），
# 抽屉 / 语言菜单 / reveal 动画在无 JS 时只能更朴素，不能消失或点不开。
# ⚠️ 无 JS 时主题初始化脚本（localStorage['theme'] → data-theme）不会执行，
# 页面只有 base.html 硬编码的默认深色，所以该轮只跑 dark（浅色无从注入）。
JS_MODES = ("js", "nojs")
JS_MODE_LABELS = {"js": "JS 开启", "nojs": "JS 关闭 · 仅深色"}
NOJS_THEMES = ("dark",)

# 主题必须在文档开始前就位，否则首帧会先闪深色再切浅色。
# base.html 的 <head> 内联脚本读 localStorage['theme']（'dark' | 'light'）后设置
# <html data-theme>，所以预置这个键就等于"用户上次选了浅色"。
# 为什么不用点按钮：移动端 .theme-toggle 在抽屉里不可见，点法只在桌面档成立。
THEME_STORAGE_KEY = "theme"
THEME_INIT_JS = "try{localStorage.setItem('%s','%s')}catch(e){}"

# 报告里显示的主题名（键必须与 THEMES 一致）
THEME_LABELS = {"dark": "深色 Dark", "light": "浅色 Light"}


# --------------------------------------------------------------------------
# 服务端
# --------------------------------------------------------------------------
def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port: int) -> subprocess.Popen:
    """后台启动 Django dev server。"""
    env = os.environ.copy()
    env.setdefault("DJANGO_SETTINGS_MODULE", "solarone.settings")
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [
        sys.executable, "manage.py", "runserver",
        f"127.0.0.1:{port}", "--noreload", "--insecure",
    ]
    proc = subprocess.Popen(
        cmd, cwd=str(ROOT), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    # 等待端口就绪
    deadline = time.time() + 45
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise RuntimeError(f"dev server 启动失败：\n{out}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return proc
        except OSError:
            time.sleep(0.3)
    proc.terminate()
    raise RuntimeError("dev server 启动超时（45s）")


# --------------------------------------------------------------------------
# 浏览器侧探针
# --------------------------------------------------------------------------
SCAN_JS = r"""
() => {
  const VW = __TARGET_VW__;
  const out = [];
  const isScrollable = (cs) => {
    const ox = cs.overflowX;
    return ox === 'auto' || ox === 'scroll';
  };
  const path = (el) => {
    if (!el || el.nodeType !== 1) return '';
    const parts = [];
    let cur = el, depth = 0;
    while (cur && cur.nodeType === 1 && depth < 5) {
      let seg = cur.tagName.toLowerCase();
      if (cur.id) { parts.unshift(seg + '#' + cur.id); break; }
      const cls = (cur.className && typeof cur.className === 'string')
        ? cur.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
      if (cls) seg += '.' + cls;
      parts.unshift(seg);
      cur = cur.parentElement; depth++;
    }
    return parts.join(' > ');
  };
  document.querySelectorAll('*').forEach((el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const sw = el.scrollWidth, cw = el.clientWidth;
    if (cw <= 0) return;
    if (sw - cw > 1 && !isScrollable(cs)) {
      const r = el.getBoundingClientRect();
      out.push({
        sel: path(el),
        scrollWidth: sw, clientWidth: cw, over: sw - cw,
        rectW: Math.round(r.width),
        overflowX: cs.overflowX,
      });
    }
  });
  // 按超出量降序，去重
  const seen = new Set(); const uniq = [];
  out.sort((a, b) => b.over - a.over);
  for (const it of out) {
    const k = it.sel + '|' + it.over;
    if (seen.has(k)) continue;
    seen.add(k); uniq.push(it);
    if (uniq.length >= 12) break;
  }
  return {
    // 页面级：必须用"设定视口宽度"做基准。
    // is_mobile=True 时内容过宽会把 window.innerWidth 一起撑大，
    // 用 innerWidth 当基准会让断言永远为 0（自我掩盖）。
    docScrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body ? document.body.scrollWidth : 0,
    innerWidth: window.innerWidth,
    targetVW: VW,
    pageOverflow: document.documentElement.scrollWidth - VW,
    overflow: uniq,
    // 主题证据（P3-2）：证明浅色档真的渲染成了浅色，而不是两张一样的深色图。
    theme: document.documentElement.getAttribute('data-theme'),
    bodyBg: document.body ? getComputedStyle(document.body).backgroundColor : '',
  };
}
"""


def _slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_") or "root"


def _capture(page, shot: Path, fullpage: bool, via_cdp: bool):
    """截图。JS 关闭轮必须走 CDP —— 原因见下方注释。"""
    shot.parent.mkdir(parents=True, exist_ok=True)
    if not via_cdp:
        page.screenshot(path=str(shot), full_page=fullpage)
        return
    # 🔴 JS 关闭时不能用 Playwright 的 page.screenshot()：它在截图前会注入脚本
    # 等 document.fonts.ready，而浏览器上下文已禁用 JS，这段注入永远不 resolve，
    # 于是固定 30s 超时（实测 /products/fl6m/ 的 nojs 轮必超时；/ar/ 不超时只是
    # 因为它用系统阿语栈、没有 webfont 要等）。CDP 的 Page.captureScreenshot
    # 不做这件事，且 captureBeyondViewport 等价于 full_page。
    session = page.context.new_cdp_session(page)
    try:
        result = session.send("Page.captureScreenshot", {
            "format": "png",
            "captureBeyondViewport": bool(fullpage),
        })
    finally:
        session.detach()
    shot.write_bytes(base64.b64decode(result["data"]))


def run(playwright, base: str, paths, widths, fullpage: bool, outdir: Path,
        themes=THEMES):
    browser = playwright.chromium.launch(channel="msedge")
    results = []

    for p in paths:
        url = base + p
        entry = {"path": p, "url": url, "shots": {}, "data": {}}
        for mode in JS_MODES:
            # 无 JS 时主题注入无效（脚本不执行），只能采默认深色。
            active_themes = tuple(themes) if mode == "js" else NOJS_THEMES
            entry["shots"][mode] = {t: {} for t in active_themes}
            entry["data"][mode] = {t: {} for t in active_themes}
            for theme in active_themes:
                for label, w, h, mobile in VIEWPORTS:
                    if widths and w not in widths:
                        continue
                    ctx = browser.new_context(
                        viewport={"width": w, "height": h},
                        device_scale_factor=2 if mobile else 1,
                        is_mobile=mobile,
                        has_touch=mobile,
                        java_script_enabled=(mode == "js"),
                    )
                    # P3-2：主题必须在首个字节解析前就位（见 THEME_INIT_JS 注释）。
                    # 无 JS 轮不注入：脚本本来就不会跑。
                    if mode == "js":
                        ctx.add_init_script(THEME_INIT_JS % (THEME_STORAGE_KEY, theme))
                    page = ctx.new_page()
                    try:
                        # domcontentloaded 比 load 快得多：只等 HTML 解析 + 同步脚本，
                        # 不等所有图片/iframe/web 字体。配合 wait_for_timeout 给静态资源
                        # 留时间渲染，足够拿到真实 layout。
                        resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1200)  # 等轮播/字体/懒加载稳定
                        probe = page.evaluate(
                            SCAN_JS.replace("__TARGET_VW__", str(w))
                        )
                        probe["themeRequested"] = theme
                        probe["jsMode"] = mode
                        probe["httpStatus"] = resp.status if resp is not None else None
                        shot = outdir / "shots" / f"{_slug(p)}__{mode}__{theme}__{label}.png"
                        _capture(page, shot, fullpage, via_cdp=(mode != "js"))
                        entry["shots"][mode][theme][label] = shot.relative_to(outdir).as_posix()
                        entry["data"][mode][theme][label] = probe
                    except Exception as e:  # noqa: BLE001
                        entry["data"][mode][theme][label] = {
                            "error": str(e)[:300], "themeRequested": theme,
                            "jsMode": mode,
                        }
                    finally:
                        ctx.close()
        results.append(entry)
    browser.close()
    return results


# --------------------------------------------------------------------------
# HTML 报告
# --------------------------------------------------------------------------
CSS = """
:root{--bg:#0f1219;--card:#171b26;--line:#2a3040;--ink:#e8ecf5;--mute:#98a2b8;
--ok:#3ddc97;--warn:#ffb454;--bad:#ff6b6b;--accent:#5b9cff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.6 -apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;padding:28px}
h1{font-size:22px;margin:0 0 4px}
h2{font-size:17px;margin:0 0 14px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.sub{color:var(--mute);font-size:13px;margin-bottom:24px}
.page{background:var(--card);border:1px solid var(--line);border-radius:14px;
padding:20px;margin-bottom:22px}
.page-head{display:flex;align-items:baseline;gap:12px;margin-bottom:16px}
.path{font-family:ui-monospace,Consolas,monospace;font-size:15px;color:var(--accent)}
.badge{font-size:11px;padding:2px 9px;border-radius:20px;font-weight:600}
.b-ok{background:rgba(61,220,151,.15);color:var(--ok)}
.b-bad{background:rgba(255,107,107,.15);color:var(--bad)}
.th{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:18px 0 10px;
padding-top:14px;border-top:1px dashed var(--line)}
.th-name{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;
padding:2px 10px;border-radius:20px;background:rgba(91,156,255,.14);color:var(--accent)}
.th-swatch{display:inline-block;width:13px;height:13px;border-radius:3px;
border:1px solid var(--line);vertical-align:middle}
.th-evi{color:var(--mute);font-family:ui-monospace,Consolas,monospace;font-size:11.5px}
.th-evi b{color:var(--ink)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.vp{background:#0b0e14;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.vp-head{display:flex;justify-content:space-between;align-items:center;
padding:8px 12px;border-bottom:1px solid var(--line);font-size:12px}
.vp-name{font-weight:600;letter-spacing:.04em;text-transform:uppercase}
.vp-dim{color:var(--mute);font-family:ui-monospace,Consolas,monospace}
.vp img{display:block;width:100%;height:auto;background:#fff}
.ov{margin-top:12px;font-size:12.5px}
.ov-title{color:var(--mute);margin-bottom:6px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em}
td.num{font-family:ui-monospace,Consolas,monospace;text-align:right}
.sel{font-family:ui-monospace,Consolas,monospace;font-size:11.5px;color:var(--warn);
word-break:break-all}
.err{background:rgba(255,107,107,.1);color:var(--bad);padding:10px;border-radius:8px;font-size:12.5px}
.note{background:rgba(91,156,255,.1);border-left:3px solid var(--accent);
padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:22px;font-size:13px;color:#cfd8ea}
.kv{display:flex;gap:18px;flex-wrap:wrap;margin-top:10px;font-size:12px;color:var(--mute)}
.kv b{color:var(--ink);font-family:ui-monospace,Consolas,monospace}
"""


def _shot_grid(r, mode, theme, order) -> str:
    """档位截图并排。shots 是 mode → theme → label 三级键（P4 起）。"""
    shots = (r["shots"].get(mode) or {}).get(theme) or {}
    out = ["<div class='grid'>"]
    for lbl in order:
        if lbl not in shots:
            continue
        w = h = ""
        for L, W, H, _ in VIEWPORTS:
            if L == lbl:
                w, h = W, H
        dims = VIEWPORT_LABELS.get(lbl, lbl)
        out.append(
            f"<div class='vp'><div class='vp-head'>"
            f"<span class='vp-name'>{dims}</span>"
            f"<span class='vp-dim'>{w}×{h}</span></div>"
            f"<a href='{shots[lbl]}' target='_blank'>"
            f"<img src='{shots[lbl]}' loading='lazy'></a></div>"
        )
    out.append("</div>")
    return "".join(out)


def _overflow_table(block, order) -> str:
    """单个主题的横向溢出元素表。"""
    rows = []
    for lbl in order:
        d = block.get(lbl)
        if not d:
            continue
        if "error" in d:
            rows.append(f"<tr><td colspan='5'><div class='err'>"
                        f"[{lbl}] {d['error']}</div></td></tr>")
            continue
        for it in d.get("overflow", []):
            rows.append(
                f"<tr><td>{lbl}</td>"
                f"<td class='sel'>{it['sel']}</td>"
                f"<td class='num'>{it['scrollWidth']}</td>"
                f"<td class='num'>{it['clientWidth']}</td>"
                f"<td class='num' style='color:var(--bad)'>+{it['over']}</td></tr>"
            )
    if not rows:
        return ("<div class='ov'><div class='ov-title'>"
                "横向溢出元素：无 ✔</div></div>")
    return ("<div class='ov'><div class='ov-title'>横向溢出元素（超出量降序）</div>"
            "<table><thead><tr><th>视口</th><th>元素</th>"
            "<th style='text-align:right'>内容宽</th>"
            "<th style='text-align:right'>可见宽</th>"
            "<th style='text-align:right'>超出</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>")


def _measure_html(block, order) -> str:
    """单个主题的关键测量值（只列本次真的跑过的视口）。"""
    kv = []
    for lbl in order:
        d = block.get(lbl)
        if not d or "error" in d:
            continue
        kv.append(f"<span>{lbl}: docScroll=<b>{d.get('docScrollWidth')}</b> "
                  f"innerWidth=<b>{d.get('innerWidth')}</b> "
                  f"基准=<b>{d.get('targetVW')}</b></span>")
    return f"<div class='kv'>{''.join(kv)}</div>" if kv else ""


def _theme_html(r, mode, theme, order) -> str:
    """一个页面 × 一轮脚本 × 一个主题：生效证据 + 档位截图 + 溢出表 + 测量值。"""
    block = (r["data"].get(mode) or {}).get(theme) or {}
    ok = [block[lbl] for lbl in order if lbl in block and "error" not in block[lbl]]
    label = f"{THEME_LABELS[theme]} · {JS_MODE_LABELS[mode]}"
    parts = []
    if not ok:
        parts.append(f"<div class='th'><span class='th-name'>{label}</span>"
                     "<span class='err'>该组合所有视口都失败，见下表</span></div>")
    else:
        sample = ok[0]
        warn = "" if sample.get("theme") == theme else " ✘ 主题未生效（截图可能仍是默认主题）"
        parts.append(
            f"<div class='th'><span class='th-name'>{label}</span>"
            f"<span class='th-swatch' style='background:{sample.get('bodyBg')}'></span>"
            f"<span class='th-evi'>data-theme=<b>{sample.get('theme')}</b>{warn}"
            f" &nbsp; body-bg=<b>{sample.get('bodyBg')}</b>"
            f" &nbsp; HTTP=<b>{sample.get('httpStatus')}</b>"
            f" &nbsp; 视口数=<b>{len(ok)}/{len(order)}</b></span></div>"
        )
    parts.append(_shot_grid(r, mode, theme, order))
    parts.append(_overflow_table(block, order))
    parts.append(_measure_html(block, order))
    return "".join(parts)


def render(results, outdir: Path, generated: str) -> Path:
    order = [v[0] for v in VIEWPORTS]
    parts = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>响应式可视化评审 {generated}</title><style>{CSS}</style></head><body>",
        "<h1>响应式可视化评审报告</h1>",
        f"<div class='sub'>生成时间 {generated} &nbsp;·&nbsp; "
        "每个页面 × 脚本两轮（JS 开 / JS 关）× 深/浅主题 × 六档视口（390 手机 / "
        "768 平板 / 1024 导航收汉堡 / 1025 全量导航 / 1200 三列网格 / 1280 桌面）"
        "真实渲染截图 + 横向溢出扫描；路径含 /ar/（RTL）、/fr/、/ru/ 语种前缀</div>",
        "<div class='note'><b>怎么读这份报告：</b>每个页面下先按脚本分成两块"
        "（JS 开启 / JS 关闭），每块再按主题分（深色 / 浅色），每块六张截图并排。"
        "手机档应能看到完整内容、不应出现需要左右拖动才能看全的区块。"
        "1024 与 1025 是导航切换点两侧（只差 1px）：前者应看到汉堡、后者应是全量导航，"
        "两档的差异就是导航断点的回归证据。"
        "<b>JS 关闭那一轮是渐进增强契约的证据</b>：无 JS 时所有内容仍须可见可点"
        "（隐藏只能由 <code>html.js</code> 门控），该轮只采默认深色，因为没有脚本就"
        "无法注入浅色主题。每块标题右侧的 "
        "<code>data-theme</code> / <code>body-bg</code> / <code>HTTP</code> "
        "是「这一块确实是这个主题、这个页面确实是 200」的证据 —— "
        "若深浅两块的 <code>body-bg</code> 完全相同，说明主题没切过去，截图不可信。"
        "下方表格列出 <b>横向溢出元素</b>（元素内容宽度 &gt; 可见宽度，"
        "且自身不是合法的横向滚动容器）——这些就是手机上「只能看到一小部分」的元凶。"
        "已排除 <code>overflow-x:auto/scroll</code> 的表格容器（那是刻意允许横向滚动的）。</div>",
    ]

    for r in results:
        worst_all = 0
        for by_theme in r["data"].values():
            for block in by_theme.values():
                for lbl in order:
                    d = block.get(lbl) or {}
                    worst_all = max(worst_all, int(d.get("pageOverflow") or 0))
        cls = "b-ok" if worst_all <= 1 else "b-bad"
        txt = "无页面级溢出" if worst_all <= 1 else f"页面级溢出 {worst_all}px"
        parts.append(f"<div class='page'><div class='page-head'>"
                     f"<span class='path'>{r['path']}</span>"
                     f"<span class='badge {cls}'>{txt}</span></div>")

        # 每轮脚本 × 每个主题一块：截图并排 + 溢出表 + 测量值
        for mode in r["data"]:
            for theme in r["data"][mode]:
                parts.append(_theme_html(r, mode, theme, order))

        parts.append("</div>")

    parts.append("</body></html>")
    out = outdir / "index.html"
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", nargs="*", default=DEFAULT_PATHS,
                    help="要评审的路径（默认覆盖每一种页面模板）")
    ap.add_argument("--widths", nargs="*", type=int, default=None,
                    help="只跑指定宽度，如 --widths 390 768")
    ap.add_argument("--themes", nargs="*", default=list(THEMES), choices=list(THEMES),
                    help="只跑指定主题，如 --themes light（默认深色+浅色）")
    ap.add_argument("--no-fullpage", action="store_true",
                    help="只截首屏（默认整页长截图）")
    ap.add_argument("--out", default=str(ROOT / ".workbuddy" / "preview"))
    args = ap.parse_args()

    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    outdir = Path(args.out) / f"review_{ts}"
    outdir.mkdir(parents=True, exist_ok=True)

    port = _free_port()
    srv = start_server(port)
    base = f"http://127.0.0.1:{port}"
    print(f"[server] {base}")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            results = run(pw, base, args.paths, set(args.widths or []),
                          not args.no_fullpage, outdir, tuple(args.themes))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:  # noqa: BLE001
            srv.kill()

    report = render(results, outdir, dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(f"[report] {report}")

    # 摘要 + 问题汇总。评审脚本最容易骗人的方式就是"静默失败"：
    # 404 也照样截图、主题没生效就是两张一模一样的图。所以这里把
    # HTTP 状态 / 实际 data-theme / 页面背景色都打出来，并对任何异常返回非零码。
    problems = []
    shots_total = 0
    for r in results:
        for mode, by_theme in r["data"].items():
            for theme, block in by_theme.items():
                for lbl, d in block.items():
                    shots_total += 1
                    where = f"{r['path']} [{mode}/{theme}/{lbl}]"
                    if not d or "error" in d:
                        print(f"  {where:52s} ERROR {(d or {}).get('error', 'no data')[:140]}")
                        problems.append(f"{where} 渲染失败")
                        continue
                    print(f"  {where:52s} HTTP={d.get('httpStatus')} "
                          f"theme={d.get('theme')} bg={d.get('bodyBg')} "
                          f"docScroll={d.get('docScrollWidth')} 基准={d.get('targetVW')} "
                          f"溢出={d.get('pageOverflow')} 元素数={len(d.get('overflow', []))}")
                    if d.get("httpStatus") != 200:
                        problems.append(f"{where} HTTP {d.get('httpStatus')}")
                    if d.get("theme") != theme:
                        problems.append(f"{where} 主题未生效 data-theme={d.get('theme')}")

    if problems:
        print(f"\n[FAIL] {len(problems)} 个问题：")
        for p in problems[:40]:
            print(f"  - {p}")
        print("[tips] 页面非 200 → 检查 URL 与视图（语言前缀路径要用对应语种解析）；"
              "主题未生效 → 确认 base.html 仍从 localStorage['theme'] 读取主题；"
              "JS 关闭轮只采深色，浅色无从注入")
        return 1
    print(f"\n[OK] {len(results)} 个页面 × {len(JS_MODES)} 轮脚本 = {shots_total} 张截图，"
          "全部 HTTP 200 且主题已生效")
    return 0


if __name__ == "__main__":
    sys.exit(main())
