#!/usr/bin/env python3
"""
generate_sitemap.py
sitemap.xml を自動生成するスクリプト。
出力先: {REPO_ROOT}/sitemap.xml
使い方: python3 scripts/generate_sitemap.py
"""

import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

# ============================
# パス設定
# ============================
REPO_ROOT = Path(__file__).parent.parent
OUTPUT_FILE = REPO_ROOT / "sitemap.xml"
COLUMN_DIR = REPO_ROOT / "column"

BASE_URL = "https://football-jp.com"

JST = timezone(timedelta(hours=9))

# lastmod に数えないコミット（リンク欄・説明文だけの直しなど、本文が変わらないもの）。
# コミットの文に [skip-lastmod] を入れると、そのコミットは最終更新日に数えない。
SKIP_LASTMOD_MARK = "[skip-lastmod]"


def get_lastmod_jst() -> str:
    """現在のJST日付を YYYY-MM-DD 形式で返す（最後の予備）。"""
    return datetime.now(JST).strftime("%Y-%m-%d")


def file_lastmod(rel_path: str) -> str:
    """ページの本当の最終更新日（JST・YYYY-MM-DD）を返す。

    2026-12-28 まではすべてのページに「生成した日」を入れていたため、60本とも同じ日付になっていた。
    1. git の最後のコミット日（マージ・[skip-lastmod] のコミットは数えない）
    2. 1 が取れなければファイルの更新日
    3. それも無ければ今日
    """
    target = REPO_ROOT / rel_path
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--no-merges", "--format=%cI",
             "--fixed-strings", "--invert-grep", f"--grep={SKIP_LASTMOD_MARK}",
             "--", rel_path],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
        ).stdout.strip()
        if out:
            return datetime.fromisoformat(out).astimezone(JST).strftime("%Y-%m-%d")
    except Exception:
        pass
    if target.exists():
        return datetime.fromtimestamp(target.stat().st_mtime, JST).strftime("%Y-%m-%d")
    return get_lastmod_jst()


# ============================
# 検索に出すページだけを載せる（2026-11-01 AdSense「有用性の低いコンテンツ」対応）
# _headers で noindex にしている区分（players / clubs / leagues / standings / results /
# calendar / en / worldcup）は sitemap に載せない。noindex を外した区分ができたら
# ここに足すこと。
# ============================
INDEXABLE_STATIC_URLS = [
    # (path, priority, changefreq, 最終更新日を調べるファイル)
    ("/",         "1.0", "daily",  None),   # 日程は毎日変わるので今日
    ("/column/",  "0.8", "weekly", "column/index.html"),
    ("/about",    "0.3", "yearly", "about.html"),
    ("/privacy",  "0.3", "yearly", "privacy.html"),
    ("/contact",  "0.3", "yearly", "contact.html"),
]


def build_sitemap() -> str:
    """sitemap.xml の文字列を生成して返す（検索に出すページだけ）。"""
    today = get_lastmod_jst()

    # column/ 配下を動的スキャン
    column_urls = []
    if COLUMN_DIR.exists():
        for d in sorted(COLUMN_DIR.iterdir()):
            if d.is_dir() and (d / "index.html").exists():
                column_urls.append((f"/column/{d.name}/", "0.7", "weekly", f"column/{d.name}/index.html"))

    all_urls = INDEXABLE_STATIC_URLS + column_urls

    # XML 生成
    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')

    for path, priority, changefreq, src in all_urls:
        loc = f"{BASE_URL}{path}"
        lastmod = file_lastmod(src) if src else today
        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        lines.append(f"    <lastmod>{lastmod}</lastmod>")
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")

    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def validate_xml(xml_str: str) -> bool:
    """XML として parse できるか確認する。"""
    try:
        ET.fromstring(xml_str)
        return True
    except ET.ParseError as e:
        print(f"[ERROR] XML parse エラー: {e}")
        return False


def main():
    xml_str = build_sitemap()

    # 検証
    if not validate_xml(xml_str):
        raise SystemExit(1)

    # URL数カウント
    url_count = xml_str.count("<loc>")
    print(f"URL数: {url_count}")

    # 書き出し
    OUTPUT_FILE.write_text(xml_str, encoding="utf-8")
    print(f"生成完了: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
