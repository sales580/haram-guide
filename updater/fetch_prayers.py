"""Read who leads each prayer and who calls the adhan in the two masajid, and write imams.js + data/prayers.json.
Source: the data service behind the Presidency's own page (prh.gov.sa, "Imams and muezzins").
That service also returns staff e-mail addresses and phone numbers. ONLY names, prayers and times are kept,
and the full download is never written to disk.
Run: python3 tools/fetch_prayers.py
"""
import datetime as dt, io, json, os, re, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = "https://haramainflagsapi.prh.gov.sa/prayers?mosque=%s&take=1000000"
PAGES = {"makkah": "https://prh.gov.sa/ar/almasjed_alharam/imem-muadhen-makka",
         "madinah": "https://prh.gov.sa/ar/almasjed_alnabawi/imem-muadhen-madina"}
KEEP = ("fajr", "dhuhr", "asr", "maghrib", "isha")
KSA = dt.timezone(dt.timedelta(hours=3))

def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()

def name(p):
    """[Arabic, English]: first and last name, as the official page shows them."""
    if not p:
        return None
    ar = clean("%s %s" % (p.get("firstName") or "", p.get("lastName") or ""))
    en = clean("%s %s" % (p.get("firstNameEn") or "", p.get("lastNameEn") or ""))
    out = [ar[:80], en[:80]]
    return out if (ar or en) and not re.search(r"@|\d{5}", ar + en) else None

def read(mosque, today):
    req = urllib.request.Request(FEED % mosque, headers={"User-Agent": "lesson-schedule-reader/1.0", "Accept": "application/json"})
    rows = json.loads(urllib.request.urlopen(req, timeout=120).read())
    days = {}
    for r in rows:
        if r.get("deletedAt") or r.get("isExtra") or r.get("prayer") not in KEEP:
            continue
        at = dt.datetime.fromisoformat(r["datetimestampz"].replace("Z", "+00:00")).astimezone(KSA)
        if not (today - dt.timedelta(days=1) <= at.date() <= today + dt.timedelta(days=13)):
            continue
        row = {"at": at.strftime("%H:%M")}
        for src, key in (("imam", "i"), ("muezzin", "m")):
            n = name(r.get(src))
            if n:
                row[key] = n
        days.setdefault(at.date().isoformat(), {})[r["prayer"]] = row
    # a day is worth showing once at least one name has been announced for it
    return {d: v for d, v in sorted(days.items()) if any("i" in r or "m" in r for r in v.values())}

def main():
    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(KSA).date()
    out = {"read": now.strftime("%Y-%m-%dT%H:%MZ"), "source": "Presidency of Religious Affairs at the Grand Mosque and the Prophet's Mosque", "masjid": {}}
    for m, q in (("makkah", "mecca"), ("madinah", "madinah")):
        days = read(q, today)
        if not days:
            sys.exit("no names found for %s; nothing written" % m)
        out["masjid"][m] = {"page": PAGES[m], "days": days}
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    assert not re.search(r'"(email|phone)"|[\w.]+@[\w-]+\.\w', text), "contact details must never be kept"
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    io.open(os.path.join(ROOT, "data", "prayers.json"), "w", encoding="utf-8").write(text)
    io.open(os.path.join(ROOT, "imams.js"), "w", encoding="utf-8").write("window.UMRAH_PRAYERS = " + text + ";\n")
    for m in out["masjid"]:
        d = list(out["masjid"][m]["days"])
        print(m, len(d), "days,", d[0], "to", d[-1])
    print("wrote imams.js and data/prayers.json,", len(text), "characters")

if __name__ == "__main__":
    main()
