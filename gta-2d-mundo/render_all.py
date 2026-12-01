#!/usr/bin/env python3
"""render_all.py -- repinta todos los EXR de un directorio y ensambla el mp4 (15 fps -> 30 fps interpolado)."""
import sys, os, glob, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from multiprocessing import Pool
import numpy as np
from PIL import Image
from compositor.stylize import read_frame, stylize
FR = sys.argv[1] if len(sys.argv) > 1 else '/tmp/claude-0/frames'
OUT = os.path.join(HERE, 'out'); ST = '/tmp/claude-0/styled'
os.makedirs(ST, exist_ok=True)
def work(p):
    i = int(os.path.basename(p)[1:5])
    Image.fromarray(stylize(read_frame(p), i)).save(f'{ST}/s{i:04d}.png')
    return i
if __name__ == '__main__':
    fs = sorted(glob.glob(f'{FR}/f*_.exr'))
    with Pool(3) as p:
        for k, i in enumerate(p.imap(work, fs)):
            if k % 20 == 0: print('styled', k, '/', len(fs), flush=True)
    name = sys.argv[2] if len(sys.argv) > 2 else 'gta_v2_10s.mp4'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '15', '-i', f'{ST}/s%04d.png', '-vf', 'minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,trim=duration=10,setpts=PTS-STARTPTS',
           '-c:v', 'libx264', '-crf', '23', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(OUT, name)]
    subprocess.run(cmd, check=True); print('OK', name)
