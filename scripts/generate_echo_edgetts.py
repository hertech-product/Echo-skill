"""
generate_echo_edgetts.py
用 edge-tts 生成 AI 主持人的音频片段。

用法:
  python scripts/generate_echo_edgetts.py <脚本路径> [选项]

选项:
  --only 3 5 7       只生成指定 index 的片段
  --ai-speaker Echo  脚本中 AI 主持人的名字（默认 Echo）
  --voice zh-CN-XiaoxiaoNeural  edge-tts 语音（默认 XiaoxiaoNeural）

示例:
  python scripts/generate_echo_edgetts.py drafts/EP01/EP01_script.md
  python scripts/generate_echo_edgetts.py drafts/EP01/EP01_script.md --ai-speaker AI主持 --voice zh-CN-XiaoxiaoNeural
  python scripts/generate_echo_edgetts.py drafts/EP01/EP01_script.md --only 3 5 7
"""

import re
import sys
import asyncio
import subprocess
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"


def parse_script(md_path: Path, ai_speaker: str) -> list[dict]:
    text = md_path.read_text(encoding="utf-8")
    segments = []
    # 匹配所有说话者，过滤出 AI 主持人的段落
    pattern = re.compile(
        r'\*\*【(.+?)】\*\*\s*\n(.*?)(?=\n\*\*【|\n---|\Z)', re.DOTALL
    )
    for i, match in enumerate(pattern.finditer(text), start=1):
        speaker = match.group(1)
        content = re.sub(r'\n+', ' ', match.group(2)).strip()
        if content:
            segments.append({"index": i, "speaker": speaker, "text": content})
    return segments


async def generate_one(text: str, output_path: Path, voice: str):
    communicate = edge_tts.Communicate(text, voice)
    tmp = output_path.with_suffix(".tmp.mp3")
    await communicate.save(str(tmp))
    subprocess.run(
        ["ffmpeg", "-i", str(tmp), "-ar", "22050", str(output_path), "-y"],
        check=True, capture_output=True
    )
    tmp.unlink(missing_ok=True)


async def main():
    args = sys.argv[1:]
    if not args:
        print("用法: python generate_echo_edgetts.py <脚本路径> [--only 3 5 ...] [--ai-speaker Echo] [--voice zh-CN-XiaoxiaoNeural]")
        sys.exit(1)

    md_path = Path(args[0])

    only_indices = set()
    if "--only" in args:
        idx = args.index("--only") + 1
        while idx < len(args) and not args[idx].startswith("--"):
            only_indices.add(int(args[idx]))
            idx += 1

    ai_speaker = args[args.index("--ai-speaker") + 1] if "--ai-speaker" in args else "Echo"
    voice = args[args.index("--voice") + 1] if "--voice" in args else DEFAULT_VOICE

    out_dir = md_path.parent / "audio"
    out_dir.mkdir(exist_ok=True)

    segments = parse_script(md_path, ai_speaker)
    ai_segments = [s for s in segments if s["speaker"] == ai_speaker]

    if only_indices:
        ai_segments = [s for s in ai_segments if s["index"] in only_indices]

    print(f"AI 主持人：【{ai_speaker}】，语音：{voice}")
    print(f"生成 {len(ai_segments)} 段音频 → {out_dir}\n")

    for s in ai_segments:
        filename = out_dir / f"echo_{s['index']:02d}.wav"
        if filename.exists():
            print(f"[跳过] {filename.name}（已存在）")
            continue
        preview = s["text"][:40].replace("\n", " ")
        print(f"[生成] {filename.name} — {preview}...")
        await generate_one(s["text"], filename, voice)
        print(f"  ✓ 完成")

    print(f"\n完成！")


if __name__ == "__main__":
    asyncio.run(main())
