"""Verify every listed relative file in the delivered package."""
import hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
paths=set()
for row in (root/'SHA256SUMS.txt').read_text(encoding='utf-8-sig').splitlines():
    digest,name=row.split('  ',1)
    item=(root/name).resolve()
    if not item.is_relative_to(root) or name in paths or not item.is_file():
        raise SystemExit('Missing or unsafe entry '+name)
    with item.open('rb') as blob:got=hashlib.file_digest(blob,'sha256').hexdigest()
    if got!=digest:raise SystemExit('Changed '+name)
    paths.add(name)
print('VERIFIED',len(paths),'files')
