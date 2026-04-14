# 播客制作流程

用户想制作一期新播客。**首先确认场景**，然后按对应路径完成全流程。每完成一步，等用户确认后再进入下一步。

---

## Step 0：确认基本信息

询问用户：

1. **集数**（EP01、EP02…）
2. **录制形式**：
   - **Solo**：单人主持 + AI 配音主持人（AI 提问，真人主持人录音回答）
   - **Interview**：两人或多人真人对谈，各自本地录音（双轨合并）
3. **主持人名字**（你自己的称呼）
4. **AI 主持人名字**（Solo 场景，如不需要可跳过）
5. **目标时长**（分钟）
6. **主题/标题方向**

根据录制形式进入对应路径：
- **Solo** → Step 0.5
- **Interview** → Step 0.5

两条路径在 **Step 6（Cleanvoice）** 汇合。

---

## 目录结构

```
your-project/
├── scripts/                     # 所有脚本
├── .claude/commands/
│   └── podcast-episode.md       # 本 skill
├── .env                         # API keys（复制 .env.example）
└── drafts/
    ├── music.mp3                # 配乐（可选）
    └── EP01/                    # 每集一个文件夹
        ├── EP01_script.md       # 脚本/提纲
        ├── EP01_recording_guide.md
        ├── audio/               # Solo：TTS + 主持人录音片段
        ├── EP01_raw.mp3         # 拼接后
        ├── EP01_clean.mp3       # Cleanvoice 后
        └── EP01_final.mp3       # 最终成品
```

---

---

## Step 0.5：检查并确认配置

读取 `scripts/.env`。如果文件不存在，提示用户先执行：
```bash
cp scripts/.env.example scripts/.env
```

然后根据场景逐项检查：

### Solo 场景

**① TTS 方案**

询问用户希望使用哪种 TTS：

| 方案 | 脚本 | 前提条件 |
|---|---|---|
| **edge-tts**（推荐） | `generate_echo_edgetts.py` | 无需配置，开箱即用 |
| **CosyVoice3**（声音克隆） | `generate_echo_audio.py` | 需要运行中的 CosyVoice3 Gradio 服务 |

- 选 **CosyVoice3**：询问 Gradio 服务地址（格式 `http://host:port`），记录供后续步骤使用
- 记录用户选择，后续 Step 4 使用对应脚本

**② Cleanvoice**

检查 `.env` 中 `CLEANVOICE_API_KEY` 是否已填写：
- **未填写**：告知用途（去噪增强，免费 30min/月），引导用户前往 https://cleanvoice.ai/ 注册获取，填入 `.env` 后继续
- **已填写**：继续

配置确认完成后，进入 **Step 1**。

---

### Interview 场景

**① 转录方案**

询问用户希望使用哪种转录方式：

| 方案 | 说明 | 前提条件 |
|---|---|---|
| **本地 Whisper** | 离线运行，隐私性好 | 需安装 `openai-whisper`（约 1.5GB） |
| **SenseVoice API** | 中英混合识别更准，速度更快 | 需配置 `VOICE_SERVICE_URL` + `VOICE_SERVICE_API_KEY` |

- 选 **本地 Whisper**：检查是否已安装（`pip show openai-whisper`），未安装则提示执行 `pip install openai-whisper`
- 选 **SenseVoice API**：检查 `.env` 中 `VOICE_SERVICE_URL` 和 `VOICE_SERVICE_API_KEY` 是否已填写，缺失则引导用户填入

记录用户选择，后续 Step A3 使用对应脚本。

**② Cleanvoice**（同 Solo，见上）

配置确认完成后，进入 **Step A1**。

---

# Solo 路径（单人 + AI 配音主持人）

> AI 扮演配音主持人（以下简称 **AI主持**），用 TTS 生成提问音频；主持人真人录音回答。

**拼接脚本**：`scripts/merge_podcast.py`
**主持人语速**：约 240字/分钟，目标字数 = 目标时长 × 240

---

## Step 1：确认选题与提纲

1. 询问主题、目标时长、有没有特别想聊的案例或角度
2. **先碰，再写**——收到方向后，提出叙事结构（案例驱动 / 观点驱动 / 对话驱动）和提纲骨架：
   - 钩子：用什么开场最有吸引力
   - 核心段落：几个论点/案例，各自聚焦什么
   - 收尾：留什么悬念或行动召唤
3. 用户确认提纲后，进入 Step 2

---

## Step 2：写脚本初稿

在 `drafts/EP{EP}/` 下创建 `EP{EP}_script.md`，frontmatter 格式：

```yaml
---
title: 标题
type: podcast
status: draft
created: YYYY-MM-DD
episode: N
---
```

脚本结构（灵活调整节数）：
- **开场**（约1分钟）：AI主持独白，节目介绍 + 本期主题引入
- **钩子**（约2-3分钟）：抛出最吸引人的切入点
- **核心内容**（约12-18分钟）：主体对谈，每个论点后 AI主持 follow-up 追问
- **反思与展望**（约4-5分钟）：主持人判断、顾虑、愿景，含下期钩子
- **收尾**（约1.5分钟）：AI主持总结 + 主持人收尾语

写作要点：
- `[PLACEHOLDER]` 标注需主持人填写的内容（个人故事、具体案例）
- AI主持 的追问要有冲击力：为什么 / 多普遍 / 最难的是什么
- **禁用破折号（——）**，edge-tts 遇破折号断句不自然，改用逗号或拆句
- 每期在收尾前埋下一期的钩子

写完后展示全文，请用户审阅。

---

## Step 3：改稿

根据用户反馈修改。PLACEHOLDER 全部填写完毕、用户确认后，进入 Step 4。

---

## Step 4：生成 AI主持 音频

1. **删除旧文件前开启 `/careful` 安全模式**：
   ```bash
   rm drafts/EP{EP}/audio/echo_*.wav
   rm drafts/EP{EP}/audio/host_*.m4a
   ```

2. 根据 Step 0.5 确认的 TTS 方案运行对应脚本：

   **edge-tts**：
   ```bash
   python scripts/generate_echo_edgetts.py drafts/EP{EP}/EP{EP}_script.md --ai-speaker {AI主持名字}
   ```

   **CosyVoice3**（需提供参考音频 `--ref`）：
   ```bash
   python scripts/generate_echo_audio.py drafts/EP{EP}/EP{EP}_script.md --ai-speaker {AI主持名字} --ref <参考音频路径>
   ```

   输出至脚本同目录的 `audio/` 文件夹。

3. 记录生成段数，用于更新 Recording Guide。

---

## Step 5：更新 Recording Guide

创建 `drafts/EP{EP}/EP{EP}_recording_guide.md`，内容：

- **录制准备**：耳机接电脑、录音软件（QuickTime / Audacity）、靠近麦克风、音量要大
- **对应关系表**：

| 播放（AI主持） | 内容预览 | 录制保存为（主持人） |
|---|---|---|
| echo_01.wav | 开场独白 | ——（无需录制）|
| echo_03.wav | "第一个问题..." | host_04.m4a |
| ... | ... | ... |

  规则：文件编号反映在脚本中的全局段落顺序（从 01 起）。AI 主持生成 `echo_XX.wav`，主持人录制对应 `host_XX.m4a`（XX = 该段在脚本中的顺序编号）。纯 AI 过渡句标注"无需录制"。

- **完成后**：将所有 host_XX.m4a 放入 `drafts/EP{EP}/audio/`，告知 Claude。

---

## Step 5.5：Solo 拼接

用户录音完成后：

```bash
python scripts/merge_podcast.py \
    drafts/EP{EP}/audio/ \
    drafts/EP{EP}/EP{EP}_raw.mp3 \
    --music drafts/music.mp3
```

输出 `EP{EP}_raw.mp3`，进入 **Step 6**。

---

# Interview 路径（真人对谈，双轨合并）

> 两人各自本地录音，通过混音 + 转录文稿做精确剪辑。

**关键脚本**：
- `scripts/merge_interview.py` — ffmpeg 混音 + Whisper 本地转录（需 `pip install openai-whisper`，medium 模型约 1.5GB）
- `scripts/transcribe_asr.py` — 调用 SenseVoice API 转录（中英混合自动识别，需配置 `VOICE_SERVICE_URL` + `VOICE_SERVICE_API_KEY`）
- `scripts/cut_by_transcript.py` — 按编辑后的文稿精确剪辑（支持 Whisper / ASR / SRT 三种格式）

---

## Step A1：确认提纲

1. 确认集数、嘉宾信息（如需脱敏请提前告知）、目标时长
2. 如已有提纲草稿，读取并补充建议
3. 提纲定稿后，保存为 `drafts/EP{EP}/EP{EP}_outline.md`
4. 可直接将提纲发给嘉宾提前准备

---

## Step A2：录制说明

告知用户：
- **主持人**：QuickTime（Mac）或 Audacity 录音，输出 `.m4a` 或 `.wav`
- **嘉宾**：自己设备录音，任意格式均可
- **同步建议**：录制开始时双方说一声"开始"，方便后期对齐时间轴
- **文件放置**：录制完成后，将两个文件放入 `drafts/EP{EP}/`，告知 Claude

---

## Step A3：双轨合并 + 转录

收到两个录音文件后，先合并双轨：

```bash
python scripts/merge_interview.py <轨道1> <轨道2> drafts/EP{EP}/
```

输出 `drafts/EP{EP}/EP{EP}_merged.wav`。

然后根据 Step 0.5 确认的转录方案执行对应步骤：

**本地 Whisper**（`merge_interview.py` 已自动完成转录）：
- 输出：`drafts/EP{EP}/EP{EP}_transcript.md`（格式 A）

**SenseVoice API**：
```bash
python scripts/transcribe_asr.py drafts/EP{EP}/EP{EP}_merged.wav drafts/EP{EP}/
```
- 输出：`transcript.md`（格式 B）+ `transcript.srt`（格式 C，推荐用于精确剪辑）

---

## Step A4：编辑转录文稿

告知用户：

> "转录完成，请打开文稿审阅并删除不需要的段落。
>
> **删除方式**：
> - Whisper `.md`（格式 A）：删除整个块（序号行 + 文字行 + 空行）
> - SRT `.srt`（格式 C）：删除整个块（序号行 + 时间行 + 文字行）⬅ 推荐
>
> **不要修改时间轴数字**。编辑完成后告知 Claude。"

---

## Step A5：按文稿剪辑

检查目录下是否存在编辑好的 `.srt` 文件，优先使用 SRT（时间轴更精确）：

**优先：SRT 格式**（SenseVoice 转录，或 Whisper 转录后手动导出 .srt）
```bash
python scripts/cut_by_transcript.py \
    drafts/EP{EP}/EP{EP}_transcript.srt \
    drafts/EP{EP}/EP{EP}_merged.wav \
    drafts/EP{EP}/EP{EP}_cut.mp3
```

**降级：MD 格式**（Whisper 转录，无 .srt 时使用）
```bash
python scripts/cut_by_transcript.py \
    drafts/EP{EP}/EP{EP}_transcript.md \
    drafts/EP{EP}/EP{EP}_merged.wav \
    drafts/EP{EP}/EP{EP}_cut.mp3
```

脚本自动识别格式，输出 `EP{EP}_cut.mp3` 并显示剩余时长，进入 **Step 6**。

---

# 公共路径（Solo + Interview 共用）

**Solo 输入**：`EP{EP}_raw.mp3`
**Interview 输入**：`EP{EP}_cut.mp3`

---

## Step 6：Cleanvoice 粗剪（去噪 + 增强）

```bash
python scripts/cleanvoice_upload.py \
    drafts/EP{EP}/EP{EP}_{raw|cut}.mp3 \
    drafts/EP{EP}/EP{EP}_clean.mp3
```

配置：
- `CLEANVOICE_API_KEY` 存在 `.env`
- 模版 ID：登录 [cleanvoice.ai](https://cleanvoice.ai/) → Templates，选"Clean All & Enhance"，复制 ID 填入 `cleanvoice_upload.py`
- 处理时间：数分钟，脚本自动轮询直到完成后下载
- 免费额度：30 分钟/月

完成后提示用户试听 `EP{EP}_clean.mp3`，进入 Step 6.5。

---

## Step 6.5：试听 + 收集精剪需求（可选）

告知用户：
> "Cleanvoice 完成，请试听 `drafts/EP{EP}/EP{EP}_clean.mp3`。
> 如有需要剪掉的片段，告诉我时间段（格式 `M:SS-M:SS`，可多个）；不需要精剪就直接说继续。"

- 用户**提供时间段** → Step 7（精剪 + 加配乐）
- 用户**说不需要精剪** → Step 7.5（仅加配乐）

---

## Step 7：精剪 + 加配乐

用户提供需要剪掉的时间段后（如 `2:30-3:10, 45:00-46:20`）：

1. 将"剪掉"转换为"保留"片段列表，更新 `scripts/finalize_podcast.py` 中的 `KEEP`：
   ```python
   KEEP = [
       (0, 150),       # 0:00 - 2:30
       (190, 2700),    # 3:10 - 45:00
       (2780, None),   # 46:20 - 结尾
   ]
   ```
   时间换算：`M:SS → M*60+SS`

2. 运行：
   ```bash
   python scripts/finalize_podcast.py \
       --input drafts/EP{EP}/EP{EP}_clean.mp3 \
       --output drafts/EP{EP}/EP{EP}_final.mp3 \
       --music drafts/music.mp3
   ```

3. 输出最终时长，告知用户。

---

## Step 7.5：仅加配乐（无精剪）

确认 `scripts/finalize_podcast.py` 中 `KEEP = None`，然后：

```bash
python scripts/finalize_podcast.py \
    --input drafts/EP{EP}/EP{EP}_clean.mp3 \
    --output drafts/EP{EP}/EP{EP}_final.mp3 \
    --music drafts/music.mp3
```

---

## Step 8：准备发布文件

创建 `drafts/EP{EP}/EP{EP}_shownotes.md`。

**Shownotes 结构建议**：
1. **简介**（3-4 句）：第一句切最出乎意料的结果/场景，最后一句留钩子
2. **时间轴**：8-12 条，用成品音频的实际时间戳，不列配乐条目
3. **品牌信息**：节目名称、联系方式、订阅链接
4. **标签**：平台相关话题标签

> 时间轴在 Step 7/7.5 完成后填写，用成品文件实际时间，不要用估算值。

---

## Step 9：归档

发布后，将以下文件整理到 `posts/YYYY-MMDD/` 文件夹：

1. `EP{EP}_final.mp3` → 重命名为发布文件名
2. `EP{EP}_shownotes.md` → 重命名为 `shownotes.md`
3. `EP{EP}_script.md` 或 `EP{EP}_outline.md`
4. 更新所有 `.md` frontmatter：`status: published`，补充 `published: YYYY-MM-DD`

---

## 注意事项

- **Solo**：脚本用 `**【说话者】**` 区分角色，TTS 脚本按说话者名字过滤，无需在意段落顺序或分隔符
- **Interview**：`merge_interview.py` 从输出目录名推导集数（如 `drafts/EP05/` → 输出 `EP05_merged.wav`）
- **Interview**：推荐用 SRT 格式做精确剪辑，比 MD 格式更不容易因删行导致时段错乱
- 每期务必在收尾前埋下一期的钩子
- shownotes 时间轴必须用成品音频实际时间校对
