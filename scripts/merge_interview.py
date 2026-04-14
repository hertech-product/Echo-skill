"""
merge_interview.py
混合两条同时录制的音轨，用 Whisper 转录并输出带时间轴的可编辑文稿。

用法:
  python scripts/merge_interview.py <轨道1> <轨道2> <输出目录>
  python scripts/merge_interview.py "host.m4a" "guest.m4a" drafts/EP01/

输出:
  <输出目录>/EP01_merged.wav   合并音轨
  <输出目录>/EP01_transcript.md  带时间轴的可编辑文稿

编辑文稿说明:
  每段格式为：
    [001] 00:00:05 --> 00:00:12
    文字内容

  删除整个段落块（序号行 + 文字行 + 空行）即可在剪辑时去掉该段音频。
  不要修改时间轴数字，剪辑脚本依赖这些时间戳。
  编辑完成后运行: python scripts/cut_by_transcript.py <文稿> <合并音轨> <输出文件>
"""

import subprocess
import sys
from pathlib import Path


def merge_tracks(track1: Path, track2: Path, output: Path):
    """混音两条音轨为单声道 wav。"""
    print(f"混音中：{track1.name} + {track2.name} ...")
    subprocess.run(
        [
            "ffmpeg",
            "-i", str(track1),
            "-i", str(track2),
            "-filter_complex", "[0:a][1:a]amerge=inputs=2,pan=mono|c0=0.5*c0+0.5*c1",
            "-ar", "16000",
            "-ac", "1",
            str(output),
            "-y",
        ],
        check=True,
        capture_output=True,
    )
    print(f"✓ 合并完成：{output}")


def transcribe(audio: Path, output_md: Path, ep_name: str = "EP"):
    """Whisper 转录，输出带时间轴的可编辑文稿。"""
    import whisper

    print(f"\n转录中（medium 模型，中文）...")
    model = whisper.load_model("medium")
    result = model.transcribe(str(audio), language="zh", verbose=False)

    segments = result["segments"]
    lines = [
        f"# {ep_name} 转录文稿（带时间轴）\n",
        "# 编辑说明：删除不需要的段落块（序号行+文字行+空行），保留其余内容。",
        "# 不要修改时间轴数字。编辑完成后运行 cut_by_transcript.py。\n",
    ]

    for seg in segments:
        idx = seg["id"] + 1
        start = _fmt_time(seg["start"])
        end = _fmt_time(seg["end"])
        text = seg["text"].strip()
        lines.append(f"[{idx:03d}] {start} --> {end}")
        lines.append(text)
        lines.append("")

    output_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"✓ 文稿输出：{output_md}")
    print(f"  共 {len(segments)} 段")


def _fmt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def main():
    if len(sys.argv) < 4:
        print("用法：python scripts/merge_interview.py <轨道1> <轨道2> <输出目录>")
        sys.exit(1)

    track1 = Path(sys.argv[1])
    track2 = Path(sys.argv[2])
    out_dir = Path(sys.argv[3])

    for f in (track1, track2):
        if not f.exists():
            print(f"错误：文件不存在：{f}")
            sys.exit(1)

    out_dir.mkdir(parents=True, exist_ok=True)
    ep_name = out_dir.name  # 取目录名作为前缀，如 "EP05"
    merged = out_dir / f"{ep_name}_merged.wav"
    transcript = out_dir / f"{ep_name}_transcript.md"

    merge_tracks(track1, track2, merged)
    transcribe(merged, transcript, ep_name)

    print(f"\n下一步：")
    print(f"  1. 打开 {transcript} 编辑文稿（删除不要的段落块）")
    print(f"  2. python scripts/cut_by_transcript.py {transcript} {merged} {out_dir}/{ep_name}_cut.mp3")


if __name__ == "__main__":
    main()
