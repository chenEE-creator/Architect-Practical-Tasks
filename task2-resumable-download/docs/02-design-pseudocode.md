# 02 设计与伪代码

## 1. 磁盘文件

| 文件 | 作用 |
| --- | --- |
| `save_path` | 最终文件，只在完整校验后通过原子重命名出现 |
| `save_path.part` | 下载中的数据 |
| `save_path.part.meta` | JSON：`url`、`etag`、`last_modified`、`total`、`synced`（已 fsync 的字节数） |
| `save_path.part.lock` | 进程互斥锁，成功后删除 |

## 2. 状态流转

```text
[无文件] --首次请求 200--> [下载中 .part] --完整且校验通过--> [完成 save_path]
   ^                          |   ^
   |                    中断  |   | 再次调用：Range 续传 206
   |                          v   |
   +---- 文件变化/不支持Range ---- [已中断 .part + .meta]
```

## 3. 伪代码

```text
function download(url, save_path, sha256?):
    if exists(save_path): return save_path                  # FR-9
    acquire exclusive lock on save_path.part.lock           # NFR-3
    if exists(save_path): return save_path                  # 等锁期间已被别的进程完成

    meta   = load(meta_path)
    offset = 0
    if meta valid and meta.url == url and exists(part):
        offset = min(meta.synced, size(part))               # 只信任已落盘部分 FR-4
        if no usable validator (strong ETag or Last-Modified):
            offset = 0                                      # 无法证明远端未变
    if offset == 0: delete part, meta

    repeat at most 2 times:
        headers = {Accept-Encoding: identity}
        if offset > 0:
            headers.Range    = "bytes=" + offset + "-"
            headers.If-Range = meta.etag or meta.last_modified   # FR-6

        resp = HTTP GET url with headers
        case resp.status:
            416 and Content-Range total == offset:          # FR-8
                finalize(); return
            416:
                delete part, meta; offset = 0; continue
            206 and offset > 0:
                if Content-Range start != offset or ETag changed:
                    delete part, meta; offset = 0; continue
                total = Content-Range total
            200:                                            # 首次 / 不支持 Range / 文件已变 FR-7
                offset = 0
                total  = Content-Length
                meta   = {url, etag, last_modified, total, synced: 0}
            other:
                raise DownloadError

        stream(resp, offset, total)
        finalize(); return
    raise DownloadError

function stream(resp, offset, total):
    open part (truncate to offset, seek to offset)
    write meta(synced = offset)
    written = offset
    try:
        for chunk in resp:
            write chunk; written += len(chunk)
            every sync_every bytes:
                fsync(part); meta.synced = written; atomic write meta   # NFR-2
    on any exception:
        best effort: fsync + record progress; re-raise                  # FR-2
    fsync + record progress
    if total known and written < total: raise IncompleteDownload
    if total known and written > total: delete part, meta; raise

function finalize():
    if sha256 given and sha256(part) != sha256:
        delete part, meta; raise ChecksumMismatch           # FR-5
    fsync(part)
    atomic rename part -> save_path; fsync(directory)       # NFR-1
    delete meta
```

## 4. 伪代码与源码对应

| 伪代码 | 源码 |
| --- | --- |
| `function download` | `resumable_download.py:117` `download()` |
| 读取元数据、计算 offset、请求与状态码分支 | `resumable_download.py:152` `_run()` |
| `function stream` | `resumable_download.py:225` `_stream()` |
| `function finalize` | `resumable_download.py` `_finalize()` |
| 调用方 | `examples/basic_usage.py`、`scripts/demo_interrupt_resume.py`、`tests/test_download.py` |

截图见 `screenshots/04` ~ `09`。

## 5. 关键取舍

| 决策 | 备选 | 选择理由 |
| --- | --- | --- |
| 续传偏移取 `meta.synced` 而非文件大小 | 直接用 `.part` 大小 | 断电后文件尾可能是零或垃圾；多下 ≤1 MiB 换正确性 |
| `If-Range` + 校验 ETag | 只发 Range | 防止远端更新后新旧内容拼接 |
| 无验证器则从头下 | 冒险续传 | 正确性优先 |
| 不内置自动重试 | 内置重试 / 退避 | 原题要求"再次调用时续传"；重试策略留给调用方，行为可预测 |
| 单连接顺序下载 | 多线程分块 | 状态简单，元数据只需一个偏移 |
| `Accept-Encoding: identity` | 允许 gzip | 压缩会使字节偏移与文件内容不一致 |
