"""Run by the website every few hours: read the official imam and muezzin list and replace prayers.json only when
the names or times changed. Anything broken or empty is thrown away, so the last good list stays online.
Only names, prayers and times are ever written (fetch_prayers.py drops everything else)."""
import json, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(H, "..", "prayers.json")
work = tempfile.mkdtemp()
os.makedirs(os.path.join(work, "tools"))
shutil.copy(os.path.join(H, "fetch_prayers.py"), os.path.join(work, "tools", "fetch_prayers.py"))
subprocess.run([sys.executable, "-I", os.path.join(work, "tools", "fetch_prayers.py")], check=True)
new = json.load(open(os.path.join(work, "data", "prayers.json"), encoding="utf-8"))
count = {m: len(new["masjid"][m]["days"]) for m in ("makkah", "madinah")}
if min(count.values()) == 0:
    sys.exit("No names for one of the mosques. The online list is left as it is.")
try:
    old = json.load(open(LIVE, encoding="utf-8"))
except Exception:
    old = {}
if old.get("masjid") == new["masjid"]:
    print("No change in the imam list, days:", count)
else:
    json.dump(new, open(LIVE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("prayers.json updated, days:", count)
