"""非都市土地使用分區（169538）與使用地編定（169539）→ 0.05 度分塊 JSON（data/luz/<kind>/<ix>_<iy>.json）。
資料來源：內政部國土管理署，政府資料開放授權條款第1版。"""
import io, json, math, os, shutil, sys, time, urllib.request, urllib.parse, zipfile, functools
from collections import defaultdict
import shapefile
from pyproj import CRS, Transformer
from shapely.geometry import shape, box
from shapely.ops import transform
print = functools.partial(print, flush=True)
UA = {"User-Agent": "land-map-builder/1.0 (+https://github.com/f28482125/land-map)"}
STEP = 0.05
KINDS = {"zone": (169538, ("使用分區", "使用分")), "use": (169539, ("使用_1", "使用地類別", "使用地名"))}
MAX_MB = float(os.environ.get("LUZ_MAX_MB", "350"))

def get(u, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe=":/?&=%"), headers=UA), timeout=600) as r:
                return r.read()
        except Exception as e:
            print("  重試", i + 1, e); time.sleep(5 * (i + 1))
    raise RuntimeError("下載失敗 " + u)

def label_field(fields, prefs):
    names = [f[0] for f in fields[1:]]
    for p in prefs:
        for n in names:
            if p in n and "代" not in n and "碼" not in n:
                return n
    return None

def q(ring):
    """差值編碼：第一點絕對值，之後每點存與前一點的差（單位 1e-5 度）。"""
    out, px, py = [], 0, 0
    for x, y in ring:
        ix, iy = round(x * 1e5), round(y * 1e5)
        if out and ix == px and iy == py:
            continue
        out += [ix - px, iy - py]; px, py = ix, iy
    return out

def build(kind):
    ds, prefs = KINDS[kind]
    meta = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{ds}"))["result"]
    print("====", kind, meta["title"], meta.get("modifiedDate"), "資源", len(meta["distribution"]))
    tiles = defaultdict(list); labels = {}; nfeat = 0
    for d in meta["distribution"]:
        name, url = d.get("resourceDescription"), d.get("resourceDownloadUrl")
        try:
            z = zipfile.ZipFile(io.BytesIO(get(url)))
        except Exception as e:
            print("  跳過", name, e); continue
        for shp in [n for n in z.namelist() if n.lower().endswith(".shp")]:
            base = shp[:-4]
            pick = lambda e: next((n for n in z.namelist() if n.lower() == (base + e).lower()), None)
            prj = pick(".prj"); cpg = pick(".cpg")
            src = CRS.from_wkt(z.read(prj).decode("utf-8", "replace")) if prj else CRS.from_epsg(3826)
            tr = None if src.is_geographic else Transformer.from_crs(src, 4326, always_xy=True)
            rd = None
            for enc in ([z.read(cpg).decode().strip()] if cpg else []) + ["utf-8", "cp950"]:
                try:
                    rd = shapefile.Reader(shp=io.BytesIO(z.read(shp)), dbf=io.BytesIO(z.read(pick(".dbf"))), shx=io.BytesIO(z.read(pick(".shx"))), encoding=enc)
                    rd.record(0); break
                except Exception:
                    rd = None
            if rd is None:
                print("  讀不出", name); continue
            lf = label_field(rd.fields, prefs)
            print(f"  {name}: {len(rd)} 筆，欄位 {[f[0] for f in rd.fields[1:]]} → 用「{lf}」")
            if not lf:
                continue
            for sr in rd.iterShapeRecords():
                if not sr.shape.points:
                    continue
                lab = str(sr.record[lf]).strip() or "（空白）"
                li = labels.setdefault(lab, len(labels))
                g = shape(sr.shape.__geo_interface__)
                if tr:
                    g = transform(lambda x, y, z=None: tr.transform(x, y), g)
                if not g.is_valid:
                    g = g.buffer(0)
                g = g.simplify(0.000008, preserve_topology=True)
                minx, miny, maxx, maxy = g.bounds
                for ix in range(math.floor(minx / STEP), math.floor(maxx / STEP) + 1):
                    for iy in range(math.floor(miny / STEP), math.floor(maxy / STEP) + 1):
                        part = g.intersection(box(ix * STEP, iy * STEP, (ix + 1) * STEP, (iy + 1) * STEP))
                        if part.is_empty:
                            continue
                        polys = [part] if part.geom_type == "Polygon" else [p for p in getattr(part, "geoms", []) if p.geom_type == "Polygon"]
                        for p in polys:
                            tiles[(ix, iy)].append([li, [q(p.exterior.coords)] + [q(h.coords) for h in p.interiors]])
                nfeat += 1
    out = f"data/luz/{kind}"
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    total = 0
    for (ix, iy), fs in tiles.items():
        b = json.dumps({"f": fs}, separators=(",", ":")).encode()
        open(f"{out}/{ix}_{iy}.json", "wb").write(b); total += len(b)
    lab_list = [None] * len(labels)
    for k, v in labels.items(): lab_list[v] = k
    json.dump({"labels": lab_list, "step": STEP, "scale": 1e5, "enc": "delta", "source": meta["title"], "modified": meta.get("modifiedDate"), "tiles": len(tiles)},
              open(f"{out}/meta.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{kind}: {nfeat} 圖徵，{len(tiles)} 塊，共 {total/1e6:.1f} MB，類別 {lab_list[:40]}")
    if total / 1e6 > MAX_MB:
        shutil.rmtree(out)
        print(f"{kind} 超過 {MAX_MB} MB 上限，不輸出"); return False
    return True

ok = [build(k) for k in (sys.argv[1:] or ["zone", "use"])]
if not any(ok):
    sys.exit(1)
