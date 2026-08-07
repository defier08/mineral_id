"""探路 RRUFF IMA 数据库的真实导出方式"""
import re
import urllib.request

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# 1. 抓页面
req = urllib.request.Request("https://www.rruff.net/ima-mineral-list/", headers=HEADERS)
html = urllib.request.urlopen(req, timeout=15).read().decode()

# 2. 所有 JS 变量赋值
print("=== JS 变量 ===")
for m in re.finditer(r"""(var|let|const)\s+(\w+)\s*=\s*["']([^"']{5,100})["']""", html):
    print(f"  {m.group(2)} = {m.group(3)}")

# 3. data-* 属性
print("\n=== data-* 属性（含 export/ajax/action/nonce）===")
for m in re.finditer(r"""data-(\w+)=["']([^"']+)["']""", html):
    key, val = m.group(1), m.group(2)
    if any(kw in key.lower() for kw in ("export", "ajax", "action", "nonce", "ima")):
        print(f"  data-{key} = {val[:100]}")

# 4. AJAX URL
print("\n=== AJAX URL ===")
ajax = re.search(r"""["'](?:ajaxurl|ajax_url)["']\s*[=:]\s*["']([^"']+)["']""", html)
if ajax:
    print(f"  {ajax.group(1)}")
else:
    print("  (WordPress default) /wp-admin/admin-ajax.php")

# 5. form / submit / button
print("\n=== 表单信息 ===")
forms = re.findall(r"""<form[^>]*action=["']([^"']+)["'][^>]*>""", html)
for f in forms:
    print(f"  form action: {f}")

# 6. 插件目录下所有文件路径
print("\n=== 插件资源 ===")
for m in re.finditer(r"""(/wp-content/plugins/ima-mineral-list-plugin[^\s"'<>]+)""", html):
    path = m.group(1)
    if not path.endswith((".css", ".js", ".png", ".gif", ".jpg", ".svg", ".woff")):
        print(f"  UNUSUAL: {path}")
