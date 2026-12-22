"""Emit downscaled synthetic previews for CI reviewers. Never accepts user files."""
from pathlib import Path
from PIL import Image
import base64
import io

for lang in ['ar','en']:
    for width in [1440,390,820,375,430,768,1024,1366,1920]:
        name=f"{lang}-{width}"
        path=Path("evidence")/(name+".jpg")
        if not path.exists():
            continue
        image=Image.open(path)
        image.thumbnail((1100 if width==1440 else 820 if width==820 else 720,1550))
        out=io.BytesIO()
        image.save(out,format="JPEG",quality=73 if width in [1440,390,820] else 52,optimize=True)
        data=base64.b64encode(out.getvalue()).decode()
        for n in range(0,len(data),6000):
            print(f"REVIEW {name} {n} {data[n:n+6000]}")
