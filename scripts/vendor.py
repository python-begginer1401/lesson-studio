"""Prepare a pinned upstream renderer for static hosting and add caption compositing hook."""
from pathlib import Path
import hashlib,json,shutil,sys
repo=Path(sys.argv[1]); dest=Path('public/vendor/talkinghead');dest.mkdir(parents=True,exist_ok=True)
source=repo/'browser/web'; shutil.copy2(source/'engine.js',dest/'engine.js');shutil.copytree(source/'py',dest/'py',dirs_exist_ok=True)
files=['__init__.py','_compositor.py','detector.py','gestures.py','weights.py','mp203_index.json','ops/__init__.py','ops/audio2motion.py','ops/condition_handler.py','ops/crop.py','ops/eye_info.py','ops/get_mask.py','ops/motion_stitch.py','ops/smooth.py']
manifest={'package_revision':'887c7fc0581cd58ec68ab5f3951722befa861109','files':{}}
for f in files:
    rel='ampixa_talkinghead/'+f; p=dest/'py/pkg'/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(repo/rel,p);manifest['files'][rel]=hashlib.sha256(p.read_bytes()).hexdigest()
(dest/'py/pkg/manifest.json').write_text(json.dumps(manifest))
for f in ['LICENSE','NOTICE']:
    if (repo/f).exists():shutil.copy2(repo/f,dest/f)
p=dest/'engine.js';s=p.read_text();old='const vf = new VideoFrame(frame, {format: "RGBA", codedWidth: W, codedHeight: H, timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS)});';new='const overlay = onFrame.decorate?.(frame, W, H, i, plan.n);\n        const vf = overlay ? new VideoFrame(overlay, {timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS)}) : new VideoFrame(frame, {format: "RGBA", codedWidth: W, codedHeight: H, timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS)});'
assert s.count(old)==1,'Upstream frame encoder changed; review the caption patch.'
p.write_text('// Modified for Lesson Studio: optional on-screen caption compositing.\n'+s.replace(old,new))
