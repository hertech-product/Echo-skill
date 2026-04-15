# Contributing to Echo

欢迎提 Issue 和 PR！以下是一些基本规范，帮助贡献更顺畅地被 review 和合并。

---

## 提 Issue

- **Bug**：描述复现步骤、使用的脚本、报错信息
- **功能建议**：说明使用场景，以及你希望的行为是什么
- 中英文均可

---

## 提 PR

### 适合提 PR 的类型

- 修复脚本 bug
- 修复 `podcast-episode.md` 中的流程描述错误
- 补充新的 TTS / ASR / 音频处理方案
- 改进文档说明

### 基本规范

1. **脚本改动需同步更新文档**
   修改了任何 `scripts/*.py` 的行为（路径、参数、输出格式），需要同步更新 `.claude/commands/podcast-episode.md` 中对应的描述和命令示例。

2. **新增脚本需更新 README**
   在 `README.md` 的脚本说明表格中补充一行。

3. **不要提交 `scripts/.env`**
   API keys 不入库，`.gitignore` 已配置。

4. **PR 描述说清楚改了什么、为什么**
   一句话说明动机，附上改动前后的行为对比（如有）。

### 分支命名建议

```
fix/tts-output-path
feat/add-whisperx-support
docs/update-interview-flow
```

---

## 本地测试建议

提 PR 前尽量在本地跑通你改动涉及的脚本：

```bash
pip install -r requirements.txt
brew install ffmpeg
cp scripts/.env.example scripts/.env  # 填入测试用 API key
```
