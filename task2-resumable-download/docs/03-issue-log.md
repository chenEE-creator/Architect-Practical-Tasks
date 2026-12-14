# 03 问题记录

记录开发过程中实际发现的问题和已知限制。状态：已解决 / 已知限制 / 待办。

| 编号 | 日期 | 类型 | 描述 | 处理 | 状态 |
| --- | --- | --- | --- | --- | --- |
| ISS-1 | 2026-12-14 | 设计风险 | 进程被杀后 `.part` 大小可信，但断电后文件尾部可能是未落盘的零或垃圾，直接按文件大小续传会拼入坏数据 | 引入 `synced` 偏移：每 1 MiB `fsync` 后记录，续传时截断到该偏移；新增用例 `test_untrusted_tail_is_discarded` | 已解决 |
| ISS-2 | 2026-12-14 | 设计风险 | 远端文件更新后续传会得到新旧混合的文件 | 请求带 `If-Range`，响应再校验 `Content-Range` 起点和 ETag；新增用例 `test_remote_file_changed_restarts` | 已解决 |
| ISS-3 | 2026-12-14 | 边界情况 | 最后一个字节写完、重命名之前被杀，再次请求 `Range: bytes=<总长>-` 会得到 416 | 416 且 `Content-Range: bytes */<总长>` 等于本地偏移时直接收尾；新增用例 `test_killed_after_last_byte_before_rename` | 已解决 |
| ISS-4 | 2026-12-14 | 边界情况 | Python `http.client` 在连接提前关闭时 `read(n)` 静默返回空，不抛异常 | 读完后比对已写字节与总长，不足则抛 `IncompleteDownload` 并保留进度 | 已解决 |
| ISS-5 | 2026-12-14 | 测试质量 | `SIGKILL` 用例读取元数据时未关闭文件，产生 `ResourceWarning` | 改用 `with open(...)`；用 `-W error::ResourceWarning` 复跑通过 | 已解决 |
| ISS-6 | 2026-12-14 | 文档 | README 写了"Linux/macOS 验证"，实际只在 Linux + Python 3.13 跑过 | README 改为如实说明 | 已解决 |
| ISS-7 | 2026-12-14 | 已知限制 | Windows 无 `fcntl`，不加进程锁；`SIGKILL` 用例未在 Windows 验证 | README 已注明 | 已知限制 |
| ISS-8 | 2026-12-14 | 已知限制 | 首次响应既无强 ETag 也无 Last-Modified 时无法安全续传，每次从头下载 | 有意取舍（正确性优先），README 已注明 | 已知限制 |
| ISS-9 | 2026-12-14 | 已知限制 | 默认只按长度判断完整；服务端返回长度正确但内容错误时检测不到 | 提供可选 `sha256` 参数 | 已知限制 |
| ISS-10 | 2026-12-14 | 已知限制 | `save_path` 已存在即视为完成，即使是旧版本 | 有意取舍，需要更新时先删除文件 | 已知限制 |
| ISS-11 | 2026-12-14 | 待办 | 机器重启只能模拟（构造损坏尾部），无法在单测中真实触发 | 如需更强验证，可在虚拟机中做断电演练 | 待办 |
