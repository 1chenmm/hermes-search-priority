#!/usr/bin/env python3
"""微博抓取脚本 — 通过 Camofox REST API 渲染 weibo.com 页面抓取内容。

不需要登录Cookie即可抓取：
- 热搜榜单（右侧边栏 .wbpro-side-card7）
- 热门信息流（中间 .wbpro-scroller-item）

需要登录Cookie才能：
- 搜索特定关键词
- 查看用户时间线
- 查看评论/转发

模式与 Twitter Camofox 方案一致：
  创建Tab → (可选注入Cookie) → 导航 → 滚动提取 → 关闭Tab
"""
import urllib.request
import urllib.error
import urllib.parse
import json
import time
import sys
import os

CAMOFOX_URL = "http://127.0.0.1:9377"
WEIBO_COOKIE_FILE = os.environ.get(
    "WEIBO_COOKIE_FILE",
    "/root/.agent-browser/weibo_state.json"
)


def _cam_alive():
    """检查 Camofox 服务是否存活"""
    try:
        urllib.request.urlopen(f"{CAMOFOX_URL}/tabs", timeout=3)
    except urllib.error.HTTPError:
        pass  # 404/405 都说明服务活着
    except Exception:
        return False
    return True


def _post(path, payload, timeout=60):
    req = urllib.request.Request(
        f"{CAMOFOX_URL}{path}",
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def _post_raw(path, payload, timeout=60):
    """POST 但不解析 JSON（导航可能超时但实际渲染成功）"""
    req = urllib.request.Request(
        f"{CAMOFOX_URL}{path}",
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception:
        return {}


def _delete(path):
    req = urllib.request.Request(f"{CAMOFOX_URL}{path}", method='DELETE')
    try:
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def _eval_js(tab_id, script, timeout_ms=15000):
    """在页面中执行 JavaScript 并返回结果"""
    req = urllib.request.Request(
        f"{CAMOFOX_URL}/tabs/{tab_id}/eval",
        data=json.dumps({"script": script, "timeoutMs": timeout_ms}).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=20).read())
        if data.get("ok"):
            return data.get("result", [])
        return []
    except Exception:
        return []


# ── 提取函数 ──

HOT_SEARCH_JS = r"""(() => {
    // 微博热搜有两种DOM结构：
    // 1. 未登录: .wbpro-side-card7 > .wbpro-side-panel > a (右侧边栏，最多10条)
    // 2. 已登录: span[class*=ranknum] 在中间内容区（完整50条）
    
    const out = [];
    
    // ── 方式1: 未登录的右侧边栏 ──
    const card = document.querySelector(".wbpro-side-card7");
    if (card) {
        const panels = card.querySelectorAll(".wbpro-side-panel");
        for (const panel of panels) {
            const a = panel.querySelector("a[href*='s.weibo.com']");
            if (!a) continue;
            const href = a.href;
            const txt = (a.innerText || "").trim();
            const parts = txt.split("\n").map(s => s.trim()).filter(s => s);
            let rank = "", topic = "", hot = "", tag = "";
            if (parts.length >= 1 && /^\d+$/.test(parts[0])) {
                rank = parts[0];
                const last = parts[parts.length - 1];
                if (/^\d+$/.test(last)) {
                    hot = last;
                    topic = parts.slice(1, -1).join(" ").trim();
                } else if (last.includes("登顶") || last.includes("霸榜")) {
                    tag = last;
                    topic = parts.slice(1, -1).join(" ").trim();
                } else {
                    tag = last;
                    topic = parts.slice(1, -1).join(" ").trim();
                }
            } else {
                topic = parts.join(" ").trim();
                tag = "广告";
            }
            let search_q = "";
            try { search_q = new URL(href).searchParams.get("q") || ""; } catch(e) {}
            out.push({rank, topic, hot, tag, search_q, href, source: "sidebar"});
        }
    }
    
    // ── 方式2: 已登录的中间内容区 ──
    // 结构: span._ranknum > div._rank1 > div._titout(含a) > div.woo-box-item(含热度值) > div.woo-box > div._item
    // 需要向上找到 _titout（含a标签），然后再上一层 woo-box-item-flex 才有热度值
    const rankNums = document.querySelectorAll("span[class*=ranknum]");
    if (rankNums.length > 0) {
        const seen = new Set();
        for (const rn of rankNums) {
            // 向上遍历找到含有 a[href] 的祖先元素
            let titout = null;
            let el = rn.parentElement;
            for (let i = 0; i < 5 && el; i++) {
                const a = el.querySelector("a[href]");
                if (a && a.href.indexOf("s.weibo.com") >= 0) { titout = el; break; }
                el = el.parentElement;
            }
            if (!titout) continue;
            // 再上一层取热度值
            let container = titout.parentElement || titout;
            const a = container.querySelector("a[href]");
            if (!a || a.href.indexOf("s.weibo.com") < 0) continue;
            const href = a.href;
            if (seen.has(href)) continue;
            seen.add(href);
            // 用容器的完整文本（含排名+话题+热度+标记）
            const txt = (container.innerText || "").trim();
            const parts = txt.split("\n").map(s => s.trim()).filter(s => s);
            let rank = "", topic = "", hot = "", tag = "";
            const tagWords = ["热", "新", "火热", "沸", "爆"];
            if (parts.length >= 1 && /^\d+$/.test(parts[0])) {
                rank = parts[0];
            }
            // 从后往前找热度值
            for (let i = parts.length - 1; i >= 1; i--) {
                if (/^\d+$/.test(parts[i])) { hot = parts[i]; break; }
            }
            // 找标记词
            for (const w of tagWords) {
                if (parts.includes(w)) { tag = w; break; }
            }
            // 话题名 = 去掉排名、热度值、标记词
            topic = parts.slice(1).filter(p => !/^\d+$/.test(p) && !tagWords.includes(p)).join(" ").trim();
            if (!topic && parts.length >= 2) topic = parts[1];
            let search_q = "";
            try { search_q = new URL(href).searchParams.get("q") || ""; } catch(e) {}
            out.push({rank, topic, hot, tag, search_q, href, source: "feed"});
        }
    }
    
    return out;
})()"""

FEED_JS = r"""(() => {
    const items = document.querySelectorAll(".wbpro-scroller-item");
    const out = [];
    for (const item of items) {
        const txt = (item.innerText || "").trim();
        if (!txt || txt.length < 10) continue;
        // 提取链接
        const links = [];
        for (const a of item.querySelectorAll("a[href]")) {
            const h = a.href;
            const t = (a.innerText || "").trim();
            if (h && t) links.push({href: h, text: t.slice(0, 80)});
        }
        // 提取图片
        const imgs = [];
        for (const img of item.querySelectorAll("img[src]")) {
            const alt = (img.getAttribute("alt") || "").slice(0, 50);
            imgs.push({alt});
        }
        out.push({
            text: txt.slice(0, 500),
            links: links.slice(0, 8),
            imgs: imgs.slice(0, 4)
        });
    }
    return out;
})()"""

SEARCH_RESULT_JS = r"""(() => {
    // 微博搜索结果页的卡片选择器
    const cards = document.querySelectorAll(".card-wrap, [class*=card-wrap], .card[mid]");
    if (cards.length === 0) {
        // 备用：尝试通用结构
        const alt = document.querySelectorAll(".feed[data-mid], div[mid]");
        if (alt.length === 0) return [];
    }
    const out = [];
    for (const card of cards) {
        const txt = (card.innerText || "").trim();
        if (!txt || txt.length < 10) continue;
        const links = [];
        for (const a of card.querySelectorAll("a[href]")) {
            const h = a.href;
            const t = (a.innerText || "").trim();
            if (h && t) links.push({href: h, text: t.slice(0, 80)});
        }
        out.push({text: txt.slice(0, 500), links: links.slice(0, 8)});
    }
    return out;
})()"""


def _load_cookies():
    """加载微博 Cookie（如果存在）"""
    if not os.path.exists(WEIBO_COOKIE_FILE):
        return None
    with open(WEIBO_COOKIE_FILE) as f:
        cookie_data = json.load(f)
    cookies = []
    for c in cookie_data.get('cookies', []):
        domain = c.get('domain', '')
        if '.weibo.com' in domain or 'weibo.com' in domain or '.sina.com' in domain:
            cookies.append({
                "name": c["name"], "value": c["value"], "domain": domain,
                "path": c.get("path", "/"), "secure": c.get("secure", True),
                "httpOnly": c.get("httpOnly", False), "sameSite": c.get("sameSite", "Lax"),
                "expiry": c.get("expires") or c.get("expiry")
            })
    return cookies if cookies else None


def search_weibo(query="", mode="hot", limit=30):
    """通过 Camofox 抓取微博内容。

    Args:
        query: 搜索关键词。为空时抓取热搜/热门信息流
        mode: hot=热搜榜+热门信息流, feed=仅热门信息流, search=搜索关键词
        limit: 最多提取条数

    Returns:
        dict with ok, source, results
    """
    if not _cam_alive():
        return {"ok": False, "source": "weibo",
                "error": "Camofox 服务未运行，请先 systemctl start camoufox-server"}

    # 创建 tab
    tab_info = _post('/tabs', {"url": "about:blank"})
    tab_id = tab_info.get('tabId', '')
    if not tab_id:
        return {"ok": False, "source": "weibo", "error": "Camofox 创建 tab 失败"}

    try:
        # 如果有 Cookie，注入
        cookies = _load_cookies()
        if cookies:
            _post('/cookies', {"cookies": cookies})

        results = {}

        # ── 模式1: 搜索关键词 ──
        if mode == "search" and query:
            search_url = f"https://s.weibo.com/weibo?q={urllib.parse.quote(query)}"
            _post_raw(f'/tabs/{tab_id}/navigate', {
                "url": search_url,
                "waitUntil": "domcontentloaded",
                "timeoutMs": 30000
            }, timeout=35)
            time.sleep(5)

            # 搜索结果需要登录才能看，检查是否被跳转登录页
            items = _eval_js(tab_id, SEARCH_RESULT_JS)
            if not items:
                # 可能需要登录
                body_text = _eval_js(tab_id, "document.body?.innerText?.slice(0,200) || ''")
                if body_text and ("登录" in str(body_text) or "扫码" in str(body_text)):
                    return {"ok": False, "source": "weibo",
                            "error": "搜索功能需要登录Cookie，请提供微博Cookie"}
                # 用 eval 直接提取搜索结果
                items = _eval_js(tab_id, r"""(() => {
                    const cards = document.querySelectorAll(".card-wrap");
                    const out = [];
                    for (const c of cards) {
                        const mid = c.getAttribute("mid") || "";
                        const txt = (c.innerText || "").trim();
                        if (!txt || txt.length < 10) continue;
                        const links = [];
                        for (const a of c.querySelectorAll("a[href]")) {
                            const h = a.href, t = (a.innerText||"").trim();
                            if (h && t) links.push({href: h, text: t.slice(0,80)});
                        }
                        out.push({text: txt.slice(0,500), mid, links: links.slice(0,8)});
                    }
                    return out;
                })()""")

            results["search"] = items[:limit]
            return {
                "ok": True,
                "source": "weibo-camofox",
                "mode": "search",
                "query": query,
                "count": len(items),
                "results": items[:limit]
            }

        # ── 模式2: 热搜榜 + 热门信息流 ──
        hot_url = "https://weibo.com/hot/search"
        _post_raw(f'/tabs/{tab_id}/navigate', {
            "url": hot_url,
            "waitUntil": "domcontentloaded",
            "timeoutMs": 30000
        }, timeout=35)
        time.sleep(4)

        # 提取热搜榜单
        hot_search = _eval_js(tab_id, HOT_SEARCH_JS)
        results["hot_search"] = hot_search[:50]

        # 提取热门信息流（滚动几次获取更多）
        all_feed = {}
        feed_order = []

        def do_feed_extract():
            items = _eval_js(tab_id, FEED_JS)
            new = 0
            for item in items:
                key = item.get('text', '')[:120]
                if key and key not in all_feed:
                    all_feed[key] = item
                    feed_order.append(key)
                    new += 1
            return len(items), new

        do_feed_extract()
        no_new = 0
        for i in range(15):
            if len(all_feed) >= limit:
                break
            if no_new >= 5:
                break
            try:
                _post(f'/tabs/{tab_id}/scroll', {"direction": "pageDown"}, timeout=5)
            except Exception:
                pass
            time.sleep(2)
            n, new = do_feed_extract()
            if new > 0:
                no_new = 0
            else:
                no_new += 1

        # 关键词过滤（如果有 query 且是 hot 模式）
        query_lower = query.lower() if query else ""
        feed_results = []
        for key in feed_order:
            item = all_feed[key]
            text = item.get('text', '')
            if not query_lower or query_lower in text.lower():
                feed_results.append(item)

        return {
            "ok": True,
            "source": "weibo-camofox",
            "mode": mode,
            "query": query or "(none, full timeline)",
            "hot_search": hot_search[:50],
            "hot_search_count": len(hot_search),
            "feed": feed_results[:limit],
            "feed_count": len(feed_results),
            "total_scraped_feed": len(all_feed)
        }

    finally:
        _delete(f'/tabs/{tab_id}')


# ── CLI 入口 ──

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="微博抓取 (Camofox)")
    parser.add_argument("mode", nargs="?", default="hot",
                        choices=["hot", "search", "feed"],
                        help="hot=热搜+信息流, search=搜索, feed=仅信息流")
    parser.add_argument("query", nargs="?", default="",
                        help="搜索关键词 (search模式) 或过滤词 (hot模式)")
    parser.add_argument("-n", "--limit", type=int, default=30,
                        help="最多提取条数")
    args = parser.parse_args()

    result = search_weibo(query=args.query, mode=args.mode, limit=args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
