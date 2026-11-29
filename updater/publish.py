"""Run by the website every few hours: read the official class feed and replace lessons.json only when the classes changed.
Anything broken or empty is thrown away, so the last good list stays online."""
import json, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(H, "..", "lessons.json")
work = tempfile.mkdtemp()
for d in ("tools", "source/research", "source/lessons_raw", "data", "img/teachers"):
    os.makedirs(os.path.join(work, d), exist_ok=True)
for name, to in (("fetch_lessons.py", "tools"), ("lesson_names.json", "tools"), ("bios.json", "source/research"), ("books.json", "source/research")):
    shutil.copy(os.path.join(H, name), os.path.join(work, to, name))
subprocess.run([sys.executable, "-I", os.path.join(work, "tools", "fetch_lessons.py")], check=True)
new = json.load(open(os.path.join(work, "data", "lessons.json"), encoding="utf-8"))
count = {m: len(new["masjid"][m]["lessons"]) for m in ("makkah", "madinah")}
if sum(count.values()) == 0:
    sys.exit("The feed returned no classes at all. The online list is left as it is.")
try:
    old = json.load(open(LIVE, encoding="utf-8"))
except Exception:
    old = {}
if old.get("masjid") == new["masjid"]:
    print("No change in the classes:", count)
else:
    json.dump(new, open(LIVE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("lessons.json updated:", count)
