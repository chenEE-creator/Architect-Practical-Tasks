# 架构师实战任务

| 目录 | 内容 |
| --- | --- |
| [`REQUIREMENTS.md`](REQUIREMENTS.md) | 原始题目（未改动） |
| [`task1-meeting-room/proposal.md`](task1-meeting-room/proposal.md) | 任务一：会议室预约系统方案说明（仅方案，不含代码） |
| [`task2-resumable-download/`](task2-resumable-download/) | 任务二：断点续传 `download(url, save_path)`，含测试与 README |
| [`ai-logs/`](ai-logs/) | AI 对话记录，见其中 README |

任务二快速验证：`cd task2-resumable-download && python3 -m unittest discover -s tests -v`

## 项目展示（任务二）

完整截图见 [`task2-resumable-download/screenshots/`](task2-resumable-download/screenshots/)。

| 中断与续传演示 | 全部测试通过 |
| --- | --- |
| ![中断续传演示](task2-resumable-download/screenshots/02-interrupt-resume-demo.png) | ![单元测试](task2-resumable-download/screenshots/01-unit-tests.png) |
| **`download(url, save_path)` 函数定义** | **调用示例与运行结果** |
| ![download 函数](task2-resumable-download/screenshots/04-download-function.png) | ![调用示例运行](task2-resumable-download/screenshots/07-basic-usage-run.png) |
