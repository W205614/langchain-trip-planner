# Agent DNS 解析配置复核

2026-12-13，针对 [CVE-2026-148716](https://www.openwall.com/lists/oss-security/2026/12/12/4)。
[原始扫描](https://github.com/W205614/langchain-trip-planner/actions/runs/49079702811/job/150971769227)
在 Debian 13 的 `libc6` 和 `libc-bin` 各报告一次。[Debian 跟踪页](https://security-tracker.debian.org/tracker/CVE-2026-148716)
仍标为 vulnerable。本次处理仅适用于使用默认启动命令和解析器设置的 Agent，未修补 glibc 二进制文件。

## 触发条件与实测

glibc 在启用 `RES_NOAAAA` 时会进入受影响的 DNS 响应处理分支。Agent 镜像设置
`RES_OPTIONS=-no-aaaa`，利用 [glibc 的减号清除语义](https://sourceware.org/pipermail/glibc-cvs/2024q3/086053.html)
覆盖从 `resolv.conf` 继承的选项，保留正常的 AAAA 查询。Agent 源码没有自行设置该标志。

在已发布的 amd64 Agent 镜像中使用相同的 `2.41-12+deb13u6+trip6`，隔离网络、只读挂载内容为
`options no-aaaa` 的 `/etc/resolv.conf`。在独立 Python 进程调用 `__res_init` 后读取
`__res_state` 的 options。未设置环境变量时为 `0x80002c1`，设置镜像新默认值后为 `0x2c1`。
两次均未发送 DNS 请求。新镜像的原生测试还覆盖先启用再清除标志的情形。

## 适用边界

镜像扫描核对两个包的精确版本、架构、libc 与 libresolv 哈希、Agent 入口源码和唯一的
`RES_OPTIONS=-no-aaaa`。运行约束检查分别核对镜像与实际容器。保留两条原始扫描结果。
不得通过环境文件或运行命令覆盖该选项。若启用其他入口、更改解析器配置或直接设置
`RES_NOAAAA`，本评估失效。上游修复可用时应复核升级。
