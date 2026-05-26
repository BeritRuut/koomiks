#!/usr/bin/env python3

import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import requests

RSS_URL = "https://poorlydrawnlines.com/feed"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

NS = {
    "content": "http://purl.org/rss/1.0/modules/content/",
    "media": "http://search.yahoo.com/mrss/",
}


def fetch_rss(url: str) -> ET.Element:
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return ET.fromstring(resp.content)


def extract_img_url(item: ET.Element) -> str | None:
    encoded = item.find("content:encoded", NS)
    if encoded is not None and encoded.text:
        import re
        match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', encoded.text)
        if match:
            return match.group(1)

    media = item.find("media:content", NS)
    if media is not None:
        return media.get("url")

    return None


def download_image(url: str, path: Path) -> bool:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        path.write_bytes(resp.content)
        return True
    except requests.RequestException as e:
        print(f"  [!] Pildi viga: {e}")
        return False


def parse_items(root: ET.Element) -> list[dict]:
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        img_url = extract_img_url(item)

        slug = link.rstrip("/").split("/")[-1] if link else "unknown"

        items.append({
            "title": title,
            "link": link,
            "pub_date": pub_date,
            "slug": slug,
            "image_url": img_url,
            "local_file": None,
            "scraped_at": datetime.utcnow().isoformat() + "Z",
        })
    return items


def main():
    output_dir = Path("pdl_comics")
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "metadata.json"

    if json_path.exists():
        with open(json_path, "r", encoding="utf-8") as f:
            all_meta = json.load(f)
        existing_slugs = {e["slug"] for e in all_meta}
    else:
        all_meta = []
        existing_slugs = set()

    print("Tõmban RSS-voogu...")
    try:
        root = fetch_rss(RSS_URL)
    except Exception as e:
        print(f"[!] RSS-voo tõmbamine ebaõnnestus: {e}")
        return

    items = parse_items(root)
    new_items = [i for i in items if i["slug"] not in existing_slugs]
    print(f"Leitud {len(items)} kirjet, neist {len(new_items)} uut.\n")

    for i, item in enumerate(new_items):
        print(f"  [{i+1}/{len(new_items)}] {item['title']}")

        if item["image_url"]:
            ext = item["image_url"].split("?")[0].rsplit(".", 1)[-1] or "png"
            filename = f"{item['slug']}.{ext}"
            img_path = output_dir / filename

            if not img_path.exists():
                if download_image(item["image_url"], img_path):
                    item["local_file"] = str(img_path)
                    print(f"       Salvestatud: {filename}")
            else:
                item["local_file"] = str(img_path)
                print(f"       Olemas: {filename}")
        else:
            print("       [!] Pildi URL puudub")

        all_meta.append(item)
        existing_slugs.add(item["slug"])

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(all_meta, f, ensure_ascii=False, indent=2)

        if i < len(new_items) - 1:
            time.sleep(1.0)

    print(f"\nValmis! {len(all_meta)} kirjet kokku -> {json_path}")


if __name__ == "__main__":
    main()
