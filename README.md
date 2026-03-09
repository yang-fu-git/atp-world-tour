# ATP World Tour Map

一个前后端分离的最小项目：首页用 Leaflet 展示 ATP 与 WTA 赛事地图，后端用 Python 从 ESPN 的赛程页抓取全年赛事并生成前端可直接消费的 JSON 数据。

## 目录结构

```text
.
├── assets/
│   ├── app.js
│   └── styles.css
├── backend/
│   └── fetch_atp_schedule.py
├── data/
│   └── schedule.sample.json
├── index.html
└── requirements.txt
```

## 开发环境

1. 创建并激活 Python 虚拟环境。
2. 安装依赖：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. 抓取赛程并生成前端数据：

```bash
python backend/fetch_atp_schedule.py
```

4. 启动静态文件服务：

```bash
python -m http.server 8000
```

5. 浏览器打开 `http://localhost:8000`。

## 已实现内容

- 首页展示 ATP 与 WTA 交互式世界地图。
- 使用灰色、绿色、黄色分别表示已完成、当前和未来赛事。
- ATP 使用圆点标记，WTA 使用三角形标记，并支持 `All / ATP / WTA` 巡回赛筛选。
- 支持地图缩放和平移。
- 前端从 `data/schedule.json` 读取抓取结果，若不存在则回退到 `data/schedule.sample.json`。
- Python 抓取脚本会解析 ESPN 男子与女子网球赛程页，并生成结构化 JSON。
- 脚本内置地理编码缓存文件，避免重复查询同一地点。
- 可选的 `data/venue-overrides.json` 可为部分赛事补充更精确的 `venueName`、venue 地址和场馆级坐标。
- 之前的 ATP 官网抓取尝试已保存在 `experiments/atp-official-scraper/`，方便后续继续用 Playwright 或其他方式实验。

## 数据抓取说明

- 当前实现抓取 `https://www.espn.com/tennis/schedule`。
- ESPN 页面当前直接在 HTML 中下发男子赛程表，适合作为静态赛程源；如果页面结构调整，`backend/fetch_atp_schedule.py` 中的表格解析逻辑需要同步修改。
- 地理编码使用 OpenStreetMap Nominatim 公共接口，适合开发和演示环境；如果后续要做生产化，建议切换到自建或商用地理编码服务。
- 如果某些赛事需要从城市级坐标提升到场馆级坐标，可以直接维护 `data/venue-overrides.json`，抓取脚本会优先使用这些 venue 信息。

## 后续建议

- 增加一个 Python Web 服务接口，前端直接调用 `/api/schedule`，避免手动生成 JSON。
- 增加赛事筛选，例如按月份、场地类型、等级过滤。
- 为地理坐标增加人工校正表，减少像大满贯或多地点赛事的误差。