#!/usr/bin/env python3

import argparse
import json
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://dilbert.com/strip"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def fetch_comic(strip_date: date, output_dir: Path) -> dict | None:
    date_str = strip_date.strftime("%Y-%m-%d")
    url = f"{BASE_URL}/{date_str}"

    print(f"  Tõmban: {url}")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  [!] HTTP viga {date_str}: {e}")
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    img_tag = soup.select_one("img.img-comic")
    if not img_tag:
        img_tag = soup.select_one("picture img")
    if not img_tag:
        print(f"  [!] Pilti ei leitud: {date_str}")
        return None

    img_url = img_tag.get("src") or img_tag.get("data-src", "")
    if img_url.startswith("//"):
        img_url = "https:" + img_url

    title = img_tag.get("alt", "").strip() or f"Dilbert {date_str}"

    img_filename = f"dilbert_{date_str}.gif"
    if ".png" in img_url:
        img_filename = f"dilbert_{date_str}.png"
    img_path = output_dir / img_filename

    if not img_path.exists():
        try:
            img_resp = requests.get(img_url, headers=HEADERS, timeout=20)
            img_resp.raise_for_status()
            img_path.write_bytes(img_resp.content)
            print(f"  [+] Salvestatud: {img_filename} ({len(img_resp.content):,} baiti)")
        except requests.RequestException as e:
            print(f"  [!] Pildi allalaadimine ebaõnnestus: {e}")
            img_path = None
    else:
        print(f"  [=] Olemas, jätan vahele: {img_filename}")

    return {
        "date": date_str,
        "url": url,
        "image_url": img_url,
        "local_file": str(img_path) if img_path else None,
        "title": title,
        "scraped_at": datetime.utcnow().isoformat() + "Z",
    }


def date_range(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def main():
    parser = argparse.ArgumentParser(description="Dilbert koomiksi skraiper")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--date", help="Üks kuupäev (YYYY-MM-DD)")
    group.add_argument("--start", help="Alguskuupäev (YYYY-MM-DD)")
    group.add_argument("--count", type=int, help="Viimased N päeva")
    parser.add_argument("--end", help="Lõppkuupäev (YYYY-MM-DD), kasutatakse koos --start")
    parser.add_argument("--out", default="dilbert_comics", help="Väljundkataloog")
    parser.add_argument("--delay", type=float, default=1.5, help="Viivitus päringute vahel sekundites")
    args = parser.parse_args()

    output_dir = Path(args.out)
    output_dir.mkdir(parents=True, exist_ok=True)

    today = date.today()

    if args.date:
        dates = [datetime.strptime(args.date, "%Y-%m-%d").date()]
    elif args.start:
        start = datetime.strptime(args.start, "%Y-%m-%d").date()
        end = datetime.strptime(args.end, "%Y-%m-%d").date() if args.end else today
        dates = list(date_range(start, end))
    elif args.count:
        start = today - timedelta(days=args.count - 1)
        dates = list(date_range(start, today))
    else:
        dates = [today]

    print(f"\nDilbert skraiper — {len(dates)} kuupäev(a)")
    print(f"Väljundkataloog: {output_dir.resolve()}\n")

    all_meta = []
    json_path = output_dir / "metadata.json"

    if json_path.exists():
        with open(json_path, "r", encoding="utf-8") as f:
            existing = json.load(f)
        existing_dates = {e["date"] for e in existing}
        all_meta = existing
    else:
        existing_dates = set()

    for i, d in enumerate(dates):
        date_str = d.strftime("%Y-%m-%d")
        if date_str in existing_dates:
            print(f"  [=] Juba olemas: {date_str}, jätan vahele")
            continue

        meta = fetch_comic(d, output_dir)
        if meta:
            all_meta.append(meta)
            existing_dates.add(date_str)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(
                    sorted(all_meta, key=lambda x: x["date"], reverse=True),
                    f,
                    ensure_ascii=False,
                    indent=2,
                )

        if i < len(dates) - 1:
            time.sleep(args.delay)

    print(f"\nValmis! {len(all_meta)} kirjet salvestatud: {json_path}")


if __name__ == "__main__":
    main()
