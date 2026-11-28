# NBA-TVBox V0.1.0 测试版

仅聚合央视网公开NBA视频目录，不提供直播破解、不绕过会员或地区限制、不下载或代理视频文件。完整录像仅在题名明确为完整回放且公开时长达到70分钟时列入；其他疑似整场比赛保留在待核验分类。防剧透仅针对显示标题做规则过滤，无法保证所有标题、封面和实际画面无剧透。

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

单元测试使用模拟网页及模拟HLS，不代表真实视频可播放。种子索引只含一个已检索到的央视比赛页面，时长和播放权限未核验。若目录结构变化、接口要求授权或地区限制，应停止解析或使用官方网页观看。当前仅接入央视，B站、NBA官网尚未接入。

参考：https://sports.cctv.com/nba/videos/ 、https://github.com/FongMi/CatVodSpider 、https://github.com/kjxhb/tvbox
