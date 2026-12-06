"""抓國土測繪中心各圖層的官方圖例（data/legends.json），並印出各服務的 CORS 狀況供除錯。"""
import json, os, re, urllib.request, urllib.parse, functools
print = functools.partial(print, flush=True)
LAYERS = ["LAND_OPENDATA", "LANDSECT", "URBAN", "nURBAN", "nURBAN1", "nURBAN2", "LUIMAP", "PARK", "WILDLIFE"]

def req(url, origin=None):
    h = {"Origin": origin} if origin else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
        return r.read(), dict(r.headers)

out = {}
for code in LAYERS:
    try:
        b, _ = req(f"https://api.nlsc.gov.tw/other/MapLayerInfo/{code}")
        info = json.loads(b)[0]
        html = info.get("layerInfo", "")
        imgs = re.findall(r'src=["\']?([^"\'\s>]+\.(?:png|jpg|gif))', html, re.I)
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        local = []
        os.makedirs("data/legend", exist_ok=True)
        for i, u in enumerate(imgs):
            try:
                b2, _ = req(urllib.parse.quote(u, safe=":/?&=%"))
                ext = os.path.splitext(u)[1].lower() or ".png"
                fn = f"data/legend/{code}_{i}{ext}"
                open(fn, "wb").write(b2); local.append(fn)
                print("  圖例下載", fn, len(b2), "bytes")
            except Exception as e:
                print("  圖例下載失敗", u, e)
        out[code] = {"name": info.get("layerName", code), "imgs": local, "info": text[:400], "date": info.get("layerDate", "")}
        print(code, out[code]["name"], imgs)
    except Exception as e:
        print("圖例失敗", code, e)
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/legends.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
