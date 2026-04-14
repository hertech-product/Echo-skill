# Echo — AI Podcast Production Skill

一套用于制作播客的 Claude Code skill，支持两种录制场景：

- **Solo**：单人主持 + AI 配音主持人（TTS 生成提问，真人录音回答）
- **Interview**：两人或多人真人对谈，各自本地录音，双轨合并

---

## 快速开始

**1. 环境依赖**

```bash
brew install ffmpeg
pip install -r requirements.txt
```

**2. 配置 API Key**

```bash
cp scripts/.env.example scripts/.env
# 编辑 scripts/.env，填入 CLEANVOICE_API_KEY
```

**3. 放入 Claude Code**

将 `.claude/` 文件夹复制到你的项目根目录，在 Claude Code 中运行 `/podcast-episode` 即可启动流程。

---

## 目录结构

```
your-project/
├── .claude/commands/
│   └── podcast-episode.md   # skill 入口
├── scripts/                 # 所有处理脚本
│   └── .env                 # API keys（复制自 .env.example）
└── drafts/
    ├── music.mp3            # 片头片尾配乐（可选）
    └── EP01/                # 每集一个文件夹
        ├── EP01_script.md
        ├── EP01_recording_guide.md
        ├── audio/
        ├── EP01_raw.mp3
        ├── EP01_clean.mp3
        └── EP01_final.mp3
```

---

## 脚本说明

| 脚本 | 用途 |
|---|---|
| `generate_echo_edgetts.py` | TTS 生成 AI 主持音频（edge-tts，免费） |
| `generate_echo_audio.py` | TTS 生成 AI 主持音频（CosyVoice3 零样本克隆，需 GPU） |
| `merge_podcast.py` | Solo 场景：拼接 AI + 主持人音频，可选加配乐 |
| `merge_interview.py` | Interview 场景：混合双轨 + Whisper 本地转录 |
| `transcribe_asr.py` | Interview 场景：调用 SenseVoice API 转录（中英混合） |
| `cut_by_transcript.py` | 按编辑后的转录文稿精确剪辑 |
| `cleanvoice_upload.py` | 上传至 Cleanvoice 去噪增强，自动轮询下载 |
| `finalize_podcast.py` | 精确剪辑 + 加片头片尾配乐，输出最终成品 |

---

## Solo 流程概览

```
脚本/提纲 → TTS 生成 AI 主持音频 → 主持人录音
→ merge_podcast.py 拼接
→ cleanvoice_upload.py 去噪
→ finalize_podcast.py 精剪 + 配乐
→ 成品
```

## Interview 流程概览

```
双方各自录音 → merge_interview.py 合并 + 转录
→ 编辑转录文稿（删除不要的段落）
→ cut_by_transcript.py 按文稿剪辑
→ cleanvoice_upload.py 去噪
→ finalize_podcast.py 精剪 + 配乐
→ 成品
```

---

## TTS 选择

| 方案 | 脚本 | 说明 |
|---|---|---|
| edge-tts | `generate_echo_edgetts.py` | 免费，微软 TTS，开箱即用 |
| CosyVoice3 | `generate_echo_audio.py` | 零样本声音克隆，需提供参考音频（`--ref`），依赖 HuggingFace Gradio |

---

## 开源协议

MIT
