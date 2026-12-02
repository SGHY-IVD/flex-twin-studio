"""Encode real startup frames with their observed timestamps, without interpolating motion."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image


def encode(folder, dest, presentation=False):
    folder=folder.resolve()
    timestamps=json.loads((folder/('presentation.json' if presentation else 'times.json')).read_text())
    if len(timestamps)<5:
        raise ValueError('Too few distinct post-splash frames for a useful clip')
    files=[folder/f'{i:03}.jpg' for i in range(len(timestamps))]
    with Image.open(files[0]) as first:
        if first.width<420:raise ValueError('Source frames too small for an opening preview')
    with tempfile.NamedTemporaryFile(mode='w',suffix='.ffconcat') as script:
        script.write('ffconcat version 1.0\n')
        for i,image in enumerate(files):
            duration=((timestamps[i+1]-timestamps[i])/1000 if i+1<len(files) else 1.0)
            script.write(f"file '{image}'\nduration {duration:.6f}\n")
        script.write(f"file '{files[-1]}'\n")
        script.flush()
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',script.name,'-vf',
            'pad=ceil(iw/2)*2:ceil(ih/2)*2,fps=24','-c:v','libx264','-pix_fmt','yuv420p','-crf','18',
            '-t',f'{(timestamps[-1]-timestamps[0])/1000+1:.4f}','-movflags','+faststart',str(dest)],check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frames',type=Path);p.add_argument('mp4',type=Path)
    p.add_argument('--presentation',action='store_true',help='Replay observed frames on the animation’s presentation timestamps')
    a=p.parse_args();encode(a.frames,a.mp4,a.presentation)
