#!/usr/bin/env python3
"""小红书抓取脚本 — 通过 Camofox REST API 渲染 xiaohongshu.com 页面抓取内容。

模式：
- explore: 推荐页笔记（不需Cookie也能用，有Cookie个性化）
- search: 关键词搜索（需要Cookie，需等~9秒+滚动触发加载）

机制与 Twitter/微博 Camofox 方案一致：
  创建Tab → (可选注入Cookie) → 导航 → 等待渲染+滚动 → 提取 → 关闭Tab
"""
import urllib.request
import urllib.error
import urllib.parse
import json
import time
import os

CAMOFOX_URL = "http://127.0.0.1:9377"
XHS_COOKIE_FILE = os.environ.get(
    "XHS_COOKIE_FILE",
    "/root/.agent-browser/xiaohongshu_state.json"
)


def _cam_alive():
    try:
        urllib.request.urlopen(f"{CAMOFOX_URL}/tabs", timeout=3)
    except urllib.error.HTTPError:
        pass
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

NOTE_ITEM_JS = r"""(() => {
    const items = document.querySelectorAll('.note-item, section.note');
    const out = [];
    for (const item of items) {
        const txt = (item.innerText || '').trim();
        if (!txt || txt.length < 5) continue;
        const a = item.querySelector('a[href]');
        const href = a ? a.href : '';
        // 解析: 标题\n作者\n日期\n点赞数
        const parts = txt.split('\n').map(s => s.trim()).filter(s => s);
        let title = '', author = '', date = '', likes = '';
        // 最后一个纯数字是点赞数
        if (parts.length >= 1 && /^\d+$/.test(parts[parts.length-1])) {
            likes = parts[parts.length-1];
        }
        // 日期格式: 05-29 或 2025-04-11 或 今天/昨天
        const dateIdx = parts.findIndex(p => /\d{2}-\d{2}|^\d{4}-\d{2}|今天|昨天/.test(p));
        if (dateIdx >= 0) {
            date = parts[dateIdx];
            if (dateIdx === 2 && parts.length >= 3) {
                title = parts[0] || '';
                author = parts[1] || '';
            } else if (dateIdx === 1) {
                title = parts[0] || '';
                author = parts[dateIdx-1] || '';
            }
        } else {
            title = parts[0] || '';
            if (parts.length >= 2) author = parts[1] || '';
        }
        out.push({
            title: title,
            author: author,
            date: date,
            likes: likes,
            fullText: txt.slice(0, 200),
            href: href
        });
    }
    return out;
})()"""


def _load_cookies():
    if not os.path.exists(XHS_COOKIE_FILE):
        return None
    with open(XHS_COOKIE_FILE) as f:
        cookie_data = json.load(f)
    cookies = []
    for c in cookie_data.get('cookies', []):
        domain = c.get('domain', '')
        if 'xiaohongshu.com' in domain:
            sameSite = c.get("sameSite")
            if sameSite == "no_restriction":
                sameSite = "None"
            elif not sameSite:
                sameSite = "Lax"
            cookies.append({
                "name": c["name"], "value": c["value"], "domain": domain,
                "path": c.get("path", "/"), "secure": c.get("secure", True),
                "httpOnly": c.get("httpOnly", False), "sameSite": sameSite,
                "expiry": c.get("expires") or c.get("expiry")
            })
    return cookies if cookies else None


def search_xiaohongshu(query="", mode="search", limit=20):
    """通过 Camofox 抓取小红书内容。

    Args:
        query: 搜索关键词（search模式必填，explore模式可留空或做过滤）
        mode: search=关键词搜索, explore=推荐页
        limit: 最多提取条数

    Returns:
        dict with ok, source, results
    """
    if not _cam_alive():
        return {"ok": False, "source": "xiaohongshu",
                "error": "Camofox 服务未运行，请先 systemctl start camoufox-server"}

    tab_info = _post('/tabs', {"url": "about:blank"})
    tab_id = tab_info.get('tabId', '')
    if not tab_id:
        return {"ok": False, "source": "xiaohongshu", "error": "Camofox 创建 tab 失败"}

    try:
        # 注入 Cookie
        cookies = _load_cookies()
        if cookies:
            _post('/cookies', {"cookies": cookies})

        if mode == "search" and query:
            # 搜索模式：先访问explore激活session，再导航到搜索页
            _post_raw(f'/tabs/{tab_id}/navigate', {
                "url": "https://www.xiaohongshu.com/explore",
                "waitUntil": "networkidle", "timeoutMs": 30000
            }, timeout=35)
            time.sleep(3)

            search_url = f"https://www.xiaohongshu.com/search_result?keyword={urllib.parse.quote(query)}&source=web_explore_feed"
            _post_raw(f'/tabs/{tab_id}/navigate', {
                "url": search_url,
                "waitUntil": "domcontentloaded", "timeoutMs": 30000
            }, timeout=35)

            # 小红书搜索需要滚动触发加载，每3秒滚动一次检查
            all_notes = []
            seen_hrefs = set()
            for i in range(15):  # 最多等45秒
                time.sleep(3)
                try:
                    _post(f'/tabs/{tab_id}/scroll', {"direction": "down"}, timeout=5)
                except Exception:
                    pass
                items = _eval_js(tab_id, NOTE_ITEM_JS)
                for item in items:
                    h = item.get('href', '')
                    key = h or item.get('title', '')[:50]
                    if key and key not in seen_hrefs:
                        seen_hrefs.add(key)
                        all_notes.append(item)
                if len(all_notes) >= limit:
                    break
                if len(items) > 0 and i >= 3 and len(all_notes) == len(items):
                    # 连续两轮没新增就停
                    break

            return {
                "ok": True,
                "source": "xiaohongshu-camofox",
                "mode": "search",
                "query": query,
                "count": len(all_notes),
                "results": all_notes[:limit]
            }

        else:
            # explore 模式：推荐页
            _post_raw(f'/tabs/{tab_id}/navigate', {
                "url": "https://www.xiaohongshu.com/explore",
                "waitUntil": "networkidle", "timeoutMs": 30000
            }, timeout=35)
            time.sleep(5)

            all_notes = []
            seen_hrefs = set()

            def do_extract():
                items = _eval_js(tab_id, NOTE_ITEM_JS)
                new = 0
                for item in items:
                    h = item.get('href', '')
                    key = h or item.get('title', '')[:50]
                    if key and key not in seen_hrefs:
                        seen_hrefs.add(key)
                        all_notes.append(item)
                        new += 1
                return len(items), new

            do_extract()
            no_new = 0
            for i in range(10):
                if len(all_notes) >= limit:
                    break
                if no_new >= 4:
                    break
                try:
                    _post(f'/tabs/{tab_id}/scroll', {"direction": "pageDown"}, timeout=5)
                except Exception:
                    pass
                time.sleep(2)
                n, new = do_extract()
                if new > 0:
                    no_new = 0
                else:
                    no_new += 1

            # 关键词过滤（explore模式下）
            query_lower = query.lower() if query else ""
            if query_lower:
                all_notes = [n for n in all_notes
                             if query_lower in (n.get('title', '') + n.get('author', '')).lower()]

            return {
                "ok": True,
                "source": "xiaohongshu-camofox",
                "mode": "explore",
                "query": query or "(none, full explore feed)",
                "count": len(all_notes),
                "results": all_notes[:limit]
            }

    finally:
        _delete(f'/tabs/{tab_id}')


# ── CLI 入口 ──

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="小红书抓取 (Camofox)")
    parser.add_argument("mode", nargs="?", default="search",
                        choices=["search", "explore"],
                        help="search=关键词搜索, explore=推荐页")
    parser.add_argument("query", nargs="?", default="",
                        help="搜索关键词 (search模式必填) 或过滤词 (explore模式)")
    parser.add_argument("-n", "--limit", type=int, default=20,
                        help="最多提取条数")
    args = parser.parse_args()

    result = search_xiaohongshu(query=args.query, mode=args.mode, limit=args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
