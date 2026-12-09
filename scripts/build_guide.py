"""Builds data/guide-<key>.json and data/<key>.m3u for the Forest City Live page.

Runs on GitHub Actions every few hours. For each playlist it:
  1. downloads the M3U and saves a copy next to the site (same-origin, no CORS trouble)
  2. reads the EPG address from the playlist header (x-tvg-url / url-tvg)
  3. streams the XMLTV guide, keeps only channels in the playlist and
     programmes from 2 hours ago to 14 hours ahead, and writes compact JSON.

Set LOCAL_DIR to test offline with local copies of the files.
"""
import gzip, io, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

PLAYLISTS = {
    "nam": "https://iptv-org.github.io/iptv/regions/nam.m3u",
    "ca": "https://iptv-org.github.io/iptv/countries/ca.m3u",
    "free": "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8",
}
BACK_H, AHEAD_H, DESC_LEN = 2, 14, 110
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
LOCAL = os.environ.get("LOCAL_DIR")


def fetch(url):
    if LOCAL:
        return open(os.path.join(LOCAL, os.path.basename(url.split("?")[0])), "rb")
    req = urllib.request.Request(url, headers={"User-Agent": "forest-city-live-guide/1.0"})
    return urllib.request.urlopen(req, timeout=120)


def norm(name):
    name = re.sub(r"\[.*?\]|\(.*?\)", "", name or "")
    return re.sub(r"[^a-z0-9]", "", name.lower())


def parse_m3u(text):
    header = text.split("\n", 1)[0]
    epgs = []
    for k in ("x-tvg-url", "url-tvg"):
        m = re.search(k + r'="([^"]+)"', header)
        if m:
            epgs += [u.strip() for u in m.group(1).split(",") if u.strip()]
    chans = []
    for m in re.finditer(r"#EXTINF[^\n]*", text):
        line = m.group(0)
        tid = re.search(r'tvg-id="([^"]*)"', line)
        chans.append({"id": tid.group(1) if tid else "", "name": line.rsplit(",", 1)[-1].strip()})
    return epgs, chans


def key_for(ch):
    return ch["id"] or "n:" + norm(ch["name"])


def xmltv_time(s):
    s = s.strip()
    fmt = "%Y%m%d%H%M%S %z" if " " in s else "%Y%m%d%H%M%S"
    dt = datetime.strptime(s if " " in s else s[:14], fmt)
    return int(dt.timestamp())


def build_guide(epg_urls, chans):
    ids = {c["id"]: key_for(c) for c in chans if c["id"]}
    names = {}
    for c in chans:
        names.setdefault(norm(c["name"]), key_for(c))
    now = int(time.time())
    lo, hi = now - BACK_H * 3600, now + AHEAD_H * 3600
    out, epg_map = {}, {}
    for url in epg_urls:
        try:
            raw = fetch(url)
            stream = gzip.GzipFile(fileobj=raw) if url.endswith(".gz") else raw
            for ev, el in ET.iterparse(stream, events=("end",)):
                if el.tag == "channel":
                    cid = el.get("id", "")
                    if cid in ids:
                        epg_map[cid] = ids[cid]
                    else:
                        for dn in el.findall("display-name"):
                            k = names.get(norm(dn.text))
                            if k:
                                epg_map[cid] = k
                                break
                    el.clear()
                elif el.tag == "programme":
                    k = epg_map.get(el.get("channel", ""))
                    if k:
                        try:
                            s, e = xmltv_time(el.get("start")), xmltv_time(el.get("stop"))
                        except Exception:
                            el.clear(); continue
                        if e > lo and s < hi:
                            t = (el.findtext("title") or "").strip()
                            d = (el.findtext("desc") or "").strip()
                            if len(d) > DESC_LEN:
                                d = d[:DESC_LEN].rsplit(" ", 1)[0] + "…"
                            out.setdefault(k, []).append([s // 60, e // 60, t, d])
                    el.clear()
        except Exception as exc:
            print(f"  guide {url} failed: {exc}", file=sys.stderr)
    for k in out:
        out[k].sort()
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    summary = {}
    for key, url in PLAYLISTS.items():
        print(f"{key}: {url}")
        try:
            text = fetch(url).read().decode("utf-8", "replace")
        except Exception as exc:
            print(f"  playlist failed: {exc}", file=sys.stderr)
            continue
        with open(os.path.join(OUT, f"{key}.m3u"), "w", encoding="utf-8") as f:
            f.write(text)
        epgs, chans = parse_m3u(text)
        guide = build_guide(epgs, chans)
        with open(os.path.join(OUT, f"guide-{key}.json"), "w", encoding="utf-8") as f:
            json.dump({"generated": int(time.time()), "ch": guide}, f, separators=(",", ":"), ensure_ascii=False)
        summary[key] = {"channels": len(chans), "with_guide": len(guide), "epg": epgs}
        print(f"  {len(chans)} channels, {len(guide)} with guide data")
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
