"""一次性探查：非都市土地使用分區圖(169538)、使用地編定圖(169539)的檔案結構。"""
import io, json, urllib.request, urllib.parse, zipfile, functools
print = functools.partial(print, flush=True)
def get(u):
    with urllib.request.urlopen(urllib.parse.quote(u, safe=":/?&=%"), timeout=300) as r:
        return r.read()
for ds in (169538, 169539):
    meta = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{ds}"))["result"]
    print("====", ds, meta["title"], meta.get("modifiedDate"))
    dist = meta["distribution"]
    print("資源數:", len(dist))
    for d in dist[:40]:
        print("  ", d.get("resourceDescription"), d.get("resourceFormat"), d.get("resourceDownloadUrl"))
    first = dist[0]["resourceDownloadUrl"]
    b = get(first)
    print("第一個檔案大小:", len(b))
    try:
        z = zipfile.ZipFile(io.BytesIO(b))
        for i in z.infolist()[:30]:
            print("   zip:", i.filename, i.file_size)
        import shapefile
        shp = [n for n in z.namelist() if n.lower().endswith(".shp")][0]
        base = shp[:-4]
        pick = lambda e: next(n for n in z.namelist() if n.lower() == (base + e).lower())
        for enc in ("utf-8", "cp950"):
            try:
                r = shapefile.Reader(shp=io.BytesIO(z.read(shp)), dbf=io.BytesIO(z.read(pick(".dbf"))), shx=io.BytesIO(z.read(pick(".shx"))), encoding=enc)
                print("編碼", enc, "筆數", len(r), "欄位", [f[0] for f in r.fields[1:]])
                for k in range(3):
                    print("   樣本", r.record(k).as_dict())
                break
            except Exception as e:
                print("編碼失敗", enc, e)
        prj = [n for n in z.namelist() if n.lower().endswith(".prj")]
        if prj: print("PRJ:", z.read(prj[0])[:300])
    except zipfile.BadZipFile:
        print("不是 zip，前 500 bytes:", b[:500])
