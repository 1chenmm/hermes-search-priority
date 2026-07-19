#!/usr/bin/env python3
"""
Agent Reach 搜索集成脚本 — 统一调用 agent-reach 各渠道
用于 search-priority 多引擎并行搜索

用法:
  python3 agent_reach_search.py twitter <查询> [数量]
  python3 agent_reach_search.py youtube <查询> [数量]
  python3 agent_reach_search.py bilibili <查询> [数量]
  python3 agent_reach_search.py github <查询> [数量]
  python3 agent_reach_search.py web <URL>
  python3 agent_reach_search.py v2ex
  python3 agent_reach_search.py rss <feed_url> [数量]
  python3 agent_reach_search.py douyin <查询> [数量]
  python3 agent_reach_search.py exa <查询> [数量]
  python3 agent_reach_search.py weibo [hot|search|feed] [查询/过滤词] [数量]
"""

import sys, json, subprocess, os, re

AGENT_REACH_VENV = os.path.expanduser('~/.agent-reach-venv')
DOUYIN_SCRIPT = os.path.expanduser('~/DouYin_Spider/douyin_cli.py')


def _load_twitter_creds():
    """Load Twitter auth_token + ct0 from env or agent-reach config.yaml."""
    at = os.environ.get('TWITTER_AUTH_TOKEN', '')
    ct = os.environ.get('TWITTER_CT0', '')
    if len(at) == 40 and len(ct) == 160:
        return at, ct
    cfg_path = os.path.expanduser('~/.agent-reach/config.yaml')
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            c = f.read()
        m_at = re.search(r'twitter_auth_token:\s*(.+)', c)
        m_ct = re.search(r'twitter_ct0:\s*(.+)', c)
        if m_at:
            at = m_at.group(1).strip().strip("'").strip('"')
        if m_ct:
            ct = m_ct.group(1).strip().strip("'").strip('"')
    return at, ct

def run(cmd, env=None, timeout=30):
    cmd_env = os.environ.copy()
    if env:
        cmd_env.update(env)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=cmd_env)
        return r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        return "", "TIMEOUT", -1
    except FileNotFoundError:
        return "", "COMMAND_NOT_FOUND", -2


TWITTER_COOKIE_FILE = os.path.expanduser('~/.agent-browser/twitter_state.json')


def _twitter_extract_articles(url, tab_id):
    """用 /content 端点提取当前视窗内 article 文本"""
    import urllib.request, json as _json
    api_url = "http://127.0.0.1:9377/tabs/{}/content?selector=article".format(tab_id)
    try:
        r = urllib.request.urlopen(api_url, timeout=10)
        data = _json.loads(r.read())
        items = []
        for item in data.get('results', []):
            text = item.get('text', '').strip()
            if not text:
                continue
            hrefs = item.get('hrefs', [])
            tweet_link = ''
            for h in hrefs:
                href = h.get('href', '') if isinstance(h, dict) else str(h)
                if '/status/' in href:
                    tweet_link = href
                    break
            items.append({'text': text, 'tweetLink': tweet_link})
        return items
    except Exception:
        return []


def search_twitter(query, limit=30):
    """通过 Camofox REST API 浏览 X.com 时间线，抓取推文后本地关键词过滤。

    方式：注入 Cookie → 导航 x.com/home → 小步滚动 + 高频提取 → 本地过滤关键词
    单次上限约 30-50 条（X.com 虚拟列表限制）。
    """
    import urllib.request, json as _json, time as _time

    CAMOFOX_URL = "http://127.0.0.1:9377"

    # 1. 检查 Camofox 服务
    try:
        r = urllib.request.urlopen(f"{CAMOFOX_URL}/tabs", timeout=3)
        # /tabs 返回列表说明服务活着
    except urllib.error.HTTPError:
        pass  # 404/405 也说明服务活着
    except Exception:
        return {"ok": False, "source": "twitter",
                "error": "Camofox 服务未运行，请先 systemctl start camoufox-server"}

    # 2. 加载 Cookie
    if not os.path.exists(TWITTER_COOKIE_FILE):
        return {"ok": False, "source": "twitter",
                "error": "Cookie 文件不存在: " + TWITTER_COOKIE_FILE}
    with open(TWITTER_COOKIE_FILE) as f:
        cookie_data = _json.load(f)
    cookies = []
    for c in cookie_data.get('cookies', []):
        if '.x.com' in c.get('domain', '') or 'x.com' in c.get('domain', ''):
            cookies.append({
                "name": c["name"], "value": c["value"], "domain": c["domain"],
                "path": c.get("path", "/"), "secure": c.get("secure", True),
                "httpOnly": c.get("httpOnly", False), "sameSite": c.get("sameSite", "Lax"),
                "expiry": c.get("expires")
            })
    if not cookies:
        return {"ok": False, "source": "twitter", "error": "Cookie 文件中无 X.com cookie"}

    def _post(path, payload, timeout=60):
        req = urllib.request.Request(
            f"{CAMOFOX_URL}{path}",
            data=_json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        return _json.loads(urllib.request.urlopen(req, timeout=timeout).read())

    def _post_raw(path, payload, timeout=60):
        """POST 但不解析 JSON（导航可能超时但实际渲染成功）"""
        req = urllib.request.Request(
            f"{CAMOFOX_URL}{path}",
            data=_json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        try:
            return _json.loads(urllib.request.urlopen(req, timeout=timeout).read())
        except Exception:
            return {}  # 超时也算成功，继续提取

    def _delete(path):
        req = urllib.request.Request(f"{CAMOFOX_URL}{path}", method='DELETE')
        try:
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass

    # 3. 创建 tab + 注入 cookie
    tab_info = _post('/tabs', {"userId": "hermes", "url": "about:blank"})
    tab_id = tab_info.get('tabId', '')
    if not tab_id:
        return {"ok": False, "source": "twitter", "error": "Camofox 创建 tab 失败"}

    try:
        _post('/cookies', {"cookies": cookies})

        # 4. 导航到 X.com home（networkidle 超时也能渲染成功）
        _post_raw(f'/tabs/{tab_id}/navigate', {
            "userId": "hermes", "url": "https://x.com/home",
            "waitUntil": "networkidle", "waitForSelector": "article",
            "timeoutMs": 60000
        }, timeout=75)
        _time.sleep(3)

        # 5. 小步滚动 + 高频提取
        all_tweets = {}
        tweet_order = []

        def do_extract():
            items = _twitter_extract_articles(f"{CAMOFOX_URL}", tab_id)
            new = 0
            for item in items:
                key = item.get('tweetLink') or item.get('text', '')[:120]
                if key not in all_tweets:
                    all_tweets[key] = item
                    tweet_order.append(key)
                    new += 1
            return len(items), new

        do_extract()

        no_new = 0
        for i in range(30):
            if len(all_tweets) >= limit:
                break
            if no_new >= 8:
                break
            # 用 /scroll 端点滚动
            try:
                _post(f'/tabs/{tab_id}/scroll', {"direction": "pageDown"}, timeout=5)
            except Exception:
                pass
            _time.sleep(2.5)
            n, new = do_extract()
            if new > 0:
                no_new = 0
            else:
                no_new += 1

        # 6. 关键词过滤（如果有 query）
        results = []
        query_lower = query.lower() if query else ""
        for key in tweet_order:
            t = all_tweets[key]
            text = t.get('text', '')
            if not query_lower or query_lower in text.lower():
                results.append({
                    'text': text[:500],
                    'link': t.get('tweetLink', '')
                })

        return {
            "ok": True,
            "source": "twitter-camofox",
            "total_scraped": len(all_tweets),
            "filtered": len(results),
            "query": query or "(none, full timeline)",
            "results": results
        }

    finally:
        _delete(f'/tabs/{tab_id}')


def search_youtube(query, limit=10):
    cmd = ['bash', '-c',
           '. {} && yt-dlp --flat-playlist --dump-json ytsearch{}:"{}" 2>/dev/null'.format(
               AGENT_REACH_VENV + '/bin/activate', limit, query)]
    stdout, stderr, rc = run(cmd, timeout=30)
    if rc == 0 and stdout.strip():
        results = []
        for line in stdout.strip().split('\n')[:limit]:
            try:
                item = json.loads(line)
                results.append({
                    'title': item.get('title', ''),
                    'url': 'https://youtube.com/watch?v={}'.format(item.get('id', '')),
                    'channel': item.get('channel', ''),
                    'duration': item.get('duration', 0),
                    'views': item.get('view_count', 0),
                })
            except json.JSONDecodeError:
                pass
        return {"ok": True, "source": "youtube", "count": len(results), "results": results}
    return {"ok": False, "source": "youtube", "error": (stderr or stdout or "no results")[:200]}


def search_bilibili(query, limit=20):
    cmd = ['bash', '-c', '. {} && bili search "{}" --type video -n {} --json 2>/dev/null'.format(
        AGENT_REACH_VENV + '/bin/activate', query, limit)]
    stdout, stderr, rc = run(cmd, timeout=20)
    if rc == 0:
        return {"ok": True, "source": "bilibili", "count": 0, "data": stdout[:20000]}
    return {"ok": False, "source": "bilibili", "error": (stderr or "bili-cli failed")[:200]}


def search_github(query, limit=20):
    stdout, stderr, rc = run(
        ['gh', 'search', 'repos', query, '--limit', str(limit),
         '--json', 'name,owner,description,url,stargazersCount'],
        timeout=20
    )
    if rc == 0:
        return {"ok": True, "source": "github", "count": 0, "data": stdout[:20000]}
    return {"ok": False, "source": "github", "error": stderr[:200]}


def search_v2ex(query="hot", limit=None):
    # v2ex v2 API 需 OAuth，旧匿名端点 /api/v2/topics/hot 已返回 404。
    # 改用 v1 公开 JSON 端点（无需鉴权）。
    stdout, stderr, rc = run(
        ['curl', '-s', 'https://www.v2ex.com/api/topics/hot.json',
         '-H', 'User-Agent: Mozilla/5.0 (compatible; agent-reach/1.0)'], timeout=10
    )
    if rc == 0 and stdout.strip().startswith('['):
        return {"ok": True, "source": "v2ex", "count": 0, "data": stdout[:65000]}
    return {"ok": False, "source": "v2ex",
            "error": (stderr or "empty/non-json response")[:200]}


def read_web(url, limit=None):
    reader_url = 'https://r.jina.ai/{}'.format(url)
    stdout, stderr, rc = run(
        ['curl', '-s', reader_url, '-H', 'User-Agent: agent-reach/1.0'], timeout=30
    )
    if rc == 0:
        return {"ok": True, "source": "jina-reader", "count": 0, "data": stdout[:20000]}
    return {"ok": False, "source": "jina-reader", "error": stderr[:200]}


def search_rss(feed_url, limit=10):
    """Read RSS/Atom feed via feedparser (from venv)."""
    venv_python = AGENT_REACH_VENV + '/bin/python3'
    if not os.path.exists(venv_python):
        return {"ok": False, "source": "rss", "error": "venv python3 not found"}
    code = ('import json,feedparser,sys;'
            'd=feedparser.parse(sys.argv[1]);'
            'entries=[{"title":e.get("title",""),"link":e.get("link",""),'
            '"summary":(e.get("summary","") or "")[:200]} '
            'for e in d.entries[:int(sys.argv[2])]];'
            'print(json.dumps(entries,ensure_ascii=False))')
    stdout, stderr, rc = run(
        [venv_python, '-c', code, feed_url, str(limit)],
        timeout=15
    )
    if rc == 0:
        return {"ok": True, "source": "rss", "count": 0, "data": stdout[:20000]}
    return {"ok": False, "source": "rss", "error": (stderr or stdout or "rss failed")[:200]}


def search_douyin(query, limit=20):
    if not os.path.exists(DOUYIN_SCRIPT):
        return {"ok": False, "source": "douyin", "error": "DouYin_Spider not found at " + DOUYIN_SCRIPT}
    stdout, stderr, rc = run(
        ['python3', DOUYIN_SCRIPT, 'search', query, '--limit', str(limit)],
        timeout=20
    )
    if rc == 0:
        return {"ok": True, "source": "douyin", "count": 0, "data": stdout[:20000]}
    return {"ok": False, "source": "douyin", "error": (stderr or "douyin failed")[:200]}


def search_exa(query, limit=10):
    """Search via Exa (semantic search) using mcporter MCP.

    mcporter 的 exa server 已自带 Bearer 认证（配置在 ~/.mcporter/mcporter.json），
    直接调用即可，无需 EXA_API_KEY 环境变量。仅在 mcporter 缺失时优雅提示。
    """
    import shutil
    if not shutil.which("mcporter"):
        return {"ok": False, "source": "exa",
                "error": "mcporter 未安装（npm i -g mcporter）"}
    cmd = ['bash', '-c', 'mcporter call exa.web_search_exa query="{}" 2>/dev/null'.format(query)]
    stdout, stderr, rc = run(cmd, timeout=25)
    if rc == 0 and stdout.strip():
        return {"ok": True, "source": "exa", "count": 0, "data": stdout[:50000]}
    return {"ok": False, "source": "exa", "error": (stderr or stdout or "exa failed")[:200]}


def search_weibo_channel(query, limit=30):
    """微博渠道 — 通过 Camofox 浏览器渲染 weibo.com 抓取。

    不需要登录即可抓取热搜榜+热门信息流。
    需要 Cookie 才能搜索关键词（s.weibo.com 要求登录）。

    特殊参数解析：
      query 为空或 "hot" → 热搜榜+热门信息流
      query 以 "search:" 开头 → 搜索模式（需要Cookie）
      query 以 "feed:" 开头 → 仅信息流，后面跟过滤关键词
      其他 → 默认 hot 模式，query 作为过滤词
    """
    # 解析模式和实际查询
    if not query or query == "hot":
        mode, actual_query = "hot", ""
    elif query.startswith("search:"):
        mode, actual_query = "search", query[7:]
    elif query.startswith("feed:"):
        mode, actual_query = "feed", query[5:]
    else:
        mode, actual_query = "hot", query

    # 调用 weibo_camofox.py
    weibo_script = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        'weibo_camofox.py'
    )
    stdout, stderr, rc = run(
        ['python3', weibo_script, mode, actual_query, '-n', str(limit)],
        timeout=120
    )
    if rc == 0:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            return {"ok": False, "source": "weibo",
                    "error": "JSON parse failed", "raw": stdout[:500]}
    return {"ok": False, "source": "weibo",
            "error": (stderr or stdout or "weibo failed")[:500]}


def search_xhs_channel(query, limit=20):
    """小红书渠道 — 通过 Camofox 浏览器渲染 xiaohongshu.com 抓取。

    需要Cookie才能搜索（web_session等）。
    推荐页(explore)不需Cookie但有限。

    参数解析：
      query 为空或 "explore" → 推荐页
      其他 → 搜索模式
    """
    if not query or query == "explore":
        mode, actual_query = "explore", ""
    else:
        mode, actual_query = "search", query

    xhs_script = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        'xiaohongshu_camofox.py'
    )
    stdout, stderr, rc = run(
        ['python3', xhs_script, mode, actual_query, '-n', str(limit)],
        timeout=120
    )
    if rc == 0:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            return {"ok": False, "source": "xiaohongshu",
                    "error": "JSON parse failed", "raw": stdout[:500]}
    return {"ok": False, "source": "xiaohongshu",
            "error": (stderr or stdout or "xhs failed")[:500]}


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: agent_reach_search.py <channel> [query] [limit]', file=sys.stderr)
        sys.exit(1)
    channel = sys.argv[1]
    query = sys.argv[2] if len(sys.argv) > 2 else ""
    # weibo channel 的第3个参数是 limit（数字），其他 channel 也是
    # 支持 "-n 10" 格式：如果是 "-n" 则跳过取下一个
    limit = 20
    i = 3
    while i < len(sys.argv):
        if sys.argv[i] == '-n':
            i += 1
            if i < len(sys.argv):
                limit = int(sys.argv[i])
        else:
            try:
                limit = int(sys.argv[i])
            except ValueError:
                pass
        i += 1
    channels = {
        'twitter': lambda: search_twitter(query, limit),
        'youtube': lambda: search_youtube(query, limit),
        'bilibili': lambda: search_bilibili(query, limit),
        'github': lambda: search_github(query, limit),
        'v2ex': lambda: search_v2ex(),
        'web': lambda: read_web(query),
        'rss': lambda: search_rss(query, limit),
        'douyin': lambda: search_douyin(query, limit),
        'exa': lambda: search_exa(query, limit),
        'weibo': lambda: search_weibo_channel(query, limit),
        'xiaohongshu': lambda: search_xhs_channel(query, limit),
    }
    handler = channels.get(channel)
    if not handler:
        print(json.dumps({"ok": False, "error": "Unknown channel: " + channel}))
        sys.exit(1)
    result = handler()
    print(json.dumps(result, ensure_ascii=False))
