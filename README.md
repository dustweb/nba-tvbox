# NBA-TVBox V0.2.0 测试版

仅聚合央视网公开NBA视频目录，不提供直播破解、不绕过会员或地区限制、不下载或代理视频文件。完整录像仅在题名明确为完整回放且公开时长达到70分钟时列入；有比赛类型且时长达到70分钟的疑似整场比赛进入“长时比赛（待核验）”，其余保留待核验分类。防剧透仅针对显示标题做规则过滤，无法保证所有标题、封面和实际画面无剧透。

## 接口

适用于支持 Python 爬虫的 FongMi 等客户端。备份原配置后，分别导入测试：

- A 现成央视测试：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/existing-cctv.json
- B 自建央视体育：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox.json
- B 旧入口兼容测试：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/tvbox-legacy.json

A 源码由 https://github.com/kjxhb/tvbox 提供，未经过本项目安全审计。使用不含私人账号的测试客户端。B 仅使用央视公开目录、节目网页、官方接口返回的HLS地址，不修改码率、不使用外部解析站。B 可按日期、球队和视频分类搜索。

## 局域网试用

下载仓库，进入根目录运行：

    python3 -m http.server 8765 --bind 0.0.0.0

电视与电脑连接同一个局域网。填入 http://电脑局域网IP:8765/existing-cctv.json 或 http://电脑局域网IP:8765/tvbox-local.json，旧版尝试 tvbox-legacy-local.json。不要将服务暴露至公网。A 搜索 NBA 或球队；B 尝试最新NBA视频和比赛录像（待核验）。候选比赛不保证完整。

## 自动更新与测试

    python3 -m unittest discover -s tests -v
    python3 scripts/update.py

在 Actions 手动运行 Refresh official NBA catalogue，之后每两小时尝试更新最近30天目录。请求失败时保留原索引。必要时运行 python scripts/configure.py owner/repo branch 调整配置。GitHub Actions 需要 contents: write 权限。

单元测试使用模拟网页及模拟HLS，不代表真实视频可播放。赛事索引由 Actions 更新，HLS 清单可访问不等于实际播放成功。若目录结构变化、接口要求授权或地区限制，应停止解析或使用官方网页观看。当前仅接入央视，B站、NBA官网尚未接入。

参考：https://sports.cctv.com/nba/videos/ 、https://github.com/FongMi/CatVodSpider 、https://github.com/kjxhb/tvbox

## V0.2 新入口及诊断

- 统一配置（含自建及原版央视）：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports.json
- 旧接口继续保留。FongMi 较新版本需在模块页安装与 ABI 匹配的 Python 模块（Chaquopy），然后重启。
- 诊断：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/health.json 。区分目录采集、元数据时长、HLS 清单、尚未探测与失败；不保存临时媒体链接。
- 时长优先使用央视接口公开的 totalLength/duration（含 video/data 嵌套），若未知则仅从完整 VOD 媒体清单的 EXTINF 合计时长推断。
- 目前只有央视上游。B站官方内容可从 https://www.bilibili.com/video/BV1DsGQ6cEfX/ 查看；平台页面若拒绝自动访问则停止，不使用规避方法。尚未接入B站 TVBox 播放线路。

## 不支持 Python 模块的电视：局域网 Type-1 API（实验版）

在已安装 Python 3.12 的电脑或家庭服务器上：

    python scripts/update.py --probe 12
    python server.py

电视与服务器位于同一局域网，导入 http://电脑局域网IP:8765/tvbox.json ，如 192.168.1.2 则填 http://192.168.1.2:8765/tvbox.json。服务器读取本地 data/index.json，播放时重新请求央视公开接口并返回 302 跳转，不代理媒体内容。播放器仍需能直接连接央视 CDN。

也可以用 Docker Compose：

    NBA_BIND_IP=192.168.1.2 docker compose up -d --build
    python scripts/update.py

替换为实际服务器局域网 IP。Windows PowerShell 先设置 $env:NBA_BIND_IP="192.168.1.2" 再运行 docker compose up -d --build。Docker 默认仅绑定 127.0.0.1，明确设置 LAN IP 才能供电视使用。宿主机更新 data/ 后容器读取新索引；可定时执行 git pull 或 scripts/update.py。不要向公网开放端口。服务诊断 http://电脑局域网IP:8765/health 。

单元测试覆盖分类、时长、清单读取、探测轮换及 HTTP API 数据构造。电视真机、Docker 与实际媒体播放仍需验证。
