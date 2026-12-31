"""Tag each script and stylesheet in index.html with a hash of its contents, like js/app.js?v=1a2b3c4d

Browsers then load every changed file instead of mixing old and new copies, which can leave the page
blank. Run it after changing anything in js/ or css/.

Usage: python scripts/stamp.py
"""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "index.html"


def stamp(match):
    path = match[2]
    # Ignore line endings, which Git may change
    digest = hashlib.sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
    return f'{match[1]}{path}?v={digest}"'


old = PAGE.read_text("utf8")
new = re.sub(r'((?:src|href)=")((?:js|css)/[^"?]+)(?:\?v=\w+)?"', stamp, old)
PAGE.write_text(new, "utf8", newline="\n")
print("Updated index.html" if new != old else "Already up to date")
