"""抓國土測繪中心各圖層的官方圖例（data/legends.json），並印出各服務的 CORS 狀況供除錯。"""
import json, os, re, urllib.request, functools
print = functools.partial(print, flush=True)
LAYERS = ["DMAPS", "LANDSECT", "URBAN", "nURBAN", "nURBAN1", "nURBAN2", "LUIMAP", "PARK", "WILDLIFE"]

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
        out[code] = {"name": info.get("layerName", code), "imgs": imgs, "info": text[:400], "date": info.get("layerDate", "")}
        print(code, out[code]["name"], imgs)
    except Exception as e:
        print("圖例失敗", code, e)
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/legends.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)

print("---- CORS 檢查（Access-Control-Allow-Origin）----")
for u in ["https://api.nlsc.gov.tw/other/TownVillagePointQuery/120.6847/24.1477/4326",
          "https://api.nlsc.gov.tw/other/LandUsePointQuery/120.6847/24.1477/4326",
          "https://wmts.nlsc.gov.tw/wmts/URBAN/default/GoogleMapsCompatible/17/109513/56108",
          "https://twland.ronny.tw/index/search?lands[]=%E8%87%BA%E5%8C%97%E5%B8%82,%E8%8F%AF%E8%88%88%E6%AE%B5%E4%B8%89%E5%B0%8F%E6%AE%B5,141",
          "https://wms.nlsc.gov.tw/wms?SERVICE=WMS&REQUEST=GetCapabilities&VERSION=1.1.1"]:
    try:
        b, h = req(u, "https://f28482125.github.io")
        acao = {k.lower(): v for k, v in h.items()}.get("access-control-allow-origin")
        print("CORS", acao, "|", len(b), "bytes |", u[:90])
        if "twland" in u: print("twland 回應:", b[:600].decode("utf-8", "replace"))
        if "LandUse" in u or "TownVillage" in u: print("回應:", b[:400].decode("utf-8", "replace"))
        if "GetCapabilities" in u:
            s = b.decode("utf-8", "replace")
            for m in re.finditer(r"<Layer([^>]*)>\s*<Name>([^<]+)</Name>\s*<Title>([^<]*)</Title>", s):
                if re.search(r"URBAN|LUI|PARK|DMAPS|LAND", m.group(2), re.I):
                    print("WMS圖層:", m.group(2), m.group(3), m.group(1).strip())
            print("GetFeatureInfo 格式:", re.findall(r"<GetFeatureInfo>.*?</GetFeatureInfo>", s, re.S)[:1][0][:600] if "<GetFeatureInfo>" in s else "無")
    except Exception as e:
        print("CORS 檢查失敗", u[:90], e)

print("---- GetFeatureInfo 試查 ----")
pts = {"臺中市區": (120.6847, 24.1477), "宜蘭壯圍鄉下": (121.80, 24.75)}
for lyr in ["URBAN", "nURBAN", "nURBAN2", "LUIMAP", "PARK"]:
    for nm, (x, y) in pts.items():
        d = 0.0005
        for fmt in ["application/json", "text/plain", "text/html"]:
            u = ("https://wms.nlsc.gov.tw/wms?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetFeatureInfo&SRS=EPSG:4326"
                 f"&BBOX={x-d},{y-d},{x+d},{y+d}&WIDTH=101&HEIGHT=101&X=50&Y=50&LAYERS={lyr}&QUERY_LAYERS={lyr}&INFO_FORMAT={fmt}&STYLES=&FORMAT=image/png")
            try:
                b, h = req(u, "https://f28482125.github.io")
                print("GFI", lyr, nm, fmt, "|", b[:500].decode("utf-8", "replace").replace("\n", " "))
            except Exception as e:
                print("GFI失敗", lyr, nm, fmt, e)
b, _ = req("https://twland.ronny.tw/index/search?lands[]=%E8%87%BA%E5%8C%97%E5%B8%82,%E8%8F%AF%E8%88%88%E6%AE%B5%E4%B8%89%E5%B0%8F%E6%AE%B5,141")
print("twland properties:", json.loads(b)["features"][0]["properties"])
