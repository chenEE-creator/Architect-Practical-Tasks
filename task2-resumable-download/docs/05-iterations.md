# 05 迭代记录

版本号对应仓库提交，可用 `git show <提交>` 查看具体改动。

## v0.1 — 首个可用版本（提交 `457ccf3`）

- 实现 `download(url, save_path)`：HTTP Range 续传、`.part` 临时文件、`.part.meta` 元数据、原子重命名。
- 处理：断网、进程被杀、断电尾部损坏（ISS-1）、远端文件变化（ISS-2）、不支持 Range、已下载完未收尾（ISS-3）、连接提前关闭（ISS-4）、可选 SHA-256、`flock` 进程互斥。
- 测试：本地 HTTP 服务 + 故障注入，10 个用例全部通过；提交前修复测试中的 `ResourceWarning`（ISS-5）。
- README：运行步骤与设计说明。

## v0.2 — 文档校正（提交 `6625aae`）

- README 如实写明测试平台（ISS-6），补充"机器重启"的覆盖方式。
- 仓库根目录加入原始题目 `REQUIREMENTS.md`，逐条核对需求。

## v0.3 — 工程化文档（提交 `1453a81`）

- 新增 `docs/`：需求规格、设计与伪代码、问题记录、进度报告、迭代记录。
- 代码与测试无改动。

## v0.4 — 版本化与发布包（提交 `d89de91`）

- 引入版本号：`VERSION` 文件与 `resumable_download.__version__`（均为 `0.4.0`），User-Agent 带版本号。
- 每个版本对应一个提交（见各节标题），发布包均从该提交的 `task2-resumable-download/` 生成。
- 新增 `releases/` 目录：每个版本一个可下载的 zip 包及其 `.sha256` 校验文件。
- 新增 `scripts/make_release.py`：从已提交的 `task2-resumable-download/` 生成发布包，不包含任务一的任何内容。
- 代码逻辑与测试无改动。

## v0.4.1 — 测试截图与演示脚本

- 新增 `scripts/demo_interrupt_resume.py`：演示断网与 `SIGKILL` 后的续传过程（使用本地测试服务器，无需联网）。
- 新增 `screenshots/`：测试运行、中断续传演示、发布包校验的截图，以及对应的原始文本输出（`.txt`）。
- 新增 `scripts/render_terminal.py`：把真实终端输出渲染成 PNG，截图可复现。
- 下载逻辑与测试无改动，按版本规则升修订号。

## v0.4.2 — 函数与调用位置截图（本次）

- 新增 `examples/basic_usage.py`：最简调用 `download(url, save_path)`。
- 新增 `scripts/render_code.py` 与截图 04 ~ 09：`download` 函数定义、续传核心逻辑、调用示例及运行结果、演示脚本和测试中的调用位置。
- `docs/02-design-pseudocode.md` 增加伪代码与源码行号对应表。
- 下载逻辑与测试无改动。

## 版本规则

- 版本号格式 `主.次.修订`。修改下载逻辑或接口升次版本；仅修复缺陷或文档升修订号。
- 发布步骤：改 `VERSION` 与 `__version__` → 更新本文件 → 跑测试 → 提交 → `python3 scripts/make_release.py` → 提交 `releases/`。
- 如需 Git 标签（可选）：`git tag task2-v0.4.0 d89de91 && git push origin --tags`，其他版本同理。

## 后续计划

见 `04-status-report.md` 第 4 节。
