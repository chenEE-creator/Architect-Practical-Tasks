# 任务二：可断点续传的 `download(url, save_path)`

纯 Python 标准库实现，无第三方依赖。需要 Python 3.9+（测试用到 `random.randbytes`），实际在 Linux + Python 3.13 上跑通；macOS 同为 POSIX，应可直接运行；Windows 上没有进程互斥锁，且 `SIGKILL` 用例未验证。

```python
from resumable_download import download
download("https://example.com/big.iso", "/data/big.iso")            # 被打断后，同样的参数再调用一次即可续传
download(url, path, sha256="<hex>")                                  # 可选：校验最终内容
```

## 版本与发布包

当前版本见 [`VERSION`](VERSION)（代码中为 `resumable_download.__version__`），变更见 [迭代记录](docs/05-iterations.md)。

[`releases/`](releases/) 下为各版本的 zip 包（只含任务二），可直接下载解压运行：

```bash
cd task2-resumable-download/releases
sha256sum -c resumable-download-v0.4.2.zip.sha256     # 校验包完整
unzip resumable-download-v0.4.2.zip && cd resumable-download-v0.4.2
python3 -m unittest discover -s tests -v
```

重新打包：`python3 scripts/make_release.py`（基于已提交内容；旧版本用 `python3 scripts/make_release.py <提交> --version x.y.z`）。

## 函数实现与调用位置

伪代码见 [docs/02-design-pseudocode.md](docs/02-design-pseudocode.md)。下列截图由源码直接渲染（`scripts/render_code.py`），左侧为真实行号。

| 位置 | 说明 |
| --- | --- |
| `resumable_download.py:117` | `download(url, save_path)` 入口 |
| `resumable_download.py:152` | `_run`：续传核心逻辑（Range / If-Range / 200 / 206 / 416 处理） |
| `examples/basic_usage.py:13` | 最简调用：`download(url, save_path)` |
| `scripts/demo_interrupt_resume.py:41,47,67` | 中断后再次调用续传 |
| `tests/test_download.py` | 各测试用例中的调用 |

**函数定义 `download(url, save_path)`**

![download 函数](screenshots/04-download-function.png)

**续传核心逻辑 `_run`**

![核心逻辑](screenshots/05-download-core-logic.png)

**调用示例 `examples/basic_usage.py`**

![调用示例](screenshots/06-call-site-basic-usage.png)

**调用示例运行结果**（用 `python3 -m http.server` 提供文件，下载后 SHA-256 与源文件一致）

![调用示例运行](screenshots/07-basic-usage-run.png)

**演示脚本中的调用：中断 → 再次以相同参数调用 → 续传**

![演示脚本调用](screenshots/08-call-sites-demo.png)

**测试中的调用：断网续传与进程被杀续传**

![测试调用](screenshots/09-call-sites-tests.png)

## 测试截图

以下截图由真实运行输出渲染（`scripts/render_terminal.py`），原始文本见 [`screenshots/`](screenshots/) 下同名 `.txt`。

**1. 全部测试用例（10/10 通过）**

![单元测试](screenshots/01-unit-tests.png)

**2. 中断与续传演示**（`python3 scripts/demo_interrupt_resume.py`）：断网后从 1,500,000 字节续传；进程被 `SIGKILL` 后从已落盘偏移续传，两次 SHA-256 均与原文件一致。

![中断续传演示](screenshots/02-interrupt-resume-demo.png)

**3. 发布包校验**：校验 zip 的 SHA-256，解压后在包内跑测试。

![发布包校验](screenshots/03-release-verify.png)

## 工程文档

| 文档 | 内容 |
| --- | --- |
| [docs/01-requirements.md](docs/01-requirements.md) | 需求规格（功能 / 非功能需求、验收用例、范围外） |
| [docs/02-design-pseudocode.md](docs/02-design-pseudocode.md) | 设计、状态流转与伪代码、关键取舍 |
| [docs/03-issue-log.md](docs/03-issue-log.md) | 问题记录与已知限制 |
| [docs/04-status-report.md](docs/04-status-report.md) | 进度状态报告 |
| [docs/05-iterations.md](docs/05-iterations.md) | 迭代记录 |

## 本地运行与验证

```bash
cd task2-resumable-download
python3 -m unittest discover -s tests -v      # 约 6 秒，10 个用例
# 也可以：python3 -m pytest tests
```

测试在本机起一个支持 Range / If-Range / ETag 的 HTTP 服务（`tests/support.py`），并能注入故障：

| 用例 | 模拟的场景 | 验证点 |
| --- | --- | --- |
| `test_connection_drop_then_resume` | 服务端发到一半直接断开连接 | 第一次调用报错且不产生最终文件；第二次发出 `Range: bytes=<已保存字节数>-`，结果与原文件一致 |
| `test_repeated_drops_eventually_complete` | 连续多次断网 | 多次重试后文件完整 |
| `test_process_killed_then_resume` | 子进程下载中途被 `SIGKILL` | 留下 `.part`/`.meta`，无最终文件；重新调用从记录的偏移续传，结果正确 |
| `test_untrusted_tail_is_discarded` | 断电：`.part` 末尾有未落盘的垃圾数据 | 只信任已记录的偏移，尾部被截断后续传，结果正确 |
| `test_killed_after_last_byte_before_rename` | 数据已写完、重命名前被杀 | 服务端返回 416，直接收尾完成 |
| `test_server_without_range_support_restarts` | 服务端不支持 Range（返回 200） | 从头重下，结果正确 |
| `test_remote_file_changed_restarts` | 续传前远端文件已更新（ETag 变化） | `If-Range` 失败，从头重下，不会新旧内容混合 |
| `test_checksum_ok_and_mismatch` | SHA-256 校验 | 不匹配时抛 `ChecksumMismatch` 并清理残留 |
| `test_existing_file_is_not_downloaded_again` / `test_plain_download` | 幂等 / 正常路径 | 已有文件不再发请求 |

机器重启无法在单元测试里真实触发：重启后磁盘上的状态与"进程被杀"相同，唯一区别是未 fsync 的尾部可能丢失或损坏，这由 `test_untrusted_tail_is_discarded` 覆盖。

## 设计说明

**流程**：数据先写入 `save_path.part`，进度和远端标识写入 `save_path.part.meta`（JSON：url、ETag、Last-Modified、总大小、已落盘偏移）。再次调用时读取元数据，发送 `Range: bytes=<偏移>-` 和 `If-Range: <ETag 或 Last-Modified>`，追加写入。完成后校验大小（及可选 SHA-256），`fsync` 后用 `os.replace` 原子重命名为 `save_path`，再删除元数据。因此 `save_path` 要么不存在，要么一定是完整文件。

**取舍与注意事项**

- **只信任"已 fsync 且已记录"的偏移。** 每下载约 1 MiB 执行 `fsync` 并原子更新元数据。进程被杀时内核页缓存仍会落盘，而断电可能使文件尾部出现零或垃圾，所以续传时按元数据偏移截断 `.part`，宁可多下一点，也不拼进坏数据。代价是最多重下约 1 MiB。
- **`If-Range` 防止新旧版本混合。** 远端文件变了，服务端会返回 200 整个新文件，此时丢弃旧数据重新开始。同时再校验 `Content-Range` 的起点和 ETag。
- **无法证明文件未变就不续传。** 如果首次响应既没有 ETag 也没有 Last-Modified，就没有安全的续传依据，下次会从头下载。弱 ETag（`W/`）不能用于 `If-Range`，改用 Last-Modified。
- **服务端不支持 Range**（返回 200）则自动从头下载，保证正确性优先。
- **完整性**：默认通过 Content-Length/Content-Range 总大小判断是否被截断（短读会抛 `IncompleteDownload` 并保留进度）。大小一致不等于内容正确，要抵御服务端损坏或中间人，请传 `sha256`。
- 请求带 `Accept-Encoding: identity`，避免服务端压缩导致字节偏移与文件内容对不上。
- **并发**：用 `flock` 文件锁防止两个进程写同一个 `.part`（进程被杀时锁自动释放）；Windows 上不加锁。
- **已存在的 `save_path` 视为已完成**，不会再次请求或覆盖。如需更新，请先删除该文件。
- **错误处理**：中断以异常形式抛出（`URLError`、`IncompleteDownload` 等），由调用方决定是否重试；函数本身不做自动重试/退避，保持行为简单可预测。
- 未做的事（有意取舍）：多线程分块并行下载、限速、进度回调、代理/鉴权定制，均可在 `urllib` 请求处扩展。
