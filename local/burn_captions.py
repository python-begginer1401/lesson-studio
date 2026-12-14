"""Burn an existing SRT subtitle file into a video without shell interpolation."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

def burn(video: Path, subtitles: Path, output: Path, ffmpeg: str = 'ffmpeg') -> None:
    video, subtitles, output = video.resolve(strict=True), subtitles.resolve(strict=True), output.resolve()
    if output in (video, subtitles):
        raise ValueError('Output must differ from the input files')
    executable = shutil.which(ffmpeg) if os.path.sep not in ffmpeg else str(Path(ffmpeg).resolve(strict=True))
    if not executable:
        raise FileNotFoundError('FFmpeg is not installed')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='lesson-captions-') as temp:
        shutil.copyfile(subtitles, Path(temp) / 'captions.srt')
        style = 'FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H88000000,BorderStyle=3,Outline=1,Alignment=2,MarginV=25'
        with tempfile.NamedTemporaryFile(prefix='.lesson-', suffix='.mp4', dir=output.parent, delete=False) as f:
            temporary_output = Path(f.name)
        try:
            subprocess.run([executable, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(video), '-vf', f"subtitles=captions.srt:force_style='{style}'", '-c:v', 'libx264', '-c:a', 'copy', str(temporary_output)], cwd=temp, check=True)
            if not temporary_output.stat().st_size:
                raise RuntimeError('Captioned video is empty')
            os.replace(temporary_output, output)
        finally:
            temporary_output.unlink(missing_ok=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('video', type=Path)
    parser.add_argument('subtitles', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    burn(args.video, args.subtitles, args.output, args.ffmpeg)
