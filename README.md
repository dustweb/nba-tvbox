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
