# Changelog

HY2 AIO 的版本变更记录，按 GitHub Releases 时间倒序整理。

## v2.1.3 (2026-12-13)

### 新功能
- **Xray 启用 StatsService 流量统计**：`app/rebuild_xray.py` 新增 `stats`、本机回环 `api`（默认 `127.0.0.1:10085`，自动避让已占端口并支持 `XRAY_API_PORT` 覆盖）与 level `0` 用户统计开关。
- **后端合并采集 VLESS 流量与在线状态**：`collect()` 新增 `xray api statsquery` / `statsonlineiplist` 采集并独立维护 `hy2-xray.service` 重启基线，合并计入月/历史统计、CSV 与 7 天趋势图。

### Bug 修复
- **紧急修复 VLESS 流量未计入用户监控**：彻底补齐 VLESS 节点流量、在线设备数与客户端 IP 统计，并新增 `tests/test_vless_traffic.py` 回归测试。

## v2.1.2 (2026-12-06)

### Bug 修复
- **修复 iOS App Store「无法连接」**：双端同源规则集新增 `geosite-apple-cn`（`.mrs` / `.srs`，纳入 VPS `/rules/*` 同源缓存）并补充 `apps.apple.com` / `itunes.apple.com` / `mzstatic.com` / `ampaeservices.com` / `gc.apple.com` 直连与本地 DNS。
- **修正 sing-box 1.12+ `HTTPS/SVCB` DNS 规则**：由 `action: "reject"` 改为 `action: "predefined", rcode: "NOERROR"`，避免干扰 iOS `mDNSResponder` 回退。

## v2.1.1 (2026-11-27)

### Bug 修复
- **紧急修复 Caddy 2 配置校验失败**：移除 `v2.1.0` 中 `handle /rules/*` 块内嵌套的 `@rules_cached` 命名匹配器，消除 `unrecognized directive` 升级中断与订阅失效问题。
- **统一 `/rules/*` 反向代理至后端 `send_ruleset`**：自带磁盘缓存直读、多源按需回源与离线 302 兜底，兼容全部 Caddy 2 版本。

## v2.1.0 (2026-11-27)

### 新功能
- **Clash / sing-box 1:1 同源规则集**：Clash 全面切换为 4 组 MetaCubeX `.mrs` 二进制规则集（`geosite-private` / `geosite-cn` / `geosite-geolocation-!cn` / `geoip-cn`），淘汰裁剪版 `geosite-lite.dat`。
- **VPS 本机 Caddy `/rules/*` 同源规则缓存分发**：受信 HTTPS 域名下订阅直接指向本机规则缓存（多源按需回源 + 离线 302 兜底），避免国内首启拉取 jsDelivr 失败。
- **sing-box 多版本客户端自适应兼容**：按 `User-Agent` / `?sbver=` 自动在 `1.14+`、`1.12~1.13` 与 `1.11` 配置格式间切换，并启用 `experimental.cache_file` 持久化缓存。
- **补齐 Clash `sniffer` 与 TUN 边界对齐**：新增 HTTP / TLS / QUIC 纯 IP 嗅探与 `+.push.apple.com` 跳过；两端统一 `stack: mixed` 并排除 `PUBLIC_IP/32` 防环路。
- **协议开关与订阅联动**：面板关闭 HY2 或 VLESS 后，订阅自动隐藏已停用节点并将存活节点设为默认（保留手动选择）。
- **双内核双向分流验收工具**：`tools/verify-domestic-routing.py` 支持拉起真 `mihomo` 与真 `sing-box` 校验“国内必直连 + 海外必代理”。

### Bug 修复
- **修复 Clash Fake-IP 黑白名单反写与直连 DNS**：`fake-ip-filter-mode` 改为 `blacklist` 并补齐局域网/NTP/Apple 推送绕过列表；`direct-nameserver` 改用国内纯净 DoH。

## v2.0.1 (2026-11-27) — 修复 VLESS 横幅样式与检查更新先比对哈希

### 新功能
- **检查更新先比对提交哈希**：新增 `POST /upgrade/check`，点击「检查更新」先对比本地版本与远端最新 Release 提交哈希，发现新版本才弹窗展示对比并确认升级。

### Bug 修复
- **修复 VLESS 关闭横幅样式与显隐**：`#vlessOffBanner` 对齐 `class="notice"`，VLESS 正常运行时自动隐藏。

## v2.0.0 (2026-11-27) — 模块化架构重构、防 Reality 盗刷与面板维护升级

### 新功能
- **模块化架构重构**：独立拆出 `web/index.html`、`app/server.py`、`common.py`、`subscription.py`、`activity.py`、`backup_ops.py`、`rebuild_config.py`、`rebuild_xray.py` 与 `lib/network.sh`，全部 22 个模块纳入 `SHA256SUMS` 校验。
- **VLESS (Xray) 独立开关**：服务卡片新增「关闭 VLESS / 开启 VLESS」开关与持久化状态横幅。
- **抽屉维护操作**：功能抽屉新增「检查更新」（异步升级自动刷新）与「重启内核」。

### Bug 修复
- **防 Cloudflare ProxyIP 盗刷安全修复**：默认 Reality 回落站改为 `www.apple.com:443`，老版本升级自动迁移并保留原有密钥与端口。

## v1.8.7 (2026-11-27) — 全仓自检稳定性修复汇总

### Bug 修复
- **修复升级与版本检测**：解决 `AIO_VERSION` 带 commit 后缀导致 release 轨道无法跳过升级及交互菜单误报「可升级」的问题。
- **修复 CLI 与面板端口修改**：补齐范围与 VLESS 冲突校验、端口跳跃切回单端口残留、`PORT_RESULT_FILE` 真实错误回传与本机防火墙放行同步。
- **修复静态资源与依赖自检**：安装与 `repair` 同步复制 `assets/` 到 `modules/`，修复 `hy2 deps fix` 补装后误报缺失与只读体检越权安装。
- **稳定性加固**：用户禁用/删除/轮换改为重载后再踢下线；补齐 `bash hy2.sh cert` 分发；sing-box VLESS 节点 tag 补齐国旗；`localStorage` 异常兜底与 `Escape` 关弹窗。

## v1.8.6 (2026-11-24) — 修 YouTube 完全打不开：DNS 污染（境外域名走代理 DoH）

### Bug 修复
- **修复 YouTube 完全打不开（DNS 污染）**：sing-box `dns.final` 从 `local` 改为经代理的 DoH（`1.1.1.1` / `8.8.8.8`、`detour: proxy`），Clash 境外 nameserver 加 `#PROXY` 后缀，国内域名保持本地 DoH 直连。

## v1.8.5 (2026-11-24) — 修分流：域名规则前置，YouTube 不再走直连超时

### 新功能
- **新增 `geosite-geolocation-!cn` 海外域名规则集**：置于 `geoip-cn` 之前，确保海外域名解析到国内 CDN IP 时仍走代理。

### Bug 修复
- **修复 YouTube 视频起播 5 秒超时**：拆开 `geosite-cn` 与 `geoip-cn` 的 OR 合并规则，改为「国内域名直连 → 海外域名代理 → 纯 IP 兜底直连」。

## v1.8.4 (2026-11-24) — 紧急修复：面板二维码不显示（下载清单漏了 qrcode.min.js）

### Bug 修复
- **紧急修复面板二维码不显示**：在 `hy2.sh` 下载清单补上 `assets/vendor/qrcode.min.js`、`mkdir` 补建目录，并对 `*.js` 增加正文校验防止 CDN 错误页落盘。

## v1.8.3 (2026-11-24) — 紧急修复：新装机依赖自检中断（bad substitution）

### Bug 修复
- **紧急修复新装机依赖自检中断**：修正 `lib/deps.sh` 中 `${#PANEL_VENDOR_FILES[@]:-0}` 的 bash `bad substitution` 语法错误，改为先判存在性再取数组长度。

## v1.8.2 (2026-11-23) — 紧急修复：连无 IPv6 的 WiFi 时 sing-box 下国内 App 转圈

### Bug 修复
- **紧急修复无 IPv6 Wi-Fi 下 sing-box 国内 App 转圈**：sing-box DNS 增加 `strategy: "ipv4_only"`，TUN 移除 IPv6 地址并显式收窄 `mtu: 1400`。

## v1.8.1 (2026-11-22) — 紧急修复：微信图片/视频加载不出来

### 新功能
- **新增 `tools/verify-ip-coverage.py`**：启动真 mihomo 逐个验证国内关键 IP 是否直连。

### Bug 修复
- **紧急修复微信图片/视频加载失败**：补回轻量化 `cn.mrs`（37 KB）IP 段规则，确保微信 CDN 纯 IP 连接直连。

## v1.8.0 (2026-11-21) — 分流架构重构（抖音/抖店/微信国内直连修复）

### 新功能
- **Clash 改用 `GEOSITE,cn`**（11 万条，MetaCubeX 维护、持续更新），替代原 blackmatrix7 远程规则集。上游清单实测漏 `jinritemai.com`（抖店商家端），导致抖店被 `MATCH` 兜底抓到日本代理、明显变慢。现在 geosite 为主力，只对缺口补手写规则（当前仅 1 条：`jinritemai.com`）
- **sing-box 的 Hysteria TLS 不再硬编码 `insecure: true`**：SNI 改用订阅证书域名（`DOMAIN`），`insecure` 按 `CLIENT_INSECURE` 判定。v2rayNG 26.2.6+ 会拒绝「未加密连接」的节点，原配置升级后必弹窗
- **新增自动化验收工具** `tools/verify-domestic-routing.py`：起真 mihomo，逐个访问 22 个关键国内域名（抖店/微信/百度/淘宝/B站/知乎/京东/12306/QQ/阿里/腾讯/头条/西瓜/飞书…），解析命中规则，非 `DIRECT` 即 FAIL。清单在 `tests/test_domestic_coverage.py`，新增域名加一行即可
- **版本号随提交自动变化**：`1.8.0.<提交数>.g<短哈希>`，`upgrade` 写入 config.env，面板不再永远显示同一个号
- 新增 `hy2 hop on|off|show|check`：服务端用 Hysteria 内置 `listen` 范围 + 自动 nft/iptables 重定向，订阅写 `ports` / `hop-interval`，直链写 `mport`。范围必须从 `HY2_PORT` 开始、跨度 ≤2000
- `hy2 hop check` 7 项自检：防火墙工具、`CAP_NET_ADMIN`、进程监听、重定向规则、本机防火墙基准端口、残留 NAT 链，并提示云安全组需放行的 UDP 范围
- 修复：端口跳跃开着时快速重启（间隔 <1 秒）会留下未清理的 NAT 链，下次 `iptables -N` 撞名 FATAL（`Chain already exists`），服务起不来、面板报 `traffic API Connection refused`。现在 `hy2 restart` 先停服务 → 清 `HYSTERIA-PR-*` / `hysteria_*` 残留 → 再启动
- 修复：`hop on` / `hop range` 的自动回滚形同虚设 —— restart 失败返回非零，`set -Eeuo pipefail` 就地退出，回滚判断永远执行不到。现把调用兜住并纳入回滚条件
- 修复：范围只有两个端口时（如 `8443-8444`）自检 5/6 必定误报「没找到重定向规则」
- 修复：代理端口 65535 时 `hop on` 抛「结束端口必须大于开始端口」，改为明确提示先改小端口

### Bug 修复
- **geosite 用 lite 版**（`geosite-lite.dat`，176KB，CN 分类记录数与全量 4.3MB 版一致）。全量 `geoip.dat` 6.5MB，国内网络 30 秒只能拉 620KB，mihomo 会卡在 `Can't find GeoIP.dat` 起不来 —— 已移除 `GEOIP,CN`，只依赖 geosite
- **sing-box 补国内分流**：新增 `geosite-cn` + `geoip-cn` rule-set（jsdelivr 镜像），rules 顺序 `sniff → hijack-dns → 私有网段直连 → 国内直连 → 其余走代理`。修复 iOS sing-box 导入后微信发不出图片（图片走国内 CDN 通道被 tun 全量代理，文本走长连接所以正常 —— sing-box issue #2492 的已知问题）
- **`hy2.sh` 默认 tag 从 v1.7.3 → v1.8.0**（v1.7.3 / v1.7.4 都不含本次分流修复，新机器装旧版会直接踩坑）
- 修复：面板永久卡在「正在读取数据」 —— 逐行编辑改版时删了 HTML 元素但 JS 绑定区残留一行死绑定，在 null 上赋值抛 TypeError，整个 `<script>` 中断，末尾的 `load()` 永远不执行。现删除死绑定并新增静态扫描测试
- 修复：`load()` 失败后永久卡死 —— 加指数退避自动重试（2s/4s/8s/16s/30s，最多 5 次）
- 修复：面板 CPU 长期显示 0% —— 固定 120ms 采样窗口在小机上分辨率不足，改为「两次采集之间的增量」（60s 窗口 = 6000 jiffies/核，分辨率提高约 500 倍）
- 修复：访问站点表长域名被挤成竖排单字，改为单行 + `ellipsis` + 点击展开详情
- 修复：归属地查询失败被永久缓存（一次抖动国旗一直不出现），现失败只记 1 小时
- 新增 `POST /kick`：禁用 / 删除 / 轮换密钥时把该用户现有连接踢掉。Hysteria 的 userpass 只在建连时校验，原先不断线就能一直用（**真实漏洞**）
- 修复：Hysteria 重启后用户流量少算 —— per-user 计数器从 0 重来，实测能少算 80%+。现用 `/proc/<pid>/stat` 的 `starttime` + PID 判断进程是否换过

### 其他变更
- **geox-url 走 jsdelivr 镜像**：`raw.githubusercontent.com` 在国内拉不动
- **Clash DNS 改国内优先**：`nameserver` 用 doh.pub / alidns，`nameserver-policy` 里 `geosite:cn` 走国内 DoH，`direct-nameserver: system`。原配置只有 1.1.1.1/8.8.8.8（全境外），fake-ip 模式下国内 CDN 被解析到境外节点，即使规则直连也在绕远
- **订阅里不再写解释性注释**：给用户的 YAML 是纯配置
- 精简基础安装清单：去掉从未被调用的 `jq`，也不再预装 ufw/firewalld/fail2ban/nftables/iptables
- 端口设置改为**逐行独立编辑**：每行有自己的「编辑 / 取消 / 应用」，打开都锁定，改哪行点哪行
- 面板刷新 60 秒 → 10 秒（切后台不拉），标「数据 N 秒前」，CPU 负载旁补核数

## v1.7.3 (2026-10-10)

### Bug 修复
- **新增：订阅与直链的节点名自动带上国旗**（如 `🇸🇬 HY2-用户名`、`🇸🇬 hy2超时备用临时节点`）。按服务器公网 IP 自动识别归属地（ipwho.is / ip.sb / freeipapi 三个源兜底，结果缓存），两个节点同属一台服务器、同一个旗；识别失败保持原名不硬加。识别不准时在 `/etc/hy2-aio/config.env` 加一行 `COUNTRY_CODE=SG`（ISO 国家码）后 `hy2 restart` 即可固定；Clash 客户端重新拉一次订阅生效
- **修复：v1.7.2 卸载后重新安装，Hysteria 无法启动**（systemd 报 `Failed at step CHDIR`）。原因：官方 Hysteria 安装脚本的服务单元把 `WorkingDirectory=~`（hysteria 系统用户的家目录）作为工作目录，而 v1.7.2 把 hysteria 用户的创建提前到了 Hysteria 安装之前，用户家目录变成 `/nonexistent`，服务启动时切换不到工作目录直接退出。现在 hysteria 用户家目录统一为 `/var/lib/hysteria`；安装与 repair 都会自动检测并修正坏家目录（`/nonexistent` 等），并把目录建好。**已经中招的机器不用重装**，执行下方升级命令即可修复
- **修复：安装中途失败后重跑 `bash hy2.sh install`，直接报「HY2 AIO 已安装」退出**，而提示要执行的 `hy2` 命令根本不存在，进退两难。原因：`config.env` 在安装开头就落盘（为了失败后可续装），但 `hy2` 命令行入口在安装最末尾才安装，服务启动一失败就既不能重新 install、也没有 `hy2 repair` 可用。现在：`hy2` 命令改为在服务启动**之前**安装，服务起不来时 `hy2 repair` / `hy2 restart` 依然可用；重跑 `install` 时若检测到上次没装完（缺少 hy2 命令），会**自动续装**（修复配置、补齐组件、拉起服务）而不是直接拒绝。想全新安装先 `hy2 uninstall`。完整安装后重复执行 `install` 仍会拒绝覆盖，保护现有配置
- **新增：「重新申请证书」**（管理菜单选项 25 / 命令 `hy2 cert`）。安装完成但面板、订阅的 HTTPS 证书没签下来时（AWS 等云机安全组未放行 TCP 80、ACME 验证超时很常见），不必重装：进管理菜单选 25，或执行 `sudo hy2 cert`。命令会先自检本机 80 端口监听情况，清掉该域名的失败签发状态与本地自签兜底证书，重启 Caddy 触发重新向 CA 申请，并轮询约 1 分钟检查结果——成功打印证书签发者与有效期；仍失败则输出常见原因（云安全组未放行 TCP 80、域名未解析到本机公网 IP、面板端口被占用）并附 Caddy 日志

## v1.7.2 (2026-10-10)

### Bug 修复
- `HY2_PURGE=1` 两段式已废弃，卸载默认即完全删除（保留该变量仅为兼容旧脚本）
- **不可恢复**：要保留用户/流量数据请先执行 `hy2 backup`

## v1.7.1 (2026-10-10)

### Bug 修复
- **Caddy 软件源挂掉不再中断安装**：Cloudsmith 仓库返回 402/不可达时，自动禁用坏源并改试系统仓库，最终兜底官方二进制（SHA256 校验）。此前安装会在 Caddy 一步直接中断
- **安装失败可续装**：`config.env` 改为在安装开头落盘，任意一步失败后直接执行 repair 即可接续，不再需要重跑安装向导
- **repair 自动补齐缺失组件**：缺 Hysteria / Xray / Caddy 时自动补装（已装则跳过）

## v1.7.0 (2026-10-07)

### 新功能
- 安装向导套餐流量支持 **MB / GB / TB / 无限流量**，先选单位再填数值；无限套餐面板显示「无限 · 不限量」，access.txt 显示「无限流量」
- 面板 API 安全加固：只收 `application/json`、拒绝 `Origin: null`、同源校验补齐隐含端口比较（CSRF 纵深防御）

### Bug 修复
- 修复：hy2-xray 启动前自动回收被残留官方 Xray 占用的 VLESS TCP 端口，不再因端口冲突无限重启
- 修复：升级时 caddy hash-password 报 "Error: EOF"
- 修复：CLI 删用户后保住 state.json 归属权限、同步清掉站点/客户端 IP/流字节残留，不再连带清零全员流量统计
- 修复：state.json 损坏不再静默清零统计，先留副本并在面板报错
- 修复：删用户的统计残留不再被并发采集「复活」
- 修复：users.json 里 disabled 为字符串 "false" 时启用/禁用状态分裂
- 修复：`hy2 on` / 面板开启改用 restart，服务已运行时新配置也立即生效
- 修复：`hy2 rollback` 在脚本/管道中不再静默取消，脚本请用 `HY2_YES=1` 显式确认
- 修复：共享代理出口下升级遇 GitHub 429 / 瞬断自动重试 3 次
- 修复：main 轨道提交未变时跳过升级，不再每次白打回滚快照重启

### 其他变更
- 订阅导入 Clash 的名字不再带反斜杠转义和 `.yaml` 后缀（Clash Verge Rev 重新导入一次订阅即可）
- 订阅头上行/下行与面板方向对齐，客户端显示的流量不再与面板反向
- 面板密码不再出现在进程参数（`ps` 可见），hash-password 改走 stdin

## v1.6.1 (2026-09-20)

### 其他变更
- 维护版本发布（v1.6.1）

## v1.6.0 (2026-09-18)

### 新功能
- 新装会按 CPU 自动安装 [Xray-core](https://github.com/XTLS/Xray-core)（VLESS + Reality + Vision），内核版本 **v26.3.27**
- Clash 订阅里两个节点，需手动选择（不会自动切换）
- 默认与 HY2 同端口号：HY2 走 UDP，VLESS 走 TCP；面板仍占 443

### Bug 修复
- 备用：固定名 **hy2超时备用临时节点**
- 修复：重启 / 安装 / 回滚后 Xray 起不来
- 修复：走代理打开面板时，添删用户可能误报「已存在 / 不存在」

### 其他变更
- 主节点：`HY2-用户名`
- 复制直链一次给出两行：`hysteria2://` 和 `vless://`
- Reality 伪装站固定 `www.cloudflare.com:443`
- `hy2 off` 只关 Hysteria，VLESS 继续可用
- 单独更新内核：`hy2 update` 更新 Hysteria；`hy2 update-xray` 更新 Xray
- `hy2 upgrade` 会同时比对版本号和提交哈希；同一 `v1.6.0` 后来补了提交，也会继续更新

## v1.5.0 (2026-09-17)

### 新功能
- 当前连接默认按合计排序并高亮表头；用户菜单超出视口时内部滚动

### Bug 修复
- 内联 SVG 线框图标，不加载外链图片；修好精灵根标签写错导致图标全空白

### 其他变更
- 全局改成极简仪表盘风格（浅色 / 深色）
- 指标、服务、用户表回到同一页，不再上下大空
- 弹窗按遮罩铺满，不再 98vw 撑出横向滚动
- 中等宽度洞察改为单列；窄屏分别隐藏当前连接和访问站点的对应列
- 数字列与表头右对齐；站点图例拉满；深色饼图中心与卡片同色
- 添加 / 删除 / 启停写完立刻回面板，全量采集放到后台

## v1.4.0 (2026-09-16)

### 新功能
- 每个用户的 `⋯` 菜单增加「流量分析」
- 时段热力、作息曲线、增量趋势、按日用量、上下行结构、工作日/周末、白天/夜间
- 站点构成饼图（按根域名合并）、访问站点条、当前连接表

### Bug 修复
- 侧边抽屉可手动备份；顶栏显示当前版本号（缺失时不显示 `vundefined`）
- 客户端 IP 从真实 journal 行解析，活动表可回填已记住的地址
- 空图表占位被脚本清掉、窄屏把合计列藏掉、顶栏版本 `undefined`
- 流量弹窗中等屏幕 KPI 降列、移动端藏次要列、排序头 `aria-sort`

### 其他变更
- 弹窗拉到接近整屏，图表在上、表格在下，左右双栏
- 从 Hysteria 连接日志解析客户端 IP；短连接从 TCP error 的 `reqAddr` 补站点
- 表格可排序，含目标 IP、端口含义、连接状态、首次/最近访问时间、连接时长
- 没有 5 分钟增量时，作息和工作日图显示空状态，不再画一排全零柱子
- 用户表增加速率模式（BBR / Brutal）和历史累计流量
- 整机用量进度条按百分比变色（绿 → 橙 → 红）

## v1.3.28 (2026-09-12)

### Bug 修复
- 修复：没有可升级版本时，升级提示空值在 `set -e` 下把菜单打死
- 已是最新版或探测失败时，菜单照常列出全部选项

## v1.3.27 (2026-09-12)

### 新功能
- 面板侧栏可导出 Hysteria / 面板 / Caddy 日志，默认最近 24 小时，可选 1 小时或 3 天
- 超过 10000 行只留最新部分（丢掉更早的）；内容与菜单 18 同源

### Bug 修复
- 同一小时内再开菜单用本地缓存，不重复打 GitHub；超时或失败不挡菜单

### 其他变更
- 敲 `hy2` 进菜单时探测 GitHub latest Release；有更新显示「可升级 vX.Y.Z（hy2 upgrade）」

## v1.3.26 (2026-09-11)

### 新功能
- 新增 `hy2 panel` / 菜单 23 查看面板账号和密码

### 其他变更
- 安装/升级结束显示 Welcome HY2 作者横幅与开源地址
- 首次安装直接打印面板账号和密码

## v1.3.25 (2026-09-11)

### 新功能
- Clash 订阅默认规则分流：国内域名/IP 直连，其余走 HY2（blackmatrix7 China + MetaCubeX CN IP）

### 其他变更
- `hy2 upgrade` 本机版本已是 latest 时跳过，不再重复拉取模块
- 兼容旧 Clash 订阅 URL（无 `/s/` 前缀）

## v1.3.24 (2026-08-13)

### 新功能
- 面板与 CLI 增加 Hysteria 开/关（`hy2 on` / `hy2 off`）；全员禁用自动关服，不再写隐藏占位账号

### 其他变更
- 关闭时面板显示「已关闭」，不再因统计口 Connection refused 刷红条
- `hy2 restart` 先等统计口就绪再拉后端
- `hy2 upgrade` 绕过 GitHub raw CDN 缓存，避免刚推完仍拉到旧模块

## v1.3.23 (2026-08-13)

### Bug 修复
- 自动备份只打包必需文件，避免目录里读不了的残留导致整次失败
- tar 报错显示真正原因；失败后一小时再试

### 其他变更
- 升级日志改为「当前版本 → 目标版本」
- 面板错误条可关闭，同一条关掉后不会反复跳出

## v1.3.22 (2026-08-13)

### Bug 修复
- 修复：`write_caddy` 给只读的 `BACKEND_HOST`/`BACKEND_PORT` 赋值，导致 `hy2 upgrade` 在生成站点配置时退出

### 其他变更
- `hy2 restart` 会先 `systemctl daemon-reload`

## v1.3.21 (2026-08-13)

### 新功能
- 回滚快照补齐 Caddy 片段、reload unit 与 hy2 CLI；归档改到 root-only 目录并校验成员

### Bug 修复
- 备份失败不再报成功；校验归档必含私钥等关键文件，去掉重复打包
- 面板与 CLI 用户修改改为跨进程锁 + 失败回滚
- 安装前检查面板/统计/后端端口冲突与真实占用
- 用户流量改为增量统计，避免 Hysteria 清零后崩溃丢数；删用户同步清理模式与历史状态

### 其他变更
- fail2ban 按 Caddy JSON 访问日志匹配面板 401
- 非 Debian 安装尊重系统包提供的 Caddy 路径与 unit
- 管理面板强制 HTTPS，拒绝端口 80
- Caddy 旧站点检测改为域名字面量匹配，避免误覆盖近似站点
- 卸载会清掉站点片段、reload unit、fail2ban 与 sysctl；`HY2_PURGE=1` 可删数据
- `hy2 upgrade` 始终按仓库参数链拉远程模块，不再误用仓库旁边的旧 `lib/`

## v1.3.20 (2026-08-12)

### Bug 修复
- Hysteria 目录不可写时给出明确修复命令

### 其他变更
- `/etc/hy2-aio` → `0770`（后端可写 users.json）
- `/etc/hysteria` → `2770`（后端可重建 config）
- `config.yaml` → `0660`（组内可写，不再被装回 0640）
- 安装结束强制纠权限，避免装完面板又不能加用户

## v1.3.19 (2026-08-12)

### Bug 修复
- 权限错误、Hysteria 重启超时等返回具体原因，不再一律「内部错误」

### 其他变更
- 面板后端启动自检可写目录（`/etc/hy2-aio`、`/etc/hysteria`、面板/状态目录等）
- `repair` 强制纠正配置目录权限

## v1.3.18 (2026-08-12)

### Bug 修复
- 修复：`/etc/hy2-aio` 安装时误设为 `0750`，面板无法创建 `users.json.tmp`（Permission denied → 内部错误）

## v1.3.17 (2026-08-12)

### Bug 修复
- 修复：安装向导提示文字污染 HY2_PORT/OBFS_ENABLED，导致 config.env 非法行

## v1.3.16 (2026-08-12)

### 新功能
- 重构交互菜单（维护 / 账号 / 功能分组）
- 菜单补齐：升级、repair、回滚、用户列表；安装项不再误调缺失函数

### 其他变更
- 缺命令时提示先 `hy2 upgrade`，避免旧版 `command not found`

## v1.3.15 (2026-08-12)

### Bug 修复
- 修复：菜单选「1) 安装」报 `install_stack: command not found`

## v1.3.14 (2026-08-12)

### 新功能
- `hy2 restart` 前自动纠正 `/etc/hysteria` 权限

### Bug 修复
- 修复：面板后端重写 `config.yaml` 后属主不对，Hysteria 报 `permission denied`

## v1.3.13 (2026-08-12)

### 新功能
- 支持 `hy2 -help`

### 其他变更
- CLI 安装到 `/usr/local/bin/hy2`（普通用户 PATH 也能找到；仍提示需 root）
- 帮助文案不再写死 `sudo`；已是 root 可直接 `hy2`

## v1.3.12 (2026-08-12)

### 新功能
- 新增：`sudo hy2 upgrade` 自动拉取 GitHub 最新 Release 并 repair

### Bug 修复
- 修复：已安装环境下 `bash hy2.sh repair` 误从家目录拷贝 `lib/*`（`cp: cannot stat`）

### 其他变更
- `repair` / `upgrade` 在仅有单文件 `hy2.sh` 时始终按版本重新拉取模块

## v1.3.11 (2026-08-12)

### Bug 修复
- 修复：用户「⋯」更多菜单被表格裁切遮挡

### 其他变更
- 靠近页面底部时菜单改为向上展开

## v1.3.10 (2026-08-12)

### 其他变更
- 面板用户状态显示「最后在线」时间（浏览器本地时区）

## v1.3.9 (2026-08-12)

### Bug 修复
- 修复：Caddy 无法读取 `/etc/caddy/hy2-aio.caddy`（脚本 umask 077 写成 0600，触发 permission denied）
- repair 提前安装 `hy2` 命令，避免 Caddy 失败后命令不存在

## v1.3.8 (2026-08-12)

### Bug 修复
- 修复：SHA256SUMS 在 Windows 下 CRLF 导致 repair 校验失败（`SHA256SUMS 中缺少：lib/core.sh`）

### 其他变更
- fetch_modules 兼容 CRLF 校验文件

## v1.3.7 (2026-08-12)

### Bug 修复
- 修复：只下载 hy2.sh 时 repair 无法拉模块 / 装不上 hy2 命令

### 其他变更
- repair 会同步安装 modules/ 与 /usr/local/sbin/hy2

## v1.3.6 (2026-08-12)

### 新功能
- 混淆可开关：hy2 obfs on|off|show（默认开）
- 代理 UDP 默认 8443

### 其他变更
- 中文分步安装向导：一路回车即可装完
- Clash 订阅 keepalive 5s；服务端 QUIC 保活

## v1.3.5 (2026-08-12)

### 其他变更
- 管理后台风格：右侧抽屉菜单、用户表、`⋯` 操作菜单
- 备注显示为 `用户名 (备注)`，编辑时弹窗
- 用户表显示上行 / 下行 / 合计
- 订阅/面板 URL 自定义端口保持 HTTPS（与升级前一致）
- README 精简，版本说明见 Releases

## v1.3.4 (2026-08-12)

### 新功能
- 流量语义：面板整机流量对齐云厂商套餐；Clash 订阅与面板顶部同源
- 远程安装默认 pin `v1.3.4` 并用 `SHA256SUMS` 校验模块

### 其他变更
- 安全加固：凭据不再写入 data.json/Web 备份；内部 API 鉴权；后端降权；供应链 checksum
- 面板用户管理：添加/删除/禁用/备注；凭据按需获取
- 面板/订阅限流：后端按 IP 限速；Caddy 访问日志 + fail2ban 防 Basic Auth 暴力破解
- 移除旧单体脚本 `hy2-aio-v1.2.0.sh`
