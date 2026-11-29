"""Read the official lesson schedules of the two masajid and write lessons.js + data/lessons.json.

Source: Presidency of Religious Affairs at the Grand Mosque and the Prophet's Mosque (prh.gov.sa).
        This is the same schedule feed its own public pages show. It lists the coming days only,
        so it has to be read again every few days.
Run   : python3 -I tools/fetch_lessons.py            read the feed now (2 requests) and rebuild
        python3 -I tools/fetch_lessons.py --offline  rebuild from the copies in source/lessons_raw
English names come from tools/lesson_names.json. Anything missing there is listed at the end and shown in Arabic only.
"""
import datetime
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "source", "lessons_raw")
FEED = "https://cpd.prh.gov.sa/api/v1/courses?mosque=%s"
PAGES = {"makkah": "https://prh.gov.sa/ar/almasjed_alharam/dourous", "madinah": "https://prh.gov.sa/ar/almasjed_alnabawi/dourous-madina"}
NAMES = json.load(open(os.path.join(ROOT, "tools", "lesson_names.json"), encoding="utf-8"))


def norm(s):
    s = re.sub("[ً-ٰٟـ]", "", s or "")
    s = s.replace("رحمه الله", " ").replace("صلى الله عليه وسلم", " ")
    s = re.sub("[أإآ]", "ا", s)
    s = re.sub(r"[\-–—()\r\n:،,.]", " ", s)
    return " ".join(s.split())


TITLES = {norm(k): v for k, v in NAMES["titles"].items()}


def research(name):
    try:
        return json.load(open(os.path.join(ROOT, "source", "research", name), encoding="utf-8"))
    except Exception:
        return {}


BIOS = research("bios.json")
BOOKS = {norm(k): v for k, v in research("books.json").items() if isinstance(v, dict) and str(v.get("url", "")).startswith("https://")}


def portrait(mosque, tid, pic):
    """Keep a small copy of the teacher's official portrait (img/teachers/<masjid>-<id>.jpg). New teachers are fetched once."""
    dst = os.path.join(ROOT, "img", "teachers", "%s-%s.jpg" % (mosque, tid))
    if os.path.exists(dst) or not pic or "--offline" in sys.argv:
        return
    try:
        req = urllib.request.Request("https://cpd.prh.gov.sa/storage/" + pic, headers={"User-Agent": "lesson-schedule-reader/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
        tmp = dst + ".src"
        open(tmp, "wb").write(raw)
        os.system('sips -Z 240 -s format jpeg -s formatOptions 72 "%s" --out "%s" >/dev/null 2>&1' % (tmp, dst))
        os.remove(tmp)
    except Exception as e:
        print("portrait not fetched for", mosque, tid, str(e)[:60])
missing = {"titles": set(), "teachers": set(), "places": set(), "slots": set()}


def fetch(mosque):
    req = urllib.request.Request(FEED % mosque, headers={"User-Agent": "lesson-schedule-reader/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read()
    json.loads(raw)
    open(os.path.join(RAW, "courses_%s.json" % mosque), "wb").write(raw)


def language(ar):
    for key, lang in NAMES["languages"]:
        if key in ar:
            return lang
    return "Arabic"


def title(ar):
    parts = [p.strip(" -\r\t") for p in ar.replace("\r", "").split("\n")]
    parts = [" ".join(p.split()) for p in parts if p.strip(" -\r\t")]
    en = []
    for p in parts:
        t = TITLES.get(norm(p))
        if not t:
            missing["titles"].add(p)
        en.append(t)
    links = []
    for p, t in zip(parts, en):
        b = BOOKS.get(norm(p))
        if b:
            links.append({"en": t or b.get("what", ""), "url": b["url"], "kind": b.get("kind", "read"), "site": b.get("site", ""), "what": b.get("what", "")})
    return " · ".join(parts), (" · ".join(en) if all(en) else ""), links


def build(mosque):
    rows = json.load(open(os.path.join(RAW, "courses_%s.json" % mosque), encoding="utf-8")).get("data") or []
    T, P = NAMES["teachers"].get(mosque, {}), NAMES["places"].get(mosque, {})
    teachers, places, lessons, live = {}, {}, [], ""
    for r in rows:
        slot = NAMES["slots"].get((r.get("course_time") or "").strip())
        if not slot:
            missing["slots"].add(r.get("course_time") or "?")
            continue
        im, pl = r.get("imam") or {}, r.get("place") or {}
        tid, pid = str(im.get("id", "")), str(pl.get("id", ""))
        if tid and tid not in teachers:
            ar = " ".join(x.strip() for x in (im.get("first_name_ar"), im.get("middle_name_ar"), im.get("last_name_ar")) if x)
            ar = " ".join(ar.replace(" :", " ").replace(":", " ").split())
            bio = (BIOS.get(mosque, {}).get(tid) or {})
            teachers[tid] = {"ar": ar, "en": T.get(tid, ""), "bio": bio.get("bio", ""), "src": [u for u in bio.get("sources", []) if str(u).startswith("https://")][:2]}
            portrait(mosque, tid, im.get("picture"))
            if tid not in T:
                missing["teachers"].add("%s %s %s" % (mosque, tid, ar))
        if pid and pid not in places:
            ar = " ".join((pl.get("name") or "").split())
            places[pid] = dict({"ar": ar}, **P.get(pid, {}))
            if pid not in P:
                missing["places"].add("%s %s %s" % (mosque, pid, ar))
        ar, en, links = title(r.get("name") or "")
        lessons.append({"d": r.get("course_day") or "", "s": slot, "t": tid, "p": pid, "ar": ar, "en": en, "lang": language(ar), "live": 1 if r.get("is_live") else 0, "bk": links})
        if r.get("is_live") and r.get("link_live"):
            live = r["link_live"].replace("http://", "https://")
    order = ["fajr", "dhuhr", "asr", "maghrib", "isha"]
    lessons.sort(key=lambda x: (x["d"], order.index(x["s"]), x["t"]))
    return {"page": PAGES[mosque], "live": live, "teachers": teachers, "places": places, "lessons": lessons}


def log_posting():
    """Remember each new timetable the day it first shows up, so the posting pattern can be worked out over time."""
    path = os.path.join(ROOT, "data", "posting_log.json")
    log = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    have = {(x["masjid"], x["entered"]) for x in log}
    for m in ("makkah", "madinah"):
        rows = json.load(open(os.path.join(RAW, "courses_%s.json" % m), encoding="utf-8")).get("data") or []
        for entered in sorted(set(r.get("created_at", "")[:10] for r in rows)):
            if entered and (m, entered) not in have:
                R = [r for r in rows if r.get("created_at", "")[:10] == entered]
                days = sorted(r.get("course_day") or "" for r in R)
                log.append({"masjid": m, "entered": entered, "first_seen": datetime.date.today().isoformat(), "classes_listed": len(R), "from": days[0], "to": days[-1]})
                print("NEW TIMETABLE for %s: entered %s, runs to %s" % (m, entered, days[-1]))
    json.dump(log, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    offline = "--offline" in sys.argv
    meta_path = os.path.join(RAW, "read.json")
    if not offline:
        for m in ("makkah", "madinah"):
            fetch(m)
        json.dump({"read": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")}, open(meta_path, "w"))
    log_posting()
    read = json.load(open(meta_path))["read"] if os.path.exists(meta_path) else datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")
    out = {"read": read, "source": "Presidency of Religious Affairs at the Grand Mosque and the Prophet's Mosque", "masjid": {m: build(m) for m in ("makkah", "madinah")}}
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    open(os.path.join(ROOT, "data", "lessons.json"), "w", encoding="utf-8").write(text)
    open(os.path.join(ROOT, "lessons.js"), "w", encoding="utf-8").write("/* Built by tools/fetch_lessons.py from the official schedule. Do not edit by hand. */\nwindow.UMRAH_LESSONS = " + text + ";\n")
    for m in ("makkah", "madinah"):
        d = out["masjid"][m]
        days = sorted(set(x["d"] for x in d["lessons"]))
        print("%s: %d lessons, %d teachers, %d places, days %s to %s, languages %s" % (m, len(d["lessons"]), len(d["teachers"]), len(d["places"]), days[0] if days else "-", days[-1] if days else "-", sorted(set(x["lang"] for x in d["lessons"]))))
    print("read:", read, "| wrote lessons.js and data/lessons.json,", len(text), "chars")
    for k, v in missing.items():
        if v:
            print("NO ENGLISH YET for %s:" % k)
            for x in sorted(v):
                print("   ", x)


main()
