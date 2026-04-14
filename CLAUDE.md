# Echo — Claude Code Guide

## 项目说明

Echo 是一套播客制作工具，支持两种录制场景：
- **Solo**：单人主持 + AI 配音主持人（TTS 生成提问，真人录音回答）
- **Interview**：两人或多人真人对谈，双轨合并

---

## 快速开始

```bash
pip install -r requirements.txt   # Python 依赖
brew install ffmpeg               # 音频处理（macOS）
cp scripts/.env.example scripts/.env  # 填入 API keys
```

---

## 目录结构

```
echo/
├── .claude/commands/
│   └── podcast-episode.md   # 主 skill，/podcast-episode 启动
├── scripts/                 # 所有处理脚本
│   └── .env                 # API keys（不提交）
├── drafts/
│   ├── music.mp3            # 片头片尾配乐（可选）
│   └── EP01/                # 每集一个文件夹
│       ├── EP01_script.md
│       ├── EP01_recording_guide.md
│       ├── audio/           # TTS + 录音片段（Solo）
│       ├── EP01_raw.mp3
│       ├── EP01_clean.mp3
│       └── EP01_final.mp3
└── posts/                   # 已发布归档（可选）
    └── YYYY-MMDD/
```

---

## 脚本说明

| 脚本 | 用途 |
|---|---|
| `generate_echo_edgetts.py` | TTS 生成 AI 主持音频（edge-tts，免费） |
| `generate_echo_audio.py` | TTS 生成 AI 主持音频（CosyVoice3 零样本克隆） |
| `merge_podcast.py` | Solo：拼接 AI + 主持人音频，可选加配乐 |
| `merge_interview.py` | Interview：双轨混音 + Whisper 本地转录 |
| `transcribe_asr.py` | SenseVoice API 转录（中英混合） |
| `cut_by_transcript.py` | 按转录文稿精确剪辑 |
| `cleanvoice_upload.py` | 上传 Cleanvoice 去噪，轮询下载 |
| `finalize_podcast.py` | 精剪 + 加配乐，输出最终成品 |

---

## 关键行为说明

**finalize_podcast.py**
- `KEEP = None`：不做精剪，直接加配乐
- `KEEP = [(start_sec, end_sec), ...]`：只保留指定时间段
- 每次精剪用完后手动将 `KEEP` 改回 `None`

**generate_echo_edgetts.py / generate_echo_audio.py**
- 读取脚本中 `**【说话者】**` 格式的段落，只为 `--ai-speaker` 指定的说话者生成 TTS
- AI 主持名字通过 `--ai-speaker` 指定（默认 `Echo`）

**transcribe_asr.py**
- 需要配置 `VOICE_SERVICE_URL` + `VOICE_SERVICE_API_KEY`
- 输出 `transcript.md`（带时间轴）+ `transcript.srt`（精确剪辑用）

**merge_interview.py**
- 从输出目录名推导集数（`drafts/EP01/` → 输出 `EP01_merged.wav`）
- 默认使用本地 Whisper 转录，如需 SenseVoice 改用 `transcribe_asr.py`

---

## API Keys

| 变量 | 用途 | 获取方式 |
|---|---|---|
| `CLEANVOICE_API_KEY` | 去噪增强 | https://cleanvoice.ai/（免费 30min/月） |
| `VOICE_SERVICE_URL` | SenseVoice ASR 服务地址 | 自建或第三方部署 |
| `VOICE_SERVICE_API_KEY` | ASR 服务认证 | 与服务配套 |

---

## 使用方式

在 Claude Code 中输入 `/podcast-episode` 启动，按提示选择 Solo 或 Interview 场景。
