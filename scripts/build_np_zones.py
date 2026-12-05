"""下載國家公園署公開的國家公園使用分區 SHP，轉成 WGS84 GeoJSON（data/np_zones.geojson）。"""
import csv, io, json, os, re, sys, zipfile, urllib.request, urllib.parse, functools
print = functools.partial(print, flush=True)
import shapefile
from pyproj import CRS, Transformer
from shapely.geometry import shape, mapping

LIST_URL = "https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/81494989-3198-492B-A418-3F020B660E5F/resource/9D89A014-DA95-4A11-978C-B299795FF229/download"
UA = {"User-Agent": "Mozilla/5.0 land-map builder"}

def get(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@!$'()*[]~")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        return r.read()

def decode(b):
    for enc in ("utf-8-sig", "cp950", "big5hkscs"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")

# 探查 data.gov.tw API 格式（除錯用）
for probe in ["https://data.gov.tw/api/v2/rest/dataset/169507", "https://data.gov.tw/api/v2/rest/dataset?q=國家公園 分區&limit=50"]:
    try:
        print("探查", probe, decode(get(probe))[:3000])
    except Exception as e:
        print("探查失敗", probe, e)

rows = list(csv.reader(io.StringIO(decode(get(LIST_URL)))))
head, body = rows[0], rows[1:]
print("欄位:", head)
for r in body:
    print("  列:", r[0], "|", r[2] if len(r) > 2 else "", "|", r[-1])
url_i = next(i for i, h in enumerate(head) if "下載" in h or "File_URL" in h or "SHP" in h)
year_i = next((i for i, h in enumerate(head) if "年" in h and "公告" in h), None)

# 每座公園只取最新一版的使用分區圖
latest = {}
for r in body:
    if len(r) <= url_i or "分區" not in r[0] or not r[url_i].strip().lower().startswith("http"):
        continue
    park = re.split(r"國家(自然)?公園", r[0])[0].strip() or r[0]
    is_sea = "海域" in r[0]
    key = (park, is_sea)
    yr = int(re.sub(r"\D", "", r[year_i]) or 0) if year_i is not None else 0
    if key not in latest or yr >= latest[key][0]:
        latest[key] = (yr, r[0], r[url_i].strip())
print("選用:", *[f"{k} {v[1]} ({v[0]})" for k, v in latest.items()], sep="\n  ")

ZONE_RE = re.compile(r"(生態保護區|特別景觀區|史蹟保存區|遊憩區|一般管制區|生[一二三四五六七八九十\d]|特[一二三四五六七八九十\d]|史[一二三四五六七八九十\d]|遊[一二三四五六七八九十\d]|管[一二三四五六七八九十\d])")
FULL = {"生": "生態保護區", "特": "特別景觀區", "史": "史蹟保存區", "遊": "遊憩區", "管": "一般管制區"}

def zone_of(props):
    for v in props.values():
        m = ZONE_RE.search(str(v))
        if m:
            s = m.group(1)
            return FULL.get(s[0], s) if len(s) <= 3 else s, s
    return "未判讀", ""

features, errors = [], []
for (park, _), (yr, name, url) in latest.items():
    try:
        z = zipfile.ZipFile(io.BytesIO(get(url)))
    except Exception as e:
        print(f"下載失敗 {name}: {e}"); errors.append(f"{name}: {e}"); continue
    names = z.namelist()
    print(f"{name}: 壓縮檔內容 {names}")
    for shp in [n for n in names if n.lower().endswith(".shp")]:
        base = shp[:-4]
        pick = lambda ext: next((n for n in names if n.lower() == (base + ext).lower()), None)
        prj, cpg = pick(".prj"), pick(".cpg")
        enc = decode(z.read(cpg)).strip() if cpg else None
        src = CRS.from_wkt(decode(z.read(prj))) if prj else None
        tr = None
        if src is None or not src.is_geographic:
            tr = Transformer.from_crs(src or CRS.from_epsg(3826), 4326, always_xy=True)
        for e in ([enc] if enc else []) + ["utf-8", "cp950"]:
            try:
                rd = shapefile.Reader(shp=io.BytesIO(z.read(shp)), dbf=io.BytesIO(z.read(pick(".dbf"))), shx=io.BytesIO(z.read(pick(".shx"))), encoding=e)
                recs = [dict(s.record.as_dict()) for s in rd.iterShapeRecords()]
                shapes = rd.shapes()
                break
            except Exception:
                continue
        else:
            errors.append(f"{name}/{shp}: 讀不出"); continue
        for shp_obj, props in zip(shapes, recs):
            if not shp_obj.points:
                continue
            g = shape(shp_obj.__geo_interface__)
            if tr:
                from shapely.ops import transform
                g = transform(lambda x, y, z=None: tr.transform(x, y), g)
            g = g.simplify(0.00002, preserve_topology=True)
            if g.is_empty:
                continue
            zone, raw = zone_of(props)
            gj = json.loads(json.dumps(mapping(g)), parse_float=lambda s: round(float(s), 6))
            features.append({"type": "Feature", "geometry": gj, "properties": {"park": park + ("國家公園" if "自然" not in name else "國家自然公園"), "zone": zone, "code": raw, "src": f"{name}（{yr}）"}})
    print(f"{name}: 累計 {len(features)} 個圖徵")

os.makedirs("data", exist_ok=True)
out = {"type": "FeatureCollection", "generated": __import__("datetime").date.today().isoformat(), "features": features}
json.dump(out, open("data/np_zones.geojson", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
from collections import Counter
print("分區統計:", Counter(f["properties"]["zone"] for f in features))
if errors:
    print("錯誤:", *errors, sep="\n  ")
if not features:
    sys.exit("沒有轉出任何圖徵")
