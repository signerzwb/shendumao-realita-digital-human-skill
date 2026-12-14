# 神都猫 · H3 数字人本地试片 Skill

在 Windows 使用商汤 SenseNova Realita V1.0，由一张图片和一段录音生成有声数字人视频。可把这个仓库交给 Codex 等智能体，并让它读取 [SKILL.md](SKILL.md) 进行检查、安装与试片。

## 项目来源与本机测试路径

| 作者或项目 | 本期使用的成果 |
| --- | --- |
| [MiniMax](https://huggingface.co/MiniMaxAI/MiniMax-H3) | H3 Ref2VA 为 Realita 的底座。 |
| [商汤 SenseNova](https://github.com/OpenSenseNova/SenseNova-Realita) | 基于 H3 微调并发布 Realita V1.0 主模型与推理实现。 |
| [LightX2V](https://huggingface.co/lightx2v/SenseNova-Realita-V1.0-GGUF) | 发布主模型、文本编码器及视频 VAE 的 Q4_0 GGUF 量化权重。本机从魔搭下载。 |
| [T8star](https://github.com/T8mars/Comfyui-SenseNova-Realita-T8/releases/tag/v1.0.0) | 基于商汤推理实现提供 Windows 工作台、ComfyUI 节点与示例工作流。本仓库用其 v1.0.0 的 Python 推理代码直接执行 RefA2V。 |
| 神都猫 | 编写安装、下载校验、批量试片和记录耗时的脚本，完成单卡 3090 实测与展示。 |

## 安装和试片

需 64 位 Python 3.12、Git、FFmpeg、可运行 CUDA 13.0 PyTorch 的 NVIDIA 驱动和支持 BF16 的 GPU。推荐磁盘准备至少 65 GB 空闲空间用于权重和合并，另预留虚拟环境。实跑机器是 Windows、RTX 3090 24 GB、内存 64 GB。建议给本地素材和模型单独设目录。

```powershell
git clone https://github.com/signerzwb/shendumao-realita-digital-human-skill.git
Set-Location shendumao-realita-digital-human-skill
$RealitaHome = 'D:/Realita-local'
./scripts/setup.ps1 -InstallDir $RealitaHome
Copy-Item -LiteralPath ./examples/refa2v.json -Destination ./my-trial.json
# 编辑 my-trial.json，指向自己有权使用的人像文件和 WAV。
& "$RealitaHome/.venv/Scripts/python.exe" -u ./scripts/render.py --t8 "$RealitaHome/t8" --models "$RealitaHome/models" --manifest ./my-trial.json --check
& "$RealitaHome/.venv/Scripts/python.exe" -u ./scripts/render.py --t8 "$RealitaHome/t8" --models "$RealitaHome/models" --manifest ./my-trial.json
```

使用多个用例时可放在同一任务文件，程序会在进程内复用模型。每段 MP4 都有同名 JSON 记录。首段、完整耗时、冷启动与热启动均可核对。本机用现有 CUDA 环境外加隔离依赖验证推理，安装脚本提供新环境步骤。24 GB 显存能运行这条测试路径，速度还取决于常驻预算、分辨率、可用内存和磁盘。

| 实测样例 | 硬件与精度 | 首段预览 | 完整出片 |
| --- | --- | ---: | ---: |
| 384 × 576，5.17 秒 | RTX 3090 24 GB，Q4_0，冷启动，逐块加载 | 12 分 19 秒 | 15 分 16 秒 |
| 864 × 1152，4.46 秒 | RTX 3090 24 GB，Q4_0，冷启动，逐块加载 | 18 分 00 秒 | 22 分 33 秒 |
| 576 × 768，4.46 秒，边走边说 | 同卡同量化，热启动 | 6 分 02 秒 | 8 分 23 秒 |
| 576 × 768，5.17 秒，车内侧脸 | 同卡同量化，热启动 | 4 分 23 秒 | 7 分 09 秒 |

864 × 1152 共 995,328 像素，约 1MP。该例开始时整卡空闲显存约 11.23 GiB，PyTorch 峰值实际分配约 6.99 GiB、峰值保留约 8.19 GiB。各行用不同参考图与录音，耗时包含当次加载和运行环境的影响。车内样片尾段出现模型生成的伪字幕，验片时要检查画面中是否多出文字。

## 项目和许可证

- [SenseNova Realita 官方实现和模型说明](https://github.com/OpenSenseNova/SenseNova-Realita)。
- [T8star 的 ComfyUI 节点与 Windows 工作台](https://github.com/T8mars/Comfyui-SenseNova-Realita-T8)。
- [魔搭 Realita 基础组件](https://modelscope.cn/models/SenseNova/SenseNova-Realita-V1.0)和[魔搭 GGUF 量化权重](https://modelscope.cn/models/lightx2v/SenseNova-Realita-V1.0-GGUF)。
- [MiniMax H3 权重许可证](https://github.com/T8mars/Comfyui-SenseNova-Realita-T8/blob/main/MiniMax-H3-LICENSE.txt)。下载和使用权重需遵守适用条款。代码以各自仓库许可为准；本仓库只包含安装说明和调用脚本。
