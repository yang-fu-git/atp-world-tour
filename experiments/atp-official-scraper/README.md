# ATP Official Scraper Archive

这份目录保留了基于 ATP 官网页面抓取的实现基线，后续如果要尝试 Playwright、浏览器自动化或其他反 Cloudflare 方案，可以直接从这里继续。

## 当前状态

- 数据源：`https://www.atptour.com/en/tournaments` 与 `https://www.atptour.com/en/scores/current`
- 现状：直接用 Python `requests` 抓取时，ATP 官网会返回 Cloudflare 保护空壳页，导致解析不到赛事条目。
- 已有保护：当解析结果为空时，脚本会直接报错，不会覆写现有 `data/schedule.json`。

## 文件

- `fetch_atp_schedule.py`：ATP 官网版抓取脚本快照
- `requirements.txt`：这份实验代码依赖

## 适合后续尝试的方向

- 用 Playwright 打开页面并等待赛事表格渲染后再提取
- 观察 ATP 前端是否通过网关接口二次请求数据，再复用接口
- 用人工校验的导出文件或缓存中间层降低对页面结构的依赖