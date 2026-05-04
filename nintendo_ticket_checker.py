#!/usr/bin/env python3
"""
Nintendo Museum Ticket Checker
監控 Nintendo Museum 5月票務，有票時發 Gmail 通知。

設定方法：
1. 填入下方 CONFIG 區塊的 Gmail 資訊
2. Gmail App Password 申請：https://myaccount.google.com/apppasswords
3. 執行：python3 nintendo_ticket_checker.py
"""

import os
import smtplib
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# ─── 設定區塊（優先讀環境變數，否則用預設值）────────────────────────
CONFIG = {
    "gmail_address":      os.environ.get("GMAIL_ADDRESS",      "willyfan2230@gmail.com"),
    "gmail_app_password": os.environ.get("GMAIL_APP_PASSWORD", ""),
    "notify_email":       os.environ.get("NOTIFY_EMAIL",       "willyfan2230@gmail.com"),
    "target_month": "2026-06",
    "ticket_url": "https://museum-tickets.nintendo.com/en/calendar",
}
# ─────────────────────────────────────────────────────────────────────

AVAILABLE_ICON = "icon_calendar_circle_primary.svg"


def fetch_page_content(url: str) -> str:
    """抓取頁面 HTML，優先用 playwright，備用 requests。"""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            # 等待日曆載入
            page.wait_for_timeout(3000)
            content = page.content()
            browser.close()
            return content
    except ImportError:
        # 備用：requests（頁面若為 SSR 則可用）
        import requests
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        return resp.text


def find_available_dates(html: str, target_month: str) -> list[str]:
    """從 HTML 找出目標月份有票的日期（圈圈 = Available now）。

    頁面使用 FullCalendar，每個日期是一個 <td data-date="YYYY-MM-DD"> 元素。
    - class 含 fc-day-soldout  → 售完
    - class 含 fc-day-no-data  → 無票/休館
    - 有 event 且不含上述 class → 有票（對應圈圈圖示）
    """
    import re
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    available_dates = []

    for td in soup.find_all("td", attrs={"data-date": re.compile(rf"^{re.escape(target_month)}-\d{{2}}$")}):
        date = td["data-date"]
        # 只有 span class="sale" 才是有票（圈圈）
        # soldOut = 橫線, holiday = X（休館/例假日/已有票）
        if td.find("span", class_="sale"):
            available_dates.append(date)

    return sorted(set(available_dates))


def format_date_row(date_str: str) -> str:
    """將日期字串格式化為 HTML 卡片列，例如 'Jul 17  Thu'。"""
    import re
    # 嘗試解析 2026-07-DD 格式
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", date_str)
    if m:
        from datetime import date as date_cls
        d = date_cls(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        month_str = d.strftime("%b %d")   # Jul 17
        day_str   = d.strftime("%a")      # Thu
    else:
        month_str = date_str
        day_str   = ""

    return f"""
        <tr>
          <td style="padding:10px 16px;border-left:4px solid #e0e0e0;">
            <span style="font-size:15px;font-weight:600;color:#222;">{month_str}</span>
            <span style="font-size:13px;color:#888;margin-left:8px;">{day_str}</span>
          </td>
          <td style="padding:10px 16px;text-align:right;">
            <span style="background:#2e7d32;color:#fff;padding:4px 12px;border-radius:12px;font-size:12px;font-weight:700;letter-spacing:0.5px;">AVAILABLE</span>
          </td>
        </tr>"""


def build_html_email(available_dates: list[str], checked_at: str) -> str:
    date_rows = "".join(format_date_row(d) for d in sorted(available_dates))
    count = len(available_dates)
    ticket_url = CONFIG["ticket_url"]
    return f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:24px;background:#f5f5f5;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center">
      <table width="560" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.1);">
        <!-- Header -->
        <tr>
          <td style="background:#e60012;padding:28px;text-align:center;">
            <div style="color:#fff;font-size:26px;font-weight:700;letter-spacing:1px;">Nintendo Museum</div>
            <div style="color:rgba(255,255,255,.85);font-size:13px;margin-top:6px;letter-spacing:2px;text-transform:uppercase;">Ticket Availability Alert</div>
          </td>
        </tr>
        <!-- Body -->
        <tr>
          <td style="padding:28px 24px 8px;">
            <p style="margin:0 0 16px;font-size:15px;color:#333;"><strong>{count} date{'s' if count > 1 else ''} now have tickets available:</strong></p>
            <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">
              {date_rows}
            </table>
          </td>
        </tr>
        <!-- CTA -->
        <tr>
          <td style="padding:24px;text-align:center;">
            <a href="{ticket_url}" style="display:inline-block;background:#e60012;color:#fff;text-decoration:none;padding:13px 36px;border-radius:4px;font-size:15px;font-weight:700;">Book Tickets Now</a>
          </td>
        </tr>
        <!-- Footer -->
        <tr>
          <td style="padding:16px 24px 24px;text-align:center;border-top:1px solid #f0f0f0;">
            <p style="margin:0;font-size:11px;color:#aaa;">Checked at {checked_at} (JST)</p>
            <p style="margin:4px 0 0;font-size:11px;color:#aaa;">Nintendo Museum Ticket Checker</p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def send_email_notification(available_dates: list[str]):
    """發送 Gmail HTML 通知。"""
    cfg = CONFIG
    checked_at = datetime.now().strftime("%b %d, %Y, %H:%M")
    month_label = "7月" if "07" in cfg["target_month"] else cfg["target_month"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Nintendo Museum - {len(available_dates)} date(s) available!"
    msg["From"] = cfg["gmail_address"]
    msg["To"] = cfg["notify_email"]

    # 純文字備用
    dates_str = "\n".join(f"  • {d}" for d in sorted(available_dates))
    plain = f"Nintendo Museum {month_label}有票！\n\n{dates_str}\n\n購票：{cfg['ticket_url']}"
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(build_html_email(available_dates, checked_at), "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(cfg["gmail_address"], cfg["gmail_app_password"])
        server.send_message(msg)
    print(f"[{now()}] Email 已發送至 {cfg['notify_email']}")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def validate_config():
    missing = [k for k in ("gmail_address", "gmail_app_password", "notify_email") if not CONFIG[k]]
    if missing:
        print("請先填入 CONFIG 設定：", ", ".join(missing))
        sys.exit(1)


def main():
    validate_config()

    print(f"[{now()}] Nintendo Museum 票務檢查開始")
    print(f"  目標月份：{CONFIG['target_month']}")
    print(f"  通知 email：{CONFIG['notify_email']}")
    print("─" * 50)

    try:
        print(f"[{now()}] 正在檢查票務...", end=" ", flush=True)
        html = fetch_page_content(CONFIG["ticket_url"])
        available = find_available_dates(html, CONFIG["target_month"])

        if available:
            print(f"發現有票！{available}")
            send_email_notification(available)
        else:
            print("尚無票")

    except Exception as e:
        print(f"錯誤：{e}")
        sys.exit(1)

    print(f"[{now()}] 檢查完成")


if __name__ == "__main__":
    main()
