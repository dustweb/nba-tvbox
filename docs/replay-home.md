# 央视近期比赛本地验收（独立测试，不是正式已验证录像源）

云端目前不能验证央视近期长时比赛：媒体返回 HTTP 403，央视官网也明确存在地区播放限制。只在用户本人具有正常观看权限的网络进行普通请求，不部署代理、不转发媒体、不改变地区或认证条件，不尝试绕过拒绝。V1.0正式配置与B站24小时冷却保持不变。

## 电视端直接测试

- GitHub原始配置：https://raw.githubusercontent.com/dustweb/nba-tvbox/main/cctv-replay-test.json
- GH-Proxy：https://gh-proxy.com/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/cctv-replay-test-proxy.json
- GHFast：https://ghfast.top/https://raw.githubusercontent.com/dustweb/nba-tvbox/main/cctv-replay-test-ghfast.json

先备份当前配置。在支持Python Spider的TVBox中导入，选择“央视长时比赛（本地测试）”，进入视频详情后点击“本地验证并播放”。只列目录中具有赛事题名、时长至少70分钟的候选，点击后检查原平台元数据及有限、非加密HLS点播清单，总时长与媒体元数据应在10%（或120秒）内一致。仅使用原平台返回的HTTPS地址及其明确列出的子清单，限定央视官方源和已知央视HLS CDN。未认可的CDN不自动放行。仅清单通过时交给原生播放器；没有下载、代理或网页回退。实际播放需用户确认声音、进度拖动、节目开头与结尾内容。遇到HTTP拒绝或明确受限，停止该次会话继续请求。

优先测试11月28日湖人VS马刺（元数据6179秒）。其余候选见 data/replay-candidates.json。

## 电脑诊断

已有本仓库代码的电脑上执行：

    python replay_home/check.py --team 湖人 --date 2026-11-28 --limit 1

在实际观看网络、原平台正常许可前提下运行。不使用不同地区节点或代理试探权限。输出 replay-local-report.json，只含标题、日期、时长、清单状态和片段数量；不保存媒体地址。清单可达不等于实际解码或完整比赛，电视播放器仍需验收。如果失败，优先使用央视官方客户端或网页正常观看，不能保证第三方播放器支持。

## 其他官方录像路线

NBA官方帮助中心确认近期全场回放需要League Pass，经典比赛通过免费NBA ID观看，均遵守原平台权益。B站球队经典录像专项仍等待已设置冷却期结束。暂不发布没有实际验证资源的正式录像站源。


## P0真实媒体本地抽样

如需区别“清单正常”和“视频数据能解码”，在安装 FFmpeg 的电脑上、使用原平台正常允许观看的实际网络执行：

    python replay_home/check.py --team 湖人 --date 2026-11-28 --limit 1 --decode

仅在有限、明确允许、未加密的 HLS 清单检查通过之后，选取第一个、中间和末尾三个原始 MPEG-TS 分片；各读取不超过4 MiB到内存，并通过仅允许 pipe 协议的 FFmpeg 逐个解码最多12帧。不保存视频或地址、不转发媒体、不访问非允许的上游域名、遇拒绝立即停止。对于 fMP4、字节范围或部分分片布局保守拒绝检测。没有 FFmpeg 时，--decode 会直接退出而不请求上游。报告为 replay-local-report.json。three_segment_decode_ok 只证明三个抽样位置可解码，完整节目仍需真机验收。云端自动化仅执行离线模拟测试，不做真实媒体请求。

B站额外发现骑士2018东决G6及76人2019东部半决赛G3的公开长节目索引信息，尚未获取可靠独立BV号，仅记录待核验候选，不加入自动播放或访问队列。


## 手机实测修复（2026-11-28）

`no_approved_public_hls` 出现在媒体请求前。单次央视官方元数据核验确认湖人对马刺6179秒视频的 `hls_url` 返回 HTTPS 域名 `hls.cntv.cdn20.com`，此前未在白名单中。仅补充这一精确官方返回域名，不放开整个 cdn20.com，不改写原始 URL、查询参数或协议。清单内子清单及分片来源依然校验；实际403仍停止。报告 data/cctv-metadata-audit.json 没有请求媒体。需要用户在正常许可网络重新测试。


## R2 手机实测补充

2026-11-28 21:56 用户设备错误明确显示官方元数据中的 HTTPS CDN 为 hls.cntv.lxdns.com；不同网络获得的原始 CDN 可以不同。仅新增此精确域名，未开放整个 lxdns.com，也不改变上游返回的地址、参数或画质。同时修正允许的清单重定向后相对路径解析。收到403即停止，不尝试替换CDN。当前只有设备元数据选择错误已确认，尚未确认原始清单或视频实际可播放。
