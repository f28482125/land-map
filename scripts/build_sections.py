"""從國土測繪中心開放 API 建立全台 縣市→鄉鎮市區→地段 清單（data/sections.json）。"""
import json, os, time, urllib.request, functools
import xml.etree.ElementTree as ET
print = functools.partial(print, flush=True)
CTY = {"A":"臺北市","F":"新北市","H":"桃園市","B":"臺中市","D":"臺南市","E":"高雄市","C":"基隆市","O":"新竹市","I":"嘉義市","J":"新竹縣","K":"苗栗縣","N":"彰化縣","M":"南投縣","P":"雲林縣","Q":"嘉義縣","T":"屏東縣","G":"宜蘭縣","U":"花蓮縣","V":"臺東縣","X":"澎湖縣","W":"金門縣","Z":"連江縣"}
def xml(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return ET.fromstring(r.read())
        except Exception as e:
            print("重試", url, e); time.sleep(2 + i * 3)
    raise SystemExit("連不上 " + url)
txt = lambda el, tag: (el.findtext(tag) or "").strip()
out, n = {}, 0
for c, cname in CTY.items():
    towns = {}
    for t in xml(f"https://api.nlsc.gov.tw/other/ListTown/{c}").iter("townItem"):
        tc, tn = txt(t, "towncode"), txt(t, "townname")
        secs = [[txt(s, "sectcode"), txt(s, "sectstr")] for s in xml(f"https://api.nlsc.gov.tw/other/ListLandSection/{c}/{tc}").iter("sectItem")]
        secs = sorted({s[1]: s for s in secs if s[1]}.values(), key=lambda s: s[0])
        if secs:
            towns[tn] = secs; n += len(secs)
    out[cname] = towns
    print(cname, len(towns), "鄉鎮市區")
if n < 1000:
    raise SystemExit(f"地段只有 {n} 筆，可能 API 格式變了")
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/sections.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("完成，共", n, "個地段")
