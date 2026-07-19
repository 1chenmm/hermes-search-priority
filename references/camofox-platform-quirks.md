# Camofox 平台接入陷阱与DOM结构参考

> 2026-07-17 实测整理。Twitter/微博/小红书/抖音四平台的Camofox渲染方案差异、DOM结构、已知限制。

## 共用配置

- **Camofox REST API**: `http://127.0.0.1:9377`
- **systemd 服务**: `camoufox-server`
- **内存限制**: 服务器1.8G内存，Camofox占~310MB，剩余free~160MB + 394MB buff/cache
- **串行规则**: Twitter/微博/小红书共用一个Camofox实例，不能同时开多个Tab，必须一个用完关掉再开下一个
- **Cookie 目录**: `/root/.agent-browser/` 下各平台独立JSON文件

## API 端点

```
创建Tab:   POST /tabs                    {"url":"about:blank"} → {"tabId":"xxx"}
导航:      POST /tabs/{tabId}/navigate    {"url":"...","waitUntil":"domcontentloaded","timeoutMs":30000}
执行JS:    POST /tabs/{tabId}/eval        {"script":"...","timeoutMs":15000}
截图:      GET  /tabs/{tabId}/screenshot
滚动:      POST /tabs/{tabId}/scroll       {"direction":"down"}
关闭Tab:   DELETE /tabs/{tabId}
注入Cookie: POST /cookies                 {"cookies":[{name,value,domain,...}]}
内容提取:   GET  /tabs/{tabId}/content?selector=article
```

## 微博 (weibo_camofox.py)

### 热搜DOM两种结构

| 模式 | 选择器 | 条数 | 说明 |
|------|--------|------|------|
| 未登录 | `.wbpro-side-card7 > .wbpro-side-panel > a` | ~10条 | 右侧边栏热搜榜 |
| 已登录 | `span[class*=ranknum]` | ~50条 | 中间内容区完整热搜 |

**已登录热搜解析关键**:
- ranknum span的父级链: `span._ranknum > div._rank1 > div._titout(含a标签) > div.woo-box-item-flex(含热度值)`
- `rn.closest("a[href]")` **找不到a标签** — a标签不是ranknum的祖先，在兄弟层级
- 必须向上找2层到 `woo-box-item-flex` 才能拿到完整文本（排名+话题+标记+热度值）
- 解析方式: `for (let el=rn.parentElement; el && i<5; el=el.parentElement)` 逐层找含 `a[href]` 的容器

**文本格式**: `排名\n话题名\n热度值` 或 `排名\n话题名\n标记(热/新/昨晚霸榜/01:02登顶)`
- 广告位无排名数字，需跳过
- "热"/"新"等标记可能是最后一行而非热度值

### 搜索

- URL: `https://s.weibo.com/weibo?q=关键词`
- **必须登录Cookie才能搜索**，否则跳转登录页
- Cookie路径: `/root/.agent-browser/weibo_state.json`

## 小红书 (xiaohongshu_camofox.py)

### 搜索机制（关键！）

1. **必须先访问 explore 页激活session**，直接导航搜索URL会加载失败
2. 导航到搜索页: `https://www.xiaohongshu.com/search_result?keyword=关键词&source=web_explore_feed`
3. **搜索页初始显示骨架屏**，结果不会自动加载
4. **必须滚动触发加载** — 每3秒滚动一次，循环检查 `.note-item` 出现
5. 总等待时间约 **9-15秒** 才有第一批结果

### DOM选择器

- 笔记卡片: `.note-item` 或 `section.note`
- 每张卡片提取: `a[href]` 链接 + `innerText` 解析（标题/作者/日期/点赞）

### 无需Cookie

- explore推荐页不登录也能看到约30条推荐笔记
- 搜索功能**必须登录Cookie**

### Cookie路径

- `/root/.agent-browser/xiaohongshu_state.json`
- 关键Cookie: `web_session`, `a1`, `gid`

## Twitter/X

### 时间线模式（可用）

- 导航 `x.com/home` → `waitUntil: networkidle`（超时也OK，页面已渲染）
- 等3秒后小步滚动+高频提取（用 `/content?selector=article` 端点）
- 上限30-50条（X.com虚拟列表限制）
- 支持本地关键词过滤

### 搜索模式（不可用 — 2026-07-17实测）

**X.com搜索页在Camofox中稳定报错**:
- URL: `https://x.com/search?q=关键词&f=live`
- 错误信息: `"Something went wrong. Try reloading."` + Retry按钮
- **已尝试的5种方式全部失败**:
  1. `networkidle` 等待 → 0条
  2. `domcontentloaded` + 等15-30秒 → 0条
  3. 点Retry按钮（JS click） → 加载但0条
  4. 点击Latest tab切换 → 0条
  5. 5次重试循环 → 全0条
- 页面UI框架正常加载（导航栏/搜索框/筛选器/右侧趋势），但搜索结果article始终渲染不出来
- **右侧栏有趋势新闻**: "Today's News" 区域可看到相关话题摘要
- Nitter镜像已全部关闭，不可作为替代

**结论**: X搜索页React前端在Camofox中渲染失败，只能走时间线+本地过滤。

## 抖音 (douyin - 暂不可用)

### 反爬机制

- **Cookie有效** — 首页 `douyin.com` 能正常访问，跳转到 `/jingxuan` 精选页
- **搜索页弹滑块验证码** — "验证码中间页" + 拼图滑块
- 页面标题变为 `"验证码中间页"`，body内容只有4个字符
- Cookie已保存69条到 `/root/.agent-browser/douyin_state.json`
- 关键Cookie: `sessionid_ss`, `sid_guard`, `ttwid`, `passport_csrf_token`

### 已尝试

- 先访问首页激活session再搜索 → 仍弹验证码
- 等待15秒+滚动5次 → 仍弹验证码
- 验证码类型: 滑块拼图（需要人工拖拽，脚本无法自动通过）

**结论**: Camofox的浏览器指纹被抖音风控检测到，搜索功能暂不可用。可用百度/火山引擎间接搜索被索引的抖音内容。

## Camofox串行调用规则

```
Twitter → 关Tab → 微博 → 关Tab → 小红书 → 关Tab
```

不能同时开多个Tab（内存限制1.8G，Camofox已占310MB）。

在 execute_code 中并行调用多个Camofox channel会导致:
- 后启动的channel拿不到Tab或Tab被前一个占用
- 表现为返回0条或假FAIL
- 解决: 串行依次调用，或用 subprocess 阻塞等待前一个完成
