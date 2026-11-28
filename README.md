# NBA-TVBox V1.0.0

B 站 NBA 官方公开视频与 NBA 官网短片的 TVBox 原生点播配置。发行包为配置及源码 ZIP，不是独立 APK，不承诺完整比赛及电视真机可播。默认没有网页站源或未验证的央视、ESPN 线路。

## 快速开始

适用于支持 Python Spider 的 FongMi TV / 影视类 TVBox（须安装对应 ABI 的 Python 模块）。备份原配置，再导入任一接口。

| 入口 | 双源 | 仅 B 站 |
|---|---|---|
| GitHub 直连 | [v1.json](https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1.json) | [v1-bili.json](https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-bili.json) |
| GH-Proxy | [v1-proxy.json](https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-proxy.json) | [v1-bili-proxy.json](https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-bili-proxy.json) |
| GHFast | [v1-ghfast.json](https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-ghfast.json) | [v1-bili-ghfast.json](https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-bili-ghfast.json) |

新版入口代码固定在 v1.0.0 标签，索引实时读取 main，旧接口保留。优先 GitHub 直连或自行可信托管；第三方代理可能缓存或修改可执行脚本，不传入账户凭据。GitHub 文件代理不代理媒体。

## 功能

- B站 NBA 官方 UID 1744580599，普通公开投稿经抽样解码后入库；播放时重查权限、原始分P信息和原始MP4。
- 分类、30队标题筛选、投稿日期、投稿年份、标题明确赛季；默认隐藏比分、赛果标题和封面。投稿日期不等于比赛日期，原视频可能剧透。
- 多分P（最多6集）通过代码测试，实际样本未验收；只有全部分P通过检测才入库。
- B站每天04:20及16:20 UTC更新，拒绝访问停止并冷却24小时；官网短片每日复查。
- 发布前已抽样解码 B站 13 条、官网 5 条、完整录像0场。

## 验收与排查

1. 导入 v1 接口，进入 B站“十佳球与五佳球”，验证出画面、有声音、拖动进度和完整播放。
2. 对比官网短片。如官网能播、B站不能播，检查原始媒体网络、请求头支持及平台权限，不绕过403。
3. 如 Python 不兼容，可用 [免 Python 官网短片测试](https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/mp4-test-proxy.json)，它不是 B站动态点播。
4. 旧 Docker 局域网 API 继续保留，但不支持 B站动态点播；详见历史部署文档。

## 报告与开发

- [B站检测报告](https://github.com/dustweb/nba-tvbox/blob/main/data/bili-health.json)
- [官网解码报告](https://github.com/dustweb/nba-tvbox/blob/main/data/decode-health.json)
- [自动化记录](https://github.com/dustweb/nba-tvbox/actions)
- [发行说明](RELEASE_NOTES.md)
- [历史开发及部署说明](docs/development-history.md)
- [账号研究清单](data/bili-publishers.json)：未核验账号不启用，有禁止转载标记的经典回放样本不纳入点播。

离线测试：

    python -m unittest discover -s tests -v
    python -m unittest discover -s bili -v
    python -m unittest discover -s diagnostics -v
    python scripts/release_configs.py dustweb/nba-tvbox main 1.0.0 --check

本地更新 B 站前运行 python bili/update.py --preflight 检查冷却；更新需 FFmpeg。不删除冷却记录规避限制，不保存媒体或登录凭据。


## 完整比赛录像专项验收（开发分支功能）

V1.0.0 标签不变。B 站主账号之外，发现多伦多猛龙发布的2019东决G3及费城76人发布的2019东部半决赛G7长时节目。来源： https://www.bilibili.com/video/BV1GT7h6DEFB/ 与 https://www.bilibili.com/video/BV1YpKU6VE8x/ 。两个精确 BV 进入优先审查队列。必须核对账号认证、投稿权益、明确全场题名、各分P时长，以及每个分P开头、中段、接近结尾的实际解码，才标为长时媒体抽样通过。完整比赛内容仍需人工确认。禁止转载或地区受限样本不加入。央视候选仍记录403，不重试规避。参见 data/replay-candidates.json、data/replay-health.json。

专项验收共享既有 B 站定时任务、全局24小时冷却和媒体检测预算，不额外运行请求。只有至少一条长时媒体通过验收才生成独立 replay.json、replay-proxy.json、replay-ghfast.json；未通过时不创建空站源，不修改V1默认入口。首次通过也不等于整场比赛内容及电视播放验收。


## 央视完整比赛专项：本地验收测试

新增独立的[央视近期长时比赛本地验收说明](docs/replay-home.md)及测试配置 cctv-replay-test.json / cctv-replay-test-proxy.json / cctv-replay-test-ghfast.json。仅在原平台允许的实际观看网络检查有限未加密HLS及其时长，不绕过地区或访问权限。候选不等于已验证录像。V1.0集锦和B站冷却保持不变。


P0专项本地检查支持 `--decode` 三位置真实MPEG-TS分片抽样，见 [本地验收说明](docs/replay-home.md)。B站候选新增未核验的球队录像记录，冷却机制不变。


## 三源统一入口（含央视录像测试）

- GH-Proxy：https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-all-proxy.json
- GHFast：https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-all-ghfast.json
- GitHub 直连：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-all.json

统一加载 B 站官方公开视频、央视长时比赛（本地测试）和 NBA 官网已解码短片。B站及官网短片继续使用 v1.0.0 标签代码，央视使用独立测试模块。央视录像尚未通过实际播放验收；B站经典整场录像仍待专项核验，暂不加入。旧版双源接口保持不变。GitHub 代理仅用于配置、脚本和索引，不转发媒体。


央视本地验收修复：区分媒体字段缺失、HTTP 协议、CDN 来源未核验及格式问题，兼容明确的嵌套 HLS 字段和外层空白；错误信息只展示协议、域名和原因，不展示临时地址。单次元数据报告见 data/cctv-metadata-audit.json。


### 手机实测 HLS 域名修复

最新聚合配置仍是 v1-all-proxy.json。为避免客户端或第三方代理缓存旧配置，新增独立刷新入口： https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-all-r1-proxy.json 。其中央视模块固定到经实际元数据确认的域名修复提交，其余站源不变。实际媒体可达性仍未确认。


### R2 手机实测修复入口

新增手机实际返回的央视 CDN 精确域名 hls.cntv.lxdns.com，并修复清单重定向相对路径。聚合入口：https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/v1-all-r2-proxy.json 。不替换上游地址或尝试规避访问限制。R2 仍需设备实际媒体验收，B站和官网站源不变。
