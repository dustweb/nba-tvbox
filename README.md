# NBA-TVBox 1.0.0-rc.8

面向安卓电视的 NBA 比赛录像与集锦聚合仓库。此版本为**完整部署候选版，电视端验收尚未完成**；不把目录、视频地址或云端清单可用等同于真机可播。

## 电视直接使用（优先）

支持最新版 FongMi TV/影视 + 对应 ABI 的 Python 模块。备份现有接口后导入：

    https://raw.githubusercontent.com/dustweb/nba-tvbox/main/sports.json

默认提供三个内置播放器站源：央视录像与集锦、ESPN近期集锦、NBA官网历史短片；没有网页导航站源。

- NBA｜央视录像与集锦：央视网公开接口明确返回的 HLS 和 MP4 原始媒体格式。MP4 多分段按顺序列出，不把一段当整场。不嗅探网页，不跳转网页，不修改媒体地址或绕过访问限制。未取得直链则显示错误。央视频暂未获得可验证的直连，已从默认配置移除。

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

Type-1 API 提供央视、ESPN与NBA官网MP4短片；央视直连，在播放时返回官方 URL 的302跳转，电视仍需可访问央视 CDN。浏览器大屏目录则提供官方网页观看、搜索及日期分类。Docker 包含自动更新容器，间隔两小时刷新本地数据。没有Docker也可执行 python server.py 和 python scripts/refresh_loop.py（分别启动；需Python 3.10+）。

## 更新和诊断

Actions 每两小时更新央视30天视频索引。YouTube 自动采集已停止，生产界面不再加载。央视频当前仅维护已核实的官方网页入口，不对其平台执行定时采集。不绕过 HTTP 403/412、登录及付费限制。对于反复403的云端播放清单，降低探测频率，不把失败视为可播放。官方页面、元数据、HLS清单可达及实际播放分别判断。

- https://github.com/dustweb/nba-tvbox/actions
- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/health.json
- https://www.yangshipin.cn/index.html
- https://w.yangshipin.cn/video?type=0&vid=a0000864v3d

单元测试：python -m unittest discover -s tests -v 。发布工作流包含 Docker 构建、HTTP smoke test；通过后发布预发行版和源码压缩包。真机验收通过后再决定转正式稳定版。

## 验收

1. 导入 native.json 或 native-proxy.json；进入“NBA｜央视录像与集锦”→“比赛录像”。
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

## rc.4 改进及家庭网络排查

- 比赛录像、整场集锦与比赛回顾、球星片段独立分类。题名匹配仅表示央视赛事回顾类型，不保证包含所有比赛回合；时长标为分:秒。
- 新增五个 NBA.com 官方新闻内嵌历史 MP4 片段，来源为2026年1月发布的官网新闻。独立视频站源、直接返回原始MP4，非近期比赛录像。站源中保留原文章出处；访问权限以原平台为准。
- 短时内存缓存减少从详情到播放器的重复元数据请求；不保存媒体令牌或地址到磁盘。
- GitHub 云端央视实际探测仍存在403。家庭网络可运行诊断：

    python scripts/check_playback.py --kind match --team 湖人 --limit 2 --output playback-report.json

也可将 `--kind` 改为 `game_highlight`，或者使用 `--clips-only` 只测试独立官方MP4。报告不包含媒体链接和账号信息。只检查官方播放清单和公开MP4的HEAD，不下载视频、不绕过访问限制。收到拒绝访问时停止该组探测。

云端独立MP4抽查： https://github.com/dustweb/nba-tvbox/blob/main/data/clips-health.json 。如果该源可播放而央视不能播放，则可将排查集中到央视网络或媒体服务；如果两源都不能播放，还需要判断客户端、网络或两个上游分别不可用。

## ESPN近期集锦（原生MP4）

使用 ESPN 公开赛事摘要（非正式开放开发者接口，可能变化），只收录已结束NBA比赛、原始官方MP4地址、没有显式登录/付费/地区/DRM限制标识且通过MP4文件头检测的短视频。按整场比赛集锦与其他片段分类；不把短集锦当作完整录像。目录只保存稳定的公开媒体URL，不保存签名地址、Cookie或视频文件。检测过期（72小时）或原平台显式拒绝时停止使用相应条目；自动更新不尝试绕过拒绝访问。TVBox内置播放器直接播放，支持搜索中文球队和英文标题。新增源没有视频时请查看健康报告，不提供网页回退。

- https://github.com/dustweb/nba-tvbox/blob/main/data/espn-health.json
- https://github.com/dustweb/nba-tvbox/blob/main/data/espn.json
- 本地检测：python scripts/update_espn.py --decode
- 局域网 Type-1 配置同样新增 ESPN 和官方历史短片，不依赖电视 Python 模块。
- MP4文件头检测只证明响应包含视频容器头，云端可选2秒解码检测仅用于确认一个样本，不能代替电视及家庭网络播放。

央视、央视频的未通过的直连仍保持原有状态，不添加未经确认的完整录像来源。ESPN 接入的目的为近期集锦，不提供完整赛事回放。

rc.6：ESPN 首轮日期范围查询返回400，改用逐日查询并记录各日期状态，若被拒绝则停止访问；不填入未经验证的媒体。

## rc.7：原生播放器的实际解码验收及ESPN排查

ESPN 逐日赛事查询已成功，但rc.6未筛出可验证媒体。本版记录原始视频字段类型、数量和淘汰原因，不降低登录、版权、地域及DRM限制筛选标准，也不尝试绕过拒绝。仅非定时更新时对历史短片执行短时解码检查（至少1帧，最多12帧），无视频文件持久化。

- 解码报告：https://github.com/dustweb/nba-tvbox/blob/main/data/decode-health.json
- 独立M3U（VLC或支持M3U网络播放列表的电视客户端）：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/verified-clips.m3u
- TVBox无Python模块测试配置：https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/mp4-test-proxy.json
- 备用：https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/mp4-test-ghfast.json

测试配置是TVBox直播列表兼容性测试，实际内容均为历史点播短片，不是直播，更不是全场录像。只将云端解码成功的媒体写入M3U；真实电视是否支持M3U中的MP4仍需验收。原生点播三站源保持不变。央视和ESPN近期媒体若无有效地址则不宣称已突破。

## rc.8 官网动态短片库

在已经实际解码成功的5条历史短片基础上，检查 NBA 官网与球队官网近期公开新闻中的标准 HTML 视频、source 和直链。只使用明确出现在公开页面上的 cdn.nba.com 原始 MP4；遵守 robots.txt，遇到拒绝访问停止，排除需登录/订阅或日期不明的条目。不读取隐藏的播放器数据、不修改媒体地址。文章发布日期不等于比赛日期；该源不提供完整录像。

- 官网公开短片站源已改为动态索引：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/newsroom.json
- 独立免Python M3U：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/verified-clips.m3u
- 自动化健康检查：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/decode-health.json
- 在非定时构建及每天04:47 UTC的定时任务执行解码和有界新闻发现。只有实际解码出视频帧才入库；历史记录保持独立分类。
- ESPN仍受访问限制筛选；央视近期完整录像仍待真实电视网络验收。

本版新增候选文章包括 https://www.nba.com/jazz/news/utah-jazz-film-study-darryn-peterson-is-finding-his-groove 等官方比赛分析。是否公开提供原始 MP4 以自动检测结果为准。

## 已验证资源独立入口与新增来源验收

如只想使用已经通过云端视频帧解码的资源，导入以下独立配置（不含央视或空ESPN站源）：

- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified.json
- https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified-proxy.json
- https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified-ghfast.json

其索引为 data/newsroom.json，目前是历史短片，不是近期完整比赛。免 Python 仍可用 mp4-test-proxy.json（需客户端支持 M3U 里的 MP4）。

新增诊断任务独立运行：B站已公开的官方账号投稿样本、NBA Stats 公开比赛回合视频。只进行常规匿名请求，不尝试规避登录、权限、风控或地区限制；不发布临时播放地址、不自动加入空站源。状态见 data/upstream-health.json；已验证的比赛回合结果如有则保存在 data/stats-plays.json（非完整录像）。诊断脚本可在家庭网络执行：

    python diagnostics/probe_public.py

FFmpeg 可选；缺少解码器时不能将 Stats 媒体认定为已解码。请不要把包含个人账号的诊断数据提交到公开仓库。任何媒体访问仍受原平台权限约束。

## B站 NBA 官方投稿（独立原生点播）

已核实官方样本 BV1xyGc6LEkJ 的普通匿名播放接口返回MP4并通过文件头检查。独立站源采用原始MP4动态解析，默认仅收录经过实际视频帧解码的普通公开投稿；不使用账号、Cookie、签名接口、VIP权限或临时视频地址仓库存储。以样本的官方账号ID核对合集中的每一条投稿。每次播放重新获取原平台地址；任何拒绝访问不重试规避。首版不支持多P或分段视频。

- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/bili.json
- https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/bili-proxy.json
- https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/bili-ghfast.json
- 数据报告：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/data/bili-health.json

每日定时复核公开投稿。近期视频与长时回放候选分别分类；合集接口覆盖有限，不保证每场比赛或全部官方投稿。完整比赛仍须时长和实际内容确认。当前保持独立入口，已验证资源数量以最新报告为准。

## 已验证双源合并入口

- https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified-all.json
- https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified-all-proxy.json
- https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/verified-all-ghfast.json

包含 B 站官方公开视频与 NBA 官网已解码短片两个独立原生播放器站源。首次验收 B 站 4 条（其中 1 条近30天），NBA 官网 5 条历史短片。资源随各自索引更新，数量以最新健康报告为准。并非完整比赛库。原有 native、verified、bili 配置继续保留。第三方 GitHub 代理仅传递项目文件，不代理媒体。


## B站官方投稿扩容与轮换验收（第二阶段）

- 固定 NBA 官方账号 UID 1744580599，逐条重新核对投稿归属。
- 公开合集列表分页、优先读取回放/赛事合集的公开档案，单轮最多验证12条投稿。
- 记录 BV 级验证状态及时间：未验证优先，失败冷却，已通过条目定期复查；任何上游拒绝访问立即停止继续请求。
- 单场集锦、十佳球、球星短片及长时回放候选独立分类；日期为投稿日期而非比赛日期。只使用原平台公开普通画质原始媒体。
- 对B站公开发布的经典回放样本 BV1pDGy6cE1n 仅核对元数据与权限状态，不在未经核验情况下加入点播源。
- 报告：data/bili-health.json；轮换状态：data/bili-state.json；原有 bili-proxy.json 与 verified-all-proxy.json 无须更换。


## B站第三阶段：深度分页与分类修正

保持原有 B 站专用和双源接口不变。官方十佳球合集首页定期更新，其他合集通过持久化页码和最近读取时间轮换；每轮最多额外读取4个公开档案页、验证12条视频。每日两次更新，失败冷却、遇访问拒绝停止。原来宽泛的单场集锦分为明确题名的比赛集锦候选与单场比赛片段。经典回放仍只保留合规候选。金州勇士公开投稿样本 BV1iAgY61E9y 暂时只做账号及权限元数据检查，不自动加入点播库。解码失败只记录归类错误码，不记录临时媒体链接。真实电视可播性及完整录像尚待确认。


## B站第四阶段：多分P与筛选、全局冷却

- 新增最多6个原始分P的点播能力。只有所有分P分别通过普通匿名原始MP4解码检查才入库，任一分P失败不作为整场录像；每轮媒体检测预算仍为12个分P或单P。原有单P记录保持兼容。
- 播放时重新核验投稿账号、权限、CID、分P顺序和时长。只返回该分P的原始MP4，不合并媒体、不修改地址、不跳转网页。普通匿名画质仍为已验证的请求参数，不提高到未经确认的会员或付费画质。
- 全部分类支持30支球队（标题匹配）、投稿时间、投稿年份及标题明确标出的赛季筛选；投稿日期不等于比赛日期。
- 遇到HTTP 401/403/412/429或上游明确拒绝，停止当轮请求，设置24小时全局冷却；冷却期内跳过所有B站上游请求，保留已验证资源及原有失效时间。不会以修改请求、备用代理或伪造签名绕开限制。
- 官方账号候选清单：data/bili-publishers.json。勇士、湖人、火箭、骑士和哔哩哔哩篮球赛事仍需逐一确认UID、权限及真实媒体后才接入。已有禁止转载样本不纳入原生点播库。
- 原有 bili-proxy.json、bili-ghfast.json、verified-all-proxy.json 等接口已开启筛选，地址不变。多P真实样本及电视播放验收仍待完成。
