# requirements:
# pip install playwright python-telegram-bot==13.15 beautifulsoup4 lxml
# playwright install

import os, sqlite3, re, time
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
import requests

KEYWORDS = ["컴퓨터교육", "정보교육", "컴퓨터"]
EXCLUDES = ["계약해지", "마감"]  # 필요시 확장이다
LIST_URL = "https://hibrain.net/"  # 실제 목록/검색 URL로 교체 필요이다

DB_PATH = "hibrain_jobs.db"
TG_TOKEN = os.getenv("TG_TOKEN")      # 텔레그램 봇 토큰이다
TG_CHAT_ID = os.getenv("TG_CHAT_ID")  # 본인 채팅 ID이다

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE,
            title TEXT,
            org TEXT,
            posted_at TEXT,
            first_seen_at INTEGER
        )
    """)
    conn.commit()
    return conn

def fetch_list():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(LIST_URL, timeout=60000)
        page.wait_for_load_state("networkidle")
        html = page.content()
        browser.close()
    return html

def parse_items(html):
    soup = BeautifulSoup(html, "lxml")
    items = []
    # ⬇️ 사이트 구조에 맞게 선택자를 조정해야 한다이다
    for row in soup.select("a"):  # 예시 선택자이다
        title = row.get_text(strip=True)
        url = row.get("href")
        if not url or not title:
            continue
        # 상대경로 처리이다
        if url.startswith("/"):
            url = "https://hibrain.net" + url
        items.append({
            "title": title,
            "url": url,
            "org": "",
            "posted_at": ""
        })
    return items

def is_match(title):
    t = title.lower()
    if any(ex in t for ex in [e.lower() for e in EXCLUDES]):
        return False
    return any(kw.lower() in t for kw in [*KEYWORDS, "computer education"])

def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT_ID:
        return
    requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                  data={"chat_id": TG_CHAT_ID, "text": text, "disable_web_page_preview": True})

def main():
    conn = init_db()
    html = fetch_list()
    items = parse_items(html)
    new_hits = []
    for it in items:
        if not is_match(it["title"]):
            continue
        try:
            conn.execute(
                "INSERT INTO posts(url, title, org, posted_at, first_seen_at) VALUES (?, ?, ?, ?, ?)",
                (it["url"], it["title"], it["org"], it["posted_at"], int(time.time()))
            )
            conn.commit()
            new_hits.append(it)
        except sqlite3.IntegrityError:
            # 이미 본 항목이다
            pass

    if new_hits:
        msg = "🆕 HiBrain 신규 공고이다\n\n" + "\n".join(f"- {h['title']}\n  {h['url']}" for h in new_hits)
    else:
        msg = "오늘은 신규 관련 공고가 없음이다"
    send_telegram(msg)

if __name__ == "__main__":
    main()

