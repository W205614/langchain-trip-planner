# 2026-11-21 构建与安全复核

原始失败发生在 `8816094`。构建依赖安装把编译环境的 glibc 从 Debian `deb13u4` 更新到 `deb13u5`，旧源码下载阶段因此误用基座检查退出。`406a4fe` 将基座检查放回依赖安装之前，并继续验证所有原生源码包的 SHA-256。BusyBox 四项 wget 测试改用同一构建容器内的回环 HTTP 夹具，复验四项通过。

Nginx 升至官方 1.30.7 后，前端扫描从 23 条阻断匹配降至 14 条。PostgreSQL 17.12 的隔离 PostgreSQL 集成测试 8 项通过，备份入口相关 Python 测试 27 项通过。升级后 GitHub 镜像扫描的 47 条 PostgreSQL 版本匹配消失，剩余 14 条对应 OpenSSL 的两个 Alpine 子包。以上数字按扫描匹配条目计数。[原始 CI](https://github.com/W205614/langchain-trip-planner/actions/runs/44894916778) · [Nginx 和 BusyBox 复验](https://github.com/W205614/langchain-trip-planner/actions/runs/44897529825) · [PostgreSQL 复验](https://github.com/W205614/langchain-trip-planner/actions/runs/44898591301)

`1cb652d` 将 Agent 的 glibc 回补迁到 Debian `deb13u5`，保留 LANGUAGE 回补和三个既有强化补丁。OpenSSL 的五项既有修复迁到 Debian 3.5.9 上，并保留相关回归检查。本机探针确认运行层 APT 安装满足新基线及三项锁定安全包的版本约束。新的 OpenSSL 告警单独纳入镜像扫描与发布门禁。

[CodeQL 审查记录](https://github.com/W205614/langchain-trip-planner/blob/0c86911b283ea44f6ffb7882a8b388ba13ca2428/docs/evidence/security-20261121/codeql/source-review.json) 关联四份原始 SARIF。Java 的 11 个结果与既有审查的主源码、规则及 44 条语义数据流一致。Chroma VEX 与发行包评估仅更新经过复核的源码指纹，继续要求现有的漏洞适用性、入口、包版本和 ELF 等检查。正式应用镜像及公开使用入口仍对应 v0.1.7。

最新构建直接执行 Debian u5 的解析器和加载器测试。Debian 已提供前置保护页的测试分配器，移除重复定义后仍执行前置、后置保护页和实际边界检查。OpenSSL 3.5.9 本机重建通过 SONAME、导出符号及运行回归，Agent 镜像回归改用重建所得的三个库文件摘要。完整镜像仍以 GitHub 构建和最终镜像检查为准。

已确认 Alpine `3.5.9-r1` 的 7 个 OpenSSL 漏洞 ID 仍触发镜像阻断。OpenSSL 3.5 分支已合入 CVE-2026-124709、CVE-2026-121482、CVE-2026-107493 和 CVE-2026-35190 的修复，当前 Alpine 稳定包尚未包含这些提交。CVE-2026-107494、CVE-2026-95690 和 CVE-2026-84786 仍待可核验的稳定分支修复。[镜像扫描](https://github.com/W205614/langchain-trip-planner/actions/runs/44900375311) · [OpenSSL 上游版本](https://github.com/openssl/openssl/releases)

预警接收器的精确匹配因两个已签名 Alpine OpenSSL 包从 `3.5.9-r0` 升至 `3.5.9-r1` 而失效。复核从 GitHub 产物读取实际 rootfs 字节，并用签名验证后的官方 APK 离线安装独立确认两个库的 SHA-256。入口、用户、架构、其余 APK 及三个 CPython 回补文件保持旧审查的精确身份。安装回补及隔离 HTTP 回归步骤通过。仅将既有三项实际回补重新绑定当前 APK 和库字节，剩余 5 条 CPython 匹配和 14 条 OpenSSL 包匹配继续阻断。[接收器构建和回归](https://github.com/W205614/langchain-trip-planner/actions/runs/44900375311/job/136834881013) · [原回补依据](../runtime-support-security-20261110/receiver-review.md)

源码 `c824d05` 进一步回补 CVE-2026-124249、CVE-2026-16052 和 CVE-2026-19552。使用固定的 Python 3.13.18 源包进行本机容器构建，六组上游测试实际通过 1,287 项，另有 103 项按上游条件跳过。三个新增模块随 Agent 和预警接收器镜像安装。接收器的门禁逐项要求这些文件的实际 SHA-256，且继续要求原有 APK、架构、运行入口、用户和 ELF 证据。剩余的 OpenSSL、IMAP 和归档命令行告警仍按完整扫描判定。[上游补丁与回归入口](../../../backend/security/cpython-backports/README.md) · [本轮 CodeQL 原始产物](https://github.com/W205614/langchain-trip-planner/actions/runs/44904164558)

在无外部网络的容器中，本机完整 Agent 镜像 `sha256:fc8d496329aba9d5a6d5fd1f7820912f457de2870435a254051473768c654965` 通过 104 项原生包与运行回归。重新绑定了经过这些验证的既有回补和三项新 CPython 修复所需的实际文件字节及精确包版本。

`d229ff7` 的预警接收器通过最终镜像回归。Grype 保留 22 条原始匹配，依据实际文件和签名 APK 身份验证 6 条已回补，余下 16 条阻断，其中 OpenSSL 14 条、CPython 2 条。风险接受为 0。[接收器全严重度扫描](https://github.com/W205614/langchain-trip-planner/actions/runs/44906209325)

复核 `9d2b970` 的 GitHub Agent 原始扫描和镜像证据后，按实际文件重新绑定 7 个已评估 CVE。其中 5 个绑定最终镜像的受限工具清单，另外 2 个分别要求 `nscd` 包及二进制缺失、确切的 amd64 glibc 架构身份。正式 v0.1.7 与本机候选的移除记录均为同样的 114 项，零残留。对照已存档的 GitHub 扫描和镜像证据，43 条匹配符合重新绑定后的原有条件。扫描阈值及原始匹配保留。[GitHub 镜像扫描](https://github.com/W205614/langchain-trip-planner/actions/runs/44906951817) · [Debian nscd 审查](https://security-tracker.debian.org/tracker/CVE-2026-89092) · [Debian Power8 审查](https://security-tracker.debian.org/tracker/CVE-2026-97399)

Debian Agent 的 OpenSSL 候选 `3.5.9-1~deb13u1+trip2` 进一步回补 4 项已合入 OpenSSL 3.5 维护分支的修复。实际 Debian 打包、包安装、SONAME 和导出符号对照通过。完整本机候选 Agent 镜像的 104 项原生包与运行回归均通过。其受限工具清单仍记录相同的 114 项移除，额外复核了 `perl`、`tar`、ncurses 工具等既有评估的精确文件缺失条件。Alpine 镜像及其独立告警继续由全严重度门禁检查。[OpenSSL 补丁与来源](../../../backend/security/openssl-backport/README.md)

本机 `23efed4` Agent 的实际检查确认无 subordinate UID/GID 分配，四个账号分配与映射命令均缺失。CVE-2024-56433 的两条既有配置评估重新绑定完整候选的受限工具清单。新一轮 CodeQL 原始报告继续记录 11 条 Java 匹配，逐一核对 44 条语义数据流，应用原有适用性结论。[CodeQL 原始检查](https://github.com/W205614/langchain-trip-planner/actions/runs/44913023176)

GitHub 的 Docker 构建已通过，四个浏览器失败的 trace 显示未模拟的每日核验请求携带测试令牌到真实后端，触发 401。`d229ff7` 补齐核验响应，并为需要重新安排的历史行程增加真实契约的规划输入夹具。本机对生产前端构建执行五项定向浏览器用例全部通过。[原始构建与浏览器结果](https://github.com/W205614/langchain-trip-planner/actions/runs/44902054043) · [测试夹具修复](https://github.com/W205614/langchain-trip-planner/commit/d229ff78ff96ae775a0b73f581397e9bea161242)
