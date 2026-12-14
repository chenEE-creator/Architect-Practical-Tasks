# 01 需求规格说明

## 1. 背景

实现函数 `download(url, save_path)`，将 `url` 的内容保存到 `save_path`。运行中可能随时被打断，再次以相同参数调用时须从已有进度继续，最终得到完整、正确的文件。（原文见仓库根目录 `REQUIREMENTS.md` 任务二。）

## 2. 功能需求

| 编号 | 需求 | 来源 | 验收方式 |
| --- | --- | --- | --- |
| FR-1 | 下载 `url` 内容并保存到 `save_path` | 原题 | `test_plain_download` |
| FR-2 | 网络断开后，同参数再次调用从断点续传 | 原题 | `test_connection_drop_then_resume`、`test_repeated_drops_eventually_complete` |
| FR-3 | 进程被强行结束后可续传 | 原题 | `test_process_killed_then_resume`（真实 `SIGKILL` 子进程） |
| FR-4 | 机器重启 / 断电后可续传，且不拼入损坏数据 | 原题 | `test_untrusted_tail_is_discarded`（模拟未落盘尾部） |
| FR-5 | 最终文件完整、正确 | 原题 | 所有用例比对字节；可选 `sha256` 校验（`test_checksum_ok_and_mismatch`） |
| FR-6 | 远端文件在两次调用间变化时，不得新旧内容混合 | 推导 | `test_remote_file_changed_restarts` |
| FR-7 | 服务端不支持 Range 时仍能得到正确文件 | 推导 | `test_server_without_range_support_restarts` |
| FR-8 | 数据已全部下载、仅差收尾时被打断，可直接完成 | 推导 | `test_killed_after_last_byte_before_rename` |
| FR-9 | `save_path` 已存在时视为完成，不重复下载 | 设计决定 | `test_existing_file_is_not_downloaded_again` |

## 3. 非功能需求

| 编号 | 需求 | 实现 |
| --- | --- | --- |
| NFR-1 | `save_path` 任何时刻要么不存在、要么完整 | 临时文件 + `os.replace` 原子重命名 |
| NFR-2 | 断电后最多重下约 1 MiB | 每 1 MiB `fsync` 并记录进度（可配置 `sync_every`） |
| NFR-3 | 同一目标不允许两个进程同时写 | `flock` 文件锁（POSIX） |
| NFR-4 | 无第三方依赖，拉下即可运行 | 仅用 Python 标准库，Python 3.9+ |
| NFR-5 | 测试可在本地离线运行 | 测试内置本地 HTTP 服务与故障注入 |

## 4. 范围外（有意不做）

多线程分块并行、限速、进度回调、自动重试与退避、代理 / 鉴权定制、FTP 等非 HTTP 协议。原因：原题未要求，且会增加状态复杂度；均可在现有结构上扩展。

## 5. 接口

```python
download(url: str, save_path: str, *, sha256: str | None = None,
         chunk_size: int = 65536, sync_every: int = 1048576, timeout: float = 30.0) -> str
```

异常：`DownloadError`（基类）、`IncompleteDownload`（连接提前关闭）、`ChecksumMismatch`；网络层错误原样抛出 `URLError` / `OSError`。被打断时由调用方决定是否重试。
