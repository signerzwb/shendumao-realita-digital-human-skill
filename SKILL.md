---
name: shendumao-realita-digital-human-skill
description: 在 Windows 单卡 NVIDIA 电脑安装并试跑商汤 SenseNova Realita V1.0。下载并校验 LightX2V Q4_0 权重，直接调用 T8star v1.0.0 的本地推理代码进行 RefA2V，核对口型、首段预览、完整耗时和显存。
---

# SenseNova Realita 本地数字人

商汤 SenseNova 基于 MiniMax H3 Ref2VA 微调并发布 Realita V1.0。此 Skill 使用 LightX2V 的 Q4_0 GGUF 权重与 T8star v1.0.0 的 Python 推理代码，从一张参考图和一段录音生成 MP4。T8star 的代码基于商汤推理实现做了 Windows 与 ComfyUI 适配，本仓库提供安装、校验和批量试片脚本。各方出处见 [README](README.md#项目来源与本机测试路径)。

只在用户明确要运行 Realita 时提交生成，先确认素材、输出位置和 GPU 是否有空。

## 安装

1. 用 `nvidia-smi` 确认 NVIDIA GPU、当前任务与驱动。核对 64 位 Python 3.12、Git 和 FFmpeg。本机测试用 RTX 3090 24 GB 和 64 GB 内存，安装目录预留足够空间。Q4_0 用约 41.12 GB 文件，分段合并还有临时占用。将权重放在可用空间充足的 SSD。
2. 优先复用已符合版本的独立环境。新环境用 `scripts/setup.ps1 -InstallDir <path>`。指定 Python 时传入 Python 3.12 的完整路径。选 `-SkipWeights` 只装运行环境。需要国内 Python 包源时传入受信任的镜像地址。PyTorch 仍从官方 CUDA 13.0 索引取包。
3. 有权重时用 `scripts/download_models.py --t8 <checkout> --models <parent> --verify-only` 校验，避免重复占盘。去掉 `--verify-only` 会从魔搭优先下载缺失文件，使用 T8 固定的上游版本和文件摘要复核。保留中断后的分段文件以便续传，校验失败时从新的目标目录排查文件来源。
4. 权重与代码有各自许可证，并且使用人物肖像或录音要有相应用途的权利。需要申请模型访问时，使用提供方的官方流程。项目、权重和许可证链接见 [README](README.md)。

## 试片与验收

- 复制 [示例任务](examples/refa2v.json)，替换图片、录音、提示词及输出路径。路径相对任务 JSON。先用一个口部清楚的半身正面、一句约 5 秒的独立录音。输出宽高是 32 的倍数，先用 384 × 576 或接近参考图纵横比的短片。
- 运行 `scripts/render.py --t8 <checkout> --models <parent> --manifest <job.json> --check` 核对当前输入和运行环境。去掉 `--check` 才生成。默认逐块加载，适合显存有限或卡上还有常驻服务的环境。先检查正在运行的任务，必要时等空闲；不要为试片中断其它服务。
- RefA2V 用录音提供本次台词。要用参考音色生成新台词，转到 RefA2VA；要从文本生成画面和声音，转到 Ref2VA。需要手动操作时，可以用 [T8star 的 ComfyUI 节点和示例工作流](https://github.com/T8mars/Comfyui-SenseNova-Realita-T8/tree/main/example_workflows)。本仓库的 `render.py` 直接调用同项目下的 Python 推理代码。
- 记录首段预览与完整出片的耗时，高分辨率和连续热启动分别标注。用 FFprobe 核对分辨率、帧数、音视频时长，用 FFmpeg 全片解码。查看视频中脸、口型、手部、背景与期望动作。日志中的音轨时长一致与生成成功不能代替口型审看。

## 常见故障

- Q4_0 文件齐全却报模型目录缺失，检查基础权重与 GGUF 目录是否同级，以及视觉编码器分片和音频 VAE 是否到位。
- 旧 Diffusers 找不到 H3 音视频 VAE，检查实际导入路径与版本。复用 ComfyUI 时隔离新依赖，避免改动其他项目使用的环境。
- 对本机 3090，5.17 秒、384 × 576 的冷启动逐块样本完整耗时约 15 分 16 秒。可流式地产生预览的含义是分段生成和交付。实时播放要求持续生成速度追上播放速度。
