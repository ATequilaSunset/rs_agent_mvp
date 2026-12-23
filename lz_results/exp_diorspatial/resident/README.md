# DIOR 上游常驻会话

从项目根目录操作。当前会话使用 `configs/react_extraction_zoom_thinking.yaml`。会话内保持 Qwen4 和已加载的工具进程，批次间清空水平框缓存。每批由项目的 `upstream_cli.run_samples` 新建规划器和输出目录，按题重新进行模型推理。输入仅从 `/data/lz/Bench/DIOR_Spatial77_20261217/inputs.jsonl` 读取，不开放网络端口。

## 查看会话

```bash
python3 lz_results/exp_diorspatial/resident/session.py status
```

`ready` 表示上次记录时空闲，`running` 表示处理中。可用 `nvidia-smi` 对照状态中的 PID 确认模型仍在显存。主机重启或外部终止会使进程退出，状态文件仍可能保留。

## 复用权重

确认进程在运行后，示例如下。指定一个未使用过且以 `batch_` 开头的批次目录名和 1 至 10 个公开题号。可用 `SRxx`、`Cxx` 或 `center-xxxxx` 形式。一个批次运行期间可排队一个新批次。

```bash
python3 lz_results/exp_diorspatial/resident/session.py submit batch_next_001 SR02 C30
```

结果位于 `lz_results/exp_diorspatial/<批次名>/`，包含每题原图、题干、提取结果、状态和动作记录。项目原始过程文件保存在 `run_001/`。查看 `inference.log`、`execution.json` 与 `run_001/validation.json` 判断是否完成。若模型或程序异常，请查看 `resident/session.log`。会话复用启动时加载的代码和配置，源码或提示词变动会阻止新任务使用旧代码。调整代码、模型或配置后需要启动新会话。

## 按需释放

仅在确认无需保留权重时执行。此命令在当前批次结束后关闭工具及 Qwen4，退出常驻进程。

```bash
python3 lz_results/exp_diorspatial/resident/session.py stop
```
