# NBA-TVBox 1.0.0-rc.2

面向安卓电视的 NBA 比赛录像与集锦聚合仓库。此版本为**完整部署候选版，电视端验收尚未完成**；不把目录、视频地址或云端清单可用等同于真机可播。

## 电视直接使用（优先）

支持最新版 FongMi TV/影视 + 对应 ABI 的 Python 模块。备份现有接口后导入：

    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports.json

三个内置来源：

- NBA｜央视频官方回看：官方首页、已确认的2025/26赛季总决赛G5回看（含选集）及央视频TV官方安装入口。仅官方网页导航，非内置播放器直连；未获得可验证的公开第三方点播接口，不调用未公开鉴权接口。

- NBA｜官方网页观看：可用遥控器选央视具体比赛，点击卡片打开官方网页；也包含 NBA 官方经典赛事、B站账号搜索入口。要求客户端支持 Spider action/web。网页内播放、登录和地区权限由原平台决定。B站尚未自动采集账号视频，不是独立直连线路。
- NBA｜央视直连点播：返回央视公开接口原始 HLS 地址，不修改地址、不转发媒体、不代理绕过地区或会员限制。GitHub 云端实测曾返回 HTTP 403，请在家庭网络验证；失败时选择官方网页源。

默认按球队/日期及类型展示视频；30队中文、英文与缩写搜索。默认隐藏比分及结果相关原标题和封面，不能保证官方网页、实际视频或其他来源无剧透。日期是网页发布时间，不一定是比赛日期。完整录像须题名明确且时长至少70分钟；长时比赛仍标记待核验。

原有接口继续保留：

    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox.json
    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox-legacy.json
    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/existing-cctv.json

第三方原版央视源仅供单独对照测试，未安全审计，已从默认聚合入口移除。若电视不支持 action/web 或 Python，请使用局域网版。

## GitHub 全代理配置（网络访问异常时使用）

以下接口同时代理外层 JSON、Python 爬虫脚本和 GitHub 赛事索引；两组代理相互独立。央视、央视频官方网页及媒体请求仍由家庭网络直接访问，不经过 GitHub 代理。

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

1. 导入 sports.json，打开“NBA｜官方网页观看”→“长时比赛（待核验）”，选一场比赛；检查能否进入对应央视官方页面并播放。
2. 切换“NBA｜央视直连点播”试同一场；若失败，记录错误码与网络，官方页面若也不可播，应使用授权官方应用。
3. 测试央视频官方回看及经典比赛入口；若要求登录，在平台自己的页面登录。不得向本仓库提交 Cookie、账号或令牌。
4. 旧客户端使用 Docker Type-1 配置；若仅能浏览目录且不能直连，电视浏览器打开局域网大屏目录。
5. 对照官方时长和实际视频，检查完整录像、集锦分类及防剧透。

## 参考

- https://github.com/FongMi/CatVodSpider — Python action/web 示例
- https://www.nba.com/watch/list/collection/classic-games
- https://support.watch.nba.com/hc/en-us/articles/28006218859415-Classic-Games-and-Original-NBA-Content
- https://passport.yangshipin.cn/html/user_agreement.html
- https://www.chinaott.com/cpzx/xstphone.html
- https://sports.cctv.com/nba/videos/

本项目仅提供公开索引及官方观看入口，不保存媒体文件或登录凭据。
