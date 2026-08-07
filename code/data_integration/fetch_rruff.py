"""
fetch_rruff.py — 从 RRUFF IMA 数据库下载矿物列表（含 Fleischer 分类）
来源: https://rruff.info/ima/
输出: data_integration/work/rruff_ima_minerals.csv
"""

import json
import re
import time
import urllib.request
import urllib.parse
from pathlib import Path

BASE_URL = "https://rruff.info/ima/"
OUT_DIR = Path(__file__).resolve().parent / "work"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
}


def fetch_page(url: str, data: dict | None = None) -> str:
    """GET 或 POST 请求，返回响应文本"""
    if data:
        encoded = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(url, data=encoded, headers=HEADERS)
    else:
        req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def main():
    # Step 1: 先拿主页，找 API 端点
    print("1. 获取页面...")
    html = fetch_page(BASE_URL)

    # 找 WP REST API 端点
    api_matches = re.findall(r'(/wp-json/[^\s"\']+)', html)
    print(f"  发现 {len(api_matches)} 个 API 端点")
    for m in api_matches[:10]:
        print(f"    {m}")

    # 找 admin-ajax.php 调用
    nonce_match = re.search(r'"nonce":"([^"]+)"', html)
    if nonce_match:
        print(f"\n  nonce: {nonce_match.group(1)[:20]}...")

    # 找 IMA 插件相关的 JS
    js_files = re.findall(r'(/wp-content/plugins/ima-mineral-list-plugin[^\s"\']+\.js[^\s"\']*)', html)
    print(f"\n  插件 JS: {len(js_files)} 个")
    for j in js_files:
        print(f"    {j}")

    # Step 2: 尝试直接请求导出
    # RRUFF 的导出通常通过 POST 到 admin-ajax.php
    print("\n2. 尝试导出...")

    # 尝试获取所有矿物（不筛选元素）
    export_url = "https://rruff.info/wp-admin/admin-ajax.php"

    # 常见参数
    params = {
        "action": "ima_export",
        "format": "csv",
        "fields": "name,chemistry,structural_group,fleischers_group,crystal_system,ima_status",
    }

    try:
        result = fetch_page(export_url, params)
        lines = result.strip().split("\n")
        print(f"  成功! 获取 {len(lines)} 行")
        # 保存
        out_path = OUT_DIR / "rruff_ima_minerals.csv"
        out_path.write_text(result, encoding="utf-8")
        print(f"  已保存: {out_path}")

        # 打印前5行
        for line in lines[:5]:
            print(f"    {line[:120]}")

    except Exception as e:
        print(f"  export 失败: {e}")

        # 尝试用 GET 方式
        print("\n  尝试 GET 方式...")
        try:
            get_url = "https://rruff.info/ima/export/?format=text&fields=name,chemistry"
            result = fetch_page(get_url)
            print(f"  GET 成功: {len(result)} bytes")
            print(result[:500])
        except Exception as e2:
            print(f"  GET 也失败: {e2}")

            # 尝试 RRUFF-2 镜像
            print("\n  尝试 rruff-2 镜像...")
            try:
                url2 = "https://rruff-2.geo.arizona.edu/ima/"
                html2 = fetch_page(url2)
                print(f"  镜像可访问, {len(html2)} bytes")
                # 找导出接口
                form_match = re.findall(r'action=[\"]([^"]+)[\"]', html2)
                print(f"  表单 actions: {form_match}")
            except Exception as e3:
                print(f"  镜像也失败: {e3}")


if __name__ == "__main__":
    main()
