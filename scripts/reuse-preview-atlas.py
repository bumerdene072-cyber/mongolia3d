"""Restore ONLY the verified atlas files from prior actual preview; avoid API rate limit."""
import hashlib,zipfile,urllib.request,shutil
from pathlib import Path,PurePosixPath
url="https://github.com/bumerdene072-cyber/mongolia3d/releases/download/web-preview-46772270319/mongolia3d-interactive-preview.zip"
p=Path("preview-atlas.zip")
urllib.request.urlretrieve(url,p)
with p.open("rb") as f:
    if hashlib.file_digest(f,"sha256").hexdigest()!="f793040921f0fea16538b762718a99654744cf09310c20a7e57ee80da3ec1c1d":raise ValueError("Preview archive hash mismatch")
with zipfile.ZipFile(p) as z:
    total=0
    for entry in z.infolist():
        name=PurePosixPath(entry.filename)
        if entry.is_dir() or not (name.parts[0] in ("tiles","atlas-models","atlas-reports") or str(name)=="data/local-atlas.json"):continue
        if name.is_absolute() or ".." in name.parts:raise ValueError("Unexpected path")
        total+=entry.file_size
        if total>300_000_000:raise ValueError("Atlas exceeds extraction cap")
        dest=Path("public").joinpath(*name.parts);dest.parent.mkdir(parents=True,exist_ok=True)
        with z.open(entry) as src,dest.open("wb") as dst:shutil.copyfileobj(src,dst)
assert Path("public/data/local-atlas.json").exists()
p.unlink()
