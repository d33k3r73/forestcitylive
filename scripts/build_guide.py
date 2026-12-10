"""Builds data/<key>.m3u and data/guide-<key>.json for the Forest City Live page."""
import gzip, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "data")
LOCAL = os.environ.get("LOCAL_DIR")
MAX_GUIDE_BYTES = 4_000_000
DESC_LEN = 110


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def is_web(src):
    return re.match(r"https?://", src or "", re.I) is not None


def open_source(src):
    if not is_web(src):
        return open(os.path.join(ROOT, src), "rb")
    if LOCAL:
        return open(os.path.join(LOCAL, os.path.basename(src.split("?")[0])), "rb")
    req = urllib.request.Request(src, headers={"User-Agent": "forest-city-live-guide/2.0"})
    return urllib.request.urlopen(req, timeout=180)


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
        grp = re.search(r'group-title="([^"]*)"', line)
        chans.append({
            "id": tid.group(1) if tid else "",
            "name": line.rsplit(",", 1)[-1].strip(),
            "cats": [c.strip() for c in (grp.group(1) if grp else "Undefined").split(";") if c.strip()],
        })
    return epgs, chans


def key_for(ch):
    return ch["id"] or "n:" + norm(ch["name"])


def xmltv_time(s):
    s = s.strip()
    if " " in s:
        return int(datetime.strptime(s, "%Y%m%d%H%M%S %z").timestamp())
    return int(datetime.strptime(s[:14], "%Y%m%d%H%M%S").timestamp())


def visible(chans, cfg):
    hide = set(cfg.get("hide_channels", []))
    hide_cats = set(cfg.get("hide_categories", []))
    rename = cfg.get("rename_categories", {})
    mine = {n for lst in cfg.get("my_categories", {}).values() for n in lst}
    drop_in_hidden = cfg.get("hide_channels_in_hidden_categories", True)
    out = []
    for c in chans:
        if c["name"] in hide or (c["id"] and c["id"] in hide):
            continue
        cats = [rename.get(x, x) for x in c["cats"]]
        if drop_in_hidden and c["name"] not in mine and cats and all(x in hide_cats for x in cats):
            continue
        out.append(c)
    return out


def build_guide(epg_srcs, chans, hours, with_desc):
    ids = {c["id"]: key_for(c) for c in chans if c["id"]}
    names = {}
    for c in chans:
        names.setdefault(norm(c["name"]), key_for(c))
    now = int(time.time())
    lo, hi = now - 2 * 3600, now + hours * 3600
    out = {}
    for src in epg_srcs:
        epg_map = {}
        try:
            raw = open_source(src)
            stream = gzip.GzipFile(fileobj=raw) if src.lower().endswith(".gz") else raw
            for _, el in ET.iterparse(stream, events=("end",)):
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
                            el.clear()
                            continue
                        if e > lo and s < hi:
                            t = (el.findtext("title") or "").strip()
                            d = (el.findtext("desc") or "").strip() if with_desc else ""
                            if len(d) > DESC_LEN:
                                d = d[:DESC_LEN].rsplit(" ", 1)[0] + "…"
                            out.setdefault(k, {})[s] = [s // 60, e // 60, t, d]
                    el.clear()
            print(f"    guide {src}: ok")
        except Exception as exc:
            print(f"    guide {src} failed: {exc}", file=sys.stderr)
    return {k: [v[s] for s in sorted(v)] for k, v in out.items()}


def main():
    cfg = load_config()
    os.makedirs(OUT, exist_ok=True)
    hours = int(cfg.get("guide_hours", 12))
    want_desc = bool(cfg.get("guide_descriptions", True))
    summary = {}
    for p in cfg.get("playlists", []):
        key, src = p["key"], p["m3u"]
        print(f"{key}: {src}")
        text = ""
        
        # --- NEW XTREAM API FALLBACK LOGIC ---
        try:
            # First, try the normal M3U link
            text = open_source(src).read().decode("utf-8", "replace")
            if not text.startswith("#EXTM3U"):
                raise Exception("Not a valid M3U file (Blocked by provider?)")
        except Exception as exc:
            print(f"  playlist failed ({exc}). Trying Xtream API...")
            if "api" in p:
                try:
                    api = p["api"]
                    api_url = f"{api['url']}/player_api.php?username={api['user']}&password={api['pass']}&action=get_live_streams"
                    req = urllib.request.Request(api_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=180) as response:
                        streams = json.loads(response.read().decode("utf-8"))
                    
                    text = "#EXTM3U\n"
                    for s in streams:
                        name = s.get("name", "Unknown")
                        stream_id = s.get("stream_id")
                        cat_id = s.get("category_id", "")
                        icon = s.get("stream_icon", "")
                        text += f'#EXTINF:-1 tvg-id="{stream_id}" tvg-logo="{icon}" group-title="Live TV",{name}\n'
                        text += f'/live/{api["user"]}/{api["pass"]}/{stream_id}.ts\n'
                    print(f"  Successfully pulled {len(streams)} channels via API.")
                except Exception as api_exc:
                    print(f"  API failed too: {api_exc}", file=sys.stderr)
                    continue
            else:
                continue
        # -------------------------------------

        merged_epgs = []
        for m in p.get("merge", []):
            try:
                extra = open_source(m["m3u"]).read().decode("utf-8", "replace")
            except Exception as exc:
                print(f"  merge {m['m3u']} failed: {exc}", file=sys.stderr)
                continue
            mh, _ = parse_m3u(extra)
            merged_epgs += mh if "auto" in m.get("epg", ["auto"]) else []
            merged_epgs += [e for e in m.get("epg", []) if e != "auto"]
            prefix, upper = m.get("group_prefix", ""), m.get("uppercase", False)
            def regroup(match):
                g = match.group(1) or "Other"
                g = g.upper() if upper else g
                return f'group-title="{prefix}{g}"'
            body = re.sub(r"^#EXTM3U[^\n]*\n?", "", extra.lstrip("﻿"))
            body = re.sub(r'group-title="([^"]*)"', regroup, body)
            text = text.rstrip("\n") + "\n" + body.strip("\n") + "\n"
            print(f"  merged {m['m3u']}")
        with open(os.path.join(OUT, f"{key}.m3u"), "w", encoding="utf-8") as f:
            f.write(text)
        header_epgs, chans = parse_m3u(text)
        epgs = []
        for e in p.get("epg", ["auto"]):
            epgs += header_epgs if e == "auto" else [e]
        epgs += [e for e in merged_epgs if e not in epgs]
        shown = visible(chans, cfg)
        guide = build_guide(epgs, shown, hours, want_desc)
        body = json.dumps({"generated": int(time.time()), "ch": guide}, separators=(",", ":"), ensure_ascii=False)
        if len(body.encode()) > MAX_GUIDE_BYTES and want_desc:
            for lst in guide.values():
                for row in lst:
                    row[3] = ""
            body = json.dumps({"generated": int(time.time()), "ch": guide}, separators=(",", ":"), ensure_ascii=False)
        with open(os.path.join(OUT, f"guide-{key}.json"), "w", encoding="utf-8") as f:
            f.write(body)
        summary[key] = {"channels": len(chans), "shown": len(shown), "with_guide": len(guide),
                        "guide_mb": round(len(body.encode()) / 1e6, 2), "epg": epgs}
        print(f"  {len(chans)} channels, {len(shown)} shown, {len(guide)} with guide, {summary[key]['guide_mb']} MB")
    for name in os.listdir(OUT):
        k = re.sub(r"^guide-|\.json$|\.m3u$", "", name)
        if name != "summary.json" and k not in {p["key"] for p in cfg.get("playlists", [])}:
            os.remove(os.path.join(OUT, name))
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()