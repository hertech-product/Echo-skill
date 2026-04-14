"""
generate_echo_audio.py
解析播客脚本，用 CosyVoice3（HuggingFace Spaces Gradio API）zero-shot 克隆音色生成 AI 主持人音频。

用法:
  python scripts/generate_echo_audio.py <脚本路径> --ref <参考音频> [选项]

选项:
  --ref <音频>         参考音频文件（用于 zero-shot 音色克隆，必填）
  --ai-speaker Echo   脚本中 AI 主持人的名字（默认 Echo）

示例:
  python scripts/generate_echo_audio.py drafts/EP01/EP01_script.md --ref data/my_ref_5s.wav
  python scripts/generate_echo_audio.py drafts/EP01/EP01_script.md --ref data/my_ref_5s.wav --ai-speaker AI主持

依赖: pip install gradio_client python-dotenv
"""

import re
import sys
import shutil
import subprocess
import time
import os
from pathlib import Path

from dotenv import load_dotenv
from gradio_client import Client, handle_file

load_dotenv(Path(__file__).parent / ".env")

# ── 配置 ────────────────────────────────────────────────────────────────────
HF_SPACE = "FunAudioLLM/Fun-CosyVoice3-0.5B"
HF_TOKEN = os.getenv("HF_TOKEN")

MAX_CHUNK_CHARS = 150  # CosyVoice 单次推理建议不超过 150 字
RETRY_TIMES = 3
RETRY_DELAY = 20        # 秒，ZeroGPU 队列等待
# ────────────────────────────────────────────────────────────────────────────


def parse_script(md_path: Path) -> list[dict]:
    """提取脚本中所有段落，按顺序返回。"""
    text = md_path.read_text(encoding="utf-8")
    segments = []
    # 匹配所有说话者（不限定名字，由调用方过滤）
    pattern = re.compile(
        r'\*\*【(.+?)】\*\*\s*\n(.*?)(?=\n\*\*【|\n---|\Z)', re.DOTALL
    )
    for i, match in enumerate(pattern.finditer(text), start=1):
        speaker = match.group(1)
        content = re.sub(r'\n+', ' ', match.group(2)).strip()
        if content:
            segments.append({"index": i, "speaker": speaker, "text": content})
    return segments


def split_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """按句子边界切分长文本。"""
    if len(text) <= max_chars:
        return [text]
    chunks, current = [], ""
    for sentence in re.split(r'(?<=[。！？])', text):
        if not sentence:
            continue
        if len(current) + len(sentence) <= max_chars:
            current += sentence
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks or [text]


def get_prompt_text(client: Client, ref_audio: Path) -> str:
    """用 CosyVoice3 的语音识别接口自动转录参考音频文本。"""
    print(f"  自动识别参考音频文本...")
    result = client.predict(
        prompt_wav=handle_file(str(ref_audio)),
        api_name="/prompt_wav_recognition",
    )
    print(f"  参考文本：{result[:50]}...")
    return result


def generate_chunk(client: Client, text: str, prompt_text: str,
                   ref_audio: Path, output_path: Path):
    """zero-shot 克隆音色生成单块音频，失败自动重试。"""
    for attempt in range(1, RETRY_TIMES + 1):
        try:
            result = client.predict(
                tts_text=text,
                mode_value="zero_shot",
                prompt_text=prompt_text,
                prompt_wav_upload=handle_file(str(ref_audio)),
                prompt_wav_record=handle_file(str(ref_audio)),
                instruct_text="You are a helpful assistant. Please say a sentence in a very soft voice.<|endofprompt|>",  # zero_shot 模式下不生效，占位用
                seed=0,
                stream=False,
                ui_lang="Zh",
                api_name="/generate_audio",
            )
            src = result[0] if isinstance(result, (list, tuple)) else result
            shutil.copy(src, output_path)
            return
        except Exception as e:
            print(f"    ✗ 尝试 {attempt}/{RETRY_TIMES}：{e}")
            if attempt < RETRY_TIMES:
                print(f"    等待 {RETRY_DELAY}s 后重试...")
                time.sleep(RETRY_DELAY)
            else:
                raise


def concat_chunks(chunk_files: list[Path], output_path: Path):
    """用 ffmpeg 拼接多个音频片段。"""
    list_file = output_path.parent / f"_concat_{output_path.stem}.txt"
    list_file.write_text(
        "\n".join(f"file '{f.resolve()}'" for f in chunk_files),
        encoding="utf-8"
    )
    subprocess.run(
        ["ffmpeg", "-f", "concat", "-safe", "0",
         "-i", str(list_file), "-acodec", "copy", str(output_path), "-y"],
        check=True, capture_output=True
    )
    list_file.unlink(missing_ok=True)


def generate_segment(client: Client, text: str, prompt_text: str,
                     ref_audio: Path, output_path: Path):
    """处理一个完整段落（自动切分 + 合并）。"""
    chunks = split_text(text)
    if len(chunks) == 1:
        generate_chunk(client, text, prompt_text, ref_audio, output_path)
        return

    tmp_files = []
    for i, chunk in enumerate(chunks):
        tmp = output_path.parent / f"_tmp_{output_path.stem}_{i}.wav"
        generate_chunk(client, chunk, prompt_text, ref_audio, tmp)
        tmp_files.append(tmp)
        time.sleep(3)

    concat_chunks(tmp_files, output_path)
    for f in tmp_files:
        f.unlink(missing_ok=True)


def main():
    # 解析参数
    args = sys.argv[1:]
    if not args or "--ref" not in args:
        print("用法: python generate_echo_audio.py <脚本路径> --ref <参考音频> [--ai-speaker Echo]")
        print("  --ref       参考音频文件，用于 zero-shot 音色克隆（必填，推荐 5-10s 干净人声）")
        print("  --ai-speaker  脚本中 AI 主持人的名字（默认 Echo）")
        sys.exit(1)

    md_path = Path(args[0])
    ref_audio = Path(args[args.index("--ref") + 1])
    ai_speaker = args[args.index("--ai-speaker") + 1] if "--ai-speaker" in args else "Echo"

    if not md_path.exists():
        print(f"脚本文件不存在: {md_path}")
        sys.exit(1)
    if not ref_audio.exists():
        print(f"参考音频不存在: {ref_audio}")
        print("提示：录制 5-10 秒干净人声（安静环境，无背景音），用 demucs 分离后作为参考音频")
        sys.exit(1)

    ep_name = md_path.stem
    out_dir = md_path.parent / "audio"
    out_dir.mkdir(exist_ok=True)

    print(f"连接 HF Space: {HF_SPACE} ...")
    client = Client(HF_SPACE, token=HF_TOKEN)

    segments = parse_script(md_path)
    echo_segments = [s for s in segments if s["speaker"] == ai_speaker]

    # 一次性识别参考文本
    prompt_text = get_prompt_text(client, ref_audio)

    print(f"\n共 {len(segments)} 个段落，【{ai_speaker}】发言 {len(echo_segments)} 段")
    print(f"参考音频：{ref_audio}")
    print(f"输出目录：{out_dir}\n")

    for s in echo_segments:
        filename = out_dir / f"echo_{s['index']:02d}.wav"
        if filename.exists():
            print(f"[跳过] {filename.name}（已存在）")
            continue
        preview = s["text"][:30].replace("\n", " ")
        print(f"[生成] echo_{s['index']:02d}.wav — {preview}...")
        try:
            generate_segment(client, s["text"], prompt_text, ref_audio, filename)
            print(f"  ✓ 完成")
            time.sleep(3)
        except Exception as e:
            print(f"  ✗ 失败: {e}")
            sys.exit(1)

    print(f"\n完成！共生成 {len(echo_segments)} 个 Echo 音频片段。")
    print(f"位置：{out_dir}")


if __name__ == "__main__":
    main()
