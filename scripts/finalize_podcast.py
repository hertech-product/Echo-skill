"""
finalize_podcast.py
精剪指定时间段 + 加配乐，输出最终播客文件。

用法:
  python scripts/finalize_podcast.py --input <clean.mp3> --output <final.mp3> [--music <music.mp3>]

示例:
  python scripts/finalize_podcast.py \
      --input drafts/EP01/EP01_clean.mp3 \
      --output drafts/EP01/EP01_final.mp3 \
      --music drafts/music.mp3

精剪配置：编辑下方 KEEP 列表，指定需要【保留】的片段（秒）：
  KEEP = [
      (0, 120),      # 保留 0:00-2:00
      (180, None),   # 保留 3:00 到结尾
  ]
  KEEP = None        # 不剪切，保留全段
"""

import argparse
import subprocess
from pathlib import Path

TMP = Path("/tmp/podcast_final")
TMP.mkdir(exist_ok=True)

# ── 精剪配置（由 Claude 根据用户需求修改）────────────────────────────────────
# 每个元组为 (start_sec, end_sec)，end_sec=None 表示到文件末尾
# 设为 None 则跳过精剪，保留全段
KEEP = None
# ─────────────────────────────────────────────────────────────────────────────

MUSIC_FADE = 2  # 配乐淡入/淡出秒数


def get_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True
    )
    return float(r.stdout.strip())


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def main():
    parser = argparse.ArgumentParser(description="精剪播客音频并加配乐")
    parser.add_argument("--input", required=True, help="输入文件（Cleanvoice 处理后的 mp3）")
    parser.add_argument("--output", required=True, help="输出文件路径")
    parser.add_argument("--music", default=None, help="配乐文件路径（可选）")
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    music_path = Path(args.music) if args.music else None

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 精剪
    if KEEP is not None:
        print("提取保留片段...")
        seg_files = []
        for i, (start, end) in enumerate(KEEP):
            out = TMP / f"seg_{i:02d}.wav"
            cmd = ["ffmpeg", "-i", str(input_path), "-ss", str(start)]
            if end is not None:
                cmd += ["-to", str(end)]
            cmd += ["-ar", "44100", "-ac", "1", str(out), "-y"]
            run(cmd)
            label = f"{start//60}:{start%60:02d} - {f'{end//60}:{end%60:02d}' if end else 'end'}"
            print(f"  ✓ 段落 {i+1}: {label}")
            seg_files.append(out)
    else:
        print("不精剪，使用完整音频...")
        seg_files = [TMP / "seg_full.wav"]
        run(["ffmpeg", "-i", str(input_path), "-ar", "44100", "-ac", "1",
             str(seg_files[0]), "-y"])

    # 配乐
    if music_path and music_path.exists():
        print("\n生成配乐...")
        music_dur = get_duration(music_path)

        intro_wav = TMP / "music_intro.wav"
        run(["ffmpeg", "-i", str(music_path),
             "-af", f"afade=t=out:st={music_dur - MUSIC_FADE}:d={MUSIC_FADE}",
             "-ar", "44100", "-ac", "1", str(intro_wav), "-y"])
        print(f"  ✓ 开场配乐（{music_dur:.0f}s，末尾淡出）")

        outro_wav = TMP / "music_outro.wav"
        run(["ffmpeg", "-i", str(music_path),
             "-af", f"afade=t=in:st=0:d={MUSIC_FADE}",
             "-ar", "44100", "-ac", "1", str(outro_wav), "-y"])
        print(f"  ✓ 结尾配乐（{music_dur:.0f}s，开头淡入）")

        all_files = [intro_wav] + seg_files + [outro_wav]
    elif music_path:
        print(f"\n⚠ 未找到配乐文件 {music_path}，跳过")
        all_files = seg_files
    else:
        print("\n未指定配乐，跳过")
        all_files = seg_files

    print("\n拼接...")
    list_file = TMP / "concat.txt"
    list_file.write_text("\n".join(f"file '{f}'" for f in all_files))
    merged = TMP / "merged.wav"
    run(["ffmpeg", "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-ar", "44100", "-ac", "1", str(merged), "-y"])

    run(["ffmpeg", "-i", str(merged), "-codec:a", "libmp3lame", "-qscale:a", "2",
         str(output_path), "-y"])

    duration = get_duration(output_path)
    m, s = divmod(int(duration), 60)
    print(f"\n✓ 完成：{output_path}")
    print(f"  时长：{m}分{s}秒")


if __name__ == "__main__":
    main()
