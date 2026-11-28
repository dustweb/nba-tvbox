# NBA-TVBox 1.0.0-rc.3

面向安卓电视的 NBA 比赛录像与集锦聚合仓库。此版本为**完整部署候选版，电视端验收尚未完成**；不把目录、视频地址或云端清单可用等同于真机可播。

## 电视直接使用（优先）

支持最新版 FongMi TV/影视 + 对应 ABI 的 Python 模块。备份现有接口后导入：

    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports.json

默认只提供真正的“NBA｜视频点播”站源，不再提供官方网页导航卡片。

- NBA｜视频点播：央视网公开接口明确返回的 HLS 和 MP4 原始媒体格式。MP4 多分段按顺序列出，不把一段当整场。不嗅探网页，不跳转网页，不修改媒体地址或绕过访问限制。未取得直链则显示错误。央视频暂未获得可验证的直连，已从默认配置移除。

默认按球队/日期及类型展示视频；30队中文、英文与缩写搜索。默认隐藏比分及结果相关原标题和封面，不能保证官方网页、实际视频或其他来源无剧透。日期是网页发布时间，不一定是比赛日期。完整录像须题名明确且时长至少70分钟；长时比赛仍标记待核验。

原有接口继续保留：

    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox.json
    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox-legacy.json
    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/existing-cctv.json

第三方原版央视源仅供单独对照测试，未安全审计，已从默认聚合入口移除。若电视不支持 action/web 或 Python，请使用局域网版。

## GitHub 全代理配置（网络访问异常时使用）

新版独立文件名避免旧聚合配置缓存：

- https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/native-proxy.json
- https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/native-ghfast.json
- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/native.json

原聚合接口也已统一改成原生播放器模式。

以下接口同时代理外层 JSON、Python 爬虫脚本和 GitHub 赛事索引；两组代理相互独立。央视媒体请求由家庭网络直接访问，不经过 GitHub 代理。

- GH-Proxy 聚合： https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports-proxy.json
- GHFast 聚合： https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports-ghfast.json
- GH-Proxy 仅央视直连： https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox-proxy.json
- GHFast 仅央视直连： https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox-ghfast.json

原版 sports.json 等直连地址不变。代理配置由 scripts/configure.py 与自动更新工作流同步生成。第三方代理可能失效、缓存旧内容或修改响应；由于 Python 爬虫是可执行代码，只有信任代理时才使用，不输入或传递账号凭据。优先使用原始 GitHub 地址或自行可信托管。上述代理不解决央视 CDN 403 或 TVBox Python 模块缺失问题，电视端实际访问仍需验证。

## 无 Python 模块：Docker 局域网版

    git clone https://github.com/dustweb/nba-tvbox.git
    cd nba-tvbox
    NBA_BIND_IP=192.168.31.100 docker compose up -d --build

替换为服务器实际局域网 IP；Windows PowerShell 可先运行 $env:NBA_BIND_IP="192.168.31.100"。默认仅监听127.0.0.1。电视、服务器应连接同一局域网，不向公网开放端口。

- TVBox Type-1 接口：http://服务器IP:8765/tvbox.json
- 浏览器大屏目录：http://服务器IP:8765/
- 健康报告：http://服务器IP:8765/health

Type-1 API 只提供央视直连，在播放时返回官方 URL 的302跳转，电视仍需可访问央视 CDN。浏览器大屏目录则提供官方网页观看、搜索及日期分类。Docker 包含自动更新容器，间隔两小时刷新本地数据。没有Docker也可执行 python server.py 和 python scripts/refresh_loop.py（分别启动；需Python 3.10+）。

## 更新和诊断

Actions 每两小时更新央视30天视频索引。YouTube 自动采集已停止，生产界面不再加载。央视频当前仅维护已核实的官方网页入口，不对其平台执行定时采集。不绕过 HTTP 403/412、登录及付费限制。对于反复403的云端播放清单，降低探测频率，不把失败视为可播放。官方页面、元数据、HLS清单可达及实际播放分别判断。

- https://github.com/dustweb/nba-tvbox/actions
- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/health.json
- https://www.yangshipin.cn/index.html
- https://w.yangshipin.cn/video?type=0&vid=a0000864v3d

单元测试：python -m unittest discover -s tests -v 。发布工作流包含 Docker 构建、HTTP smoke test；通过后发布预发行版和源码压缩包。真机验收通过后再决定转正式稳定版。

## 验收

1. 导入 native.json 或 native-proxy.json；进入“NBA｜视频点播”→“长时比赛（待核验）”。
2. 点击视频详情后选择官方实际提供的 HLS 或 MP4 分段线路。不存在的线路不会展示。播放失败不跳网页。
3. 检查 data/native-health.json 的云端抽样结果，403不等于家庭网络必定失败，也不能保证真机播放。
4. 旧客户端使用 Docker Type-1 配置（仍是央视HLS）；央视频、B站暂不提供原生点播线路。
5. 对照官方时长和实际视频，检查完整录像、集锦分类及防剧透。

## 参考

- https://github.com/FongMi/CatVodSpider — Python action/web 示例
- https://www.nba.com/watch/list/collection/classic-games
- https://support.watch.nba.com/hc/en-us/articles/28006218859415-Classic-Games-and-Original-NBA-Content
- https://passport.yangshipin.cn/html/user_agreement.html
- https://www.chinaott.com/cpzx/xstphone.html
- https://sports.cctv.com/nba/videos/

本项目仅提供公开索引及官方观看入口，不保存媒体文件或登录凭据。
