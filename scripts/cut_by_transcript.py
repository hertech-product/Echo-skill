"""
cut_by_transcript.py
按编辑后的转录文稿剪辑音频，拼接保留的段落输出最终文件。
自动识别三种文稿格式。

用法:
  python scripts/cut_by_transcript.py <文稿> <合并音轨.wav> <输出.mp3>
  python scripts/cut_by_transcript.py drafts/EP01/EP01_transcript.srt \
      drafts/EP01/EP01_merged.wav \
      drafts/EP01/EP01_cut.mp3

支持三种文稿格式：

格式A（merge_interview.py / Whisper，有明确结束时间）:
  [001] 00:00:05.000 --> 00:00:12.340
  文字内容

格式B（transcribe_asr.py / ASR，只有开始时间）:
  [00:00:05] 文字内容
  [00:00:12] 下一段文字

  格式B 的结束时间由下一段的开始时间推导，最后一段延伸至音频末尾。
  ⚠️  删行会导致被删段的时长并入相邻段，推荐改用格式C（SRT）。

格式C（SRT，有明确起止时间）:
  1
  00:00:05,000 --> 00:00:12,340
  文字内容

  删除整个 SRT 块（序号+时间行+文字行）即可精确去掉该段音频，不影响相邻段。

删除方式：格式A删整个块，格式B删整行，格式C删整个块（序号+时间+文字）。
"""

import re
import subprocess
import sys
from pathlib import Path

TMP_DIR = Path("/tmp/podcast_cut")

# 格式A: [001] HH:MM:SS.mmm --> HH:MM:SS.mmm
WHISPER_RE = re.compile(
    r"^\[(\d+)\]\s+(\d{2}:\d{2}:\d{2}\.\d+)\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d+)$"
)
# 格式B: [HH:MM:SS] 文字
ASR_RE = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\]\s+(.+)$")
# 格式C SRT: HH:MM:SS,mmm --> HH:MM:SS,mmm
SRT_RE = re.compile(
    r"^(\d{2}:\d{2}:\d{2},\d+)\s+-->\s+(\d{2}:\d{2}:\d{2},\d+)$"
)


def get_audio_duration(audio_path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(audio_path)],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def parse_transcript(md_path: Path, audio_path: Path) -> list[tuple[str, str]]:
    """
    自动识别格式，返回保留段落的 [(start, end), ...] 列表。
    时间格式统一为 'HH:MM:SS.mmm'。
    """
    lines = md_path.read_text(encoding="utf-8").splitlines()

    # 检测格式：扫描前50行，看哪种格式先匹配到
    fmt = None
    for line in lines[:50]:
        if WHISPER_RE.match(line.strip()):
            fmt = "whisper"
            break
        if SRT_RE.match(line.strip()):
            fmt = "srt"
            break
        if ASR_RE.match(line.strip()):
            fmt = "asr"
            break

    if fmt is None:
        return []

    if fmt == "whisper":
        segments = []
        for line in lines:
            m = WHISPER_RE.match(line.strip())
            if m:
                segments.append((m.group(2), m.group(3)))
        return segments

    elif fmt == "srt":
        # SRT 格式：每个块有明确的起止时间，删块即精确删段
        segments = []
        for line in lines:
            m = SRT_RE.match(line.strip())
            if m:
                # SRT 用逗号分隔毫秒，转为点号统一格式
                start = m.group(1).replace(",", ".")
                end = m.group(2).replace(",", ".")
                segments.append((start, end))
        return segments

    else:  # asr
        # 尝试从同名 .srt 文件加载精确结束时间
        srt_path = md_path.with_suffix(".srt")
        srt_end_map: dict[str, str] = {}  # start_ts → end_ts
        if srt_path.exists():
            for srt_line in srt_path.read_text(encoding="utf-8").splitlines():
                sm = SRT_RE.match(srt_line.strip())
                if sm:
                    # SRT 时间格式 HH:MM:SS,mmm → 统一为 HH:MM:SS.mmm
                    s_start = sm.group(1).replace(",", ".")
                    s_end = sm.group(2).replace(",", ".")
                    # 用秒数精度匹配（忽略毫秒差异）
                    srt_end_map[s_start[:8]] = s_end  # 仅保留 HH:MM:SS 前缀做索引

        # 收集所有保留行的时间戳
        entries = []
        for line in lines:
            m = ASR_RE.match(line.strip())
            if m:
                t = m.group(1) + ".000"  # HH:MM:SS → HH:MM:SS.000
                entries.append(t)

        if not entries:
            return []

        audio_end = _seconds_to_ts(get_audio_duration(audio_path))
        segments = []
        for i, start in enumerate(entries):
            if srt_end_map:
                # 用 SRT 精确结束时间，避免删行导致时段膨胀
                end = srt_end_map.get(start[:8], entries[i + 1] if i + 1 < len(entries) else audio_end)
            else:
                end = entries[i + 1] if i + 1 < len(entries) else audio_end
            segments.append((start, end))
        return segments


def _seconds_to_ts(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:06.3f}"


def time_to_seconds(t: str) -> float:
    """'HH:MM:SS.mmm' → 秒数。"""
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def extract_segment(audio: Path, start: str, end: str, out: Path):
    subprocess.run(
        [
            "ffmpeg",
            "-i", str(audio),
            "-ss", str(time_to_seconds(start)),
            "-to", str(time_to_seconds(end)),
            "-ar", "44100",
            "-ac", "1",
            str(out),
            "-y",
        ],
        check=True,
        capture_output=True,
    )


def main():
    if len(sys.argv) < 4:
        print("用法：python scripts/cut_by_transcript.py <文稿.md> <音轨.wav> <输出.mp3>")
        sys.exit(1)

    transcript_path = Path(sys.argv[1])
    audio_path = Path(sys.argv[2])
    output_path = Path(sys.argv[3])

    for f in (transcript_path, audio_path):
        if not f.exists():
            print(f"错误：文件不存在：{f}")
            sys.exit(1)

    TMP_DIR.mkdir(exist_ok=True)

    print("解析文稿...")
    segments = parse_transcript(transcript_path, audio_path)
    if not segments:
        print("错误：文稿中未找到有效段落，请检查格式。")
        sys.exit(1)
    print(f"  保留 {len(segments)} 段")

    print("\n提取音频片段...")
    seg_files = []
    for i, (start, end) in enumerate(segments):
        out = TMP_DIR / f"seg_{i:04d}.wav"
        extract_segment(audio_path, start, end, out)
        seg_files.append(out)
        if i % 10 == 0:
            print(f"  {i+1}/{len(segments)}")

    print(f"\n拼接 {len(seg_files)} 段...")
    list_file = TMP_DIR / "concat.txt"
    list_file.write_text("\n".join(f"file '{f}'" for f in seg_files))
    merged_wav = TMP_DIR / "merged.wav"
    subprocess.run(
        [
            "ffmpeg", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-ar", "44100", "-ac", "1",
            str(merged_wav), "-y",
        ],
        check=True,
        capture_output=True,
    )

    subprocess.run(
        ["ffmpeg", "-i", str(merged_wav), "-codec:a", "libmp3lame", "-qscale:a", "2",
         str(output_path), "-y"],
        check=True,
        capture_output=True,
    )

    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(output_path)],
        capture_output=True, text=True,
    )
    duration = float(result.stdout.strip())
    m, s = divmod(int(duration), 60)

    print(f"\n✓ 完成：{output_path}")
    print(f"  时长：{m}分{s}秒")
    print(f"\n下一步：Cleanvoice 去噪 → python scripts/cleanvoice_upload.py {output_path}")


if __name__ == "__main__":
    main()
