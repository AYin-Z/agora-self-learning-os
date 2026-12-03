import re, sys, urllib.request

def ls(path, ref="main"):
    url = f"https://github.com/THU-MAIC/OpenMAIC/tree/{ref}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "ignore")
    except Exception as e:
        print(f"ERR {path}: {e}"); return
    # GitHub 新版页面用 json 内嵌: "items":[{...}] 或 react 数据。用 name 模式
    # 条目在 "name":"..." 的 json 里
    for m in re.finditer(r'"name":"([^"]+)"[^}]*?"contentType":"(file|directory)"', html):
        print(m.group(2)[0].upper(), path + "/" + m.group(1))
    if "itemListElement" not in html and "name" not in html:
        print("WARN no items found, page len", len(html))

for p in sys.argv[1:]:
    ls(p)
