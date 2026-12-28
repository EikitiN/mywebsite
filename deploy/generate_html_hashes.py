import hashlib
import json
import os

hashes = {}
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if not d.startswith(".")]
    for name in sorted(files):
        if name.endswith(".html"):
            path = os.path.normpath(os.path.join(root, name))
            try:
                with open(path, "rb") as f:
                    hashes[path] = hashlib.sha256(f.read()).hexdigest()
            except OSError as e:
                print(f"警告: {path} を読み込めませんでした ({e})")

os.makedirs("JSON", exist_ok=True)
with open("JSON/html-hashes.json", "w", encoding="utf-8") as out:
    json.dump(hashes, out, ensure_ascii=False, indent=2)