# scrape_cryptorank_multi.py
import os
import re
import json
import asyncio
from openpyxl import Workbook
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ====== CONFIG ======
BASE_URL = "https://cryptorank.io/drophunting?page={page_no}"
TOTAL_PAGES = 20  # số trang muốn quét
HEADLESS = os.getenv("HEADLESS", "false").lower() != "false"
WAIT_TIMEOUT = int(os.getenv("WAIT_TIMEOUT_MS", "20000"))  # ms
SAVE_DIR = Path("pw_debug")
SAVE_DIR.mkdir(exist_ok=True)

# ====== UTILS ======
def tidy(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())

async def parse_page(page, url):
    """Truy cập 1 trang và parse dữ liệu"""
    print(f"[STEP] Đang xử lý: {url}")
    await page.goto(url, wait_until="networkidle")
    await page.wait_for_timeout(1000)

    ROW_SEL_1 = 'div[role="row"]'
    ROW_SEL_2 = "table tbody tr"

    grid_rows = await page.locator(ROW_SEL_1).count()
    tbl_rows = await page.locator(ROW_SEL_2).count()
    print(f"[INFO] grid_rows={grid_rows} | table_rows={tbl_rows}")

    page_data = []
    if grid_rows > 1:
        # Grid-based
        rows = page.locator(ROW_SEL_1)
        count = await rows.count()
        for i in range(1, count):
            cells = rows.nth(i).locator('div[role="cell"]')
            n = await cells.count()
            if n < 6:
                continue
            name_cell = cells.nth(0)
            name_a = name_cell.locator("a").first
            name = tidy(await (name_a.inner_text() if await name_a.count() else name_cell.inner_text()))
            task_type = tidy(await cells.nth(1).inner_text())
            updated_stat = tidy(await cells.nth(2).inner_text())
            reward_type = tidy(await cells.nth(3).inner_text())
            raise_funds = tidy(await cells.nth(4).inner_text())
            moni_score = tidy(await cells.nth(5).inner_text())
            page_data.append({
                "name": name,
                "task_type": task_type,
                "updated_status": updated_stat,
                "reward_type": reward_type,
                "raise_funds_raw": raise_funds,
                "moni_score_raw": moni_score,
            })
    elif tbl_rows > 0:
        # Table-based
        rows = page.locator(ROW_SEL_2)
        count = await rows.count()
        for i in range(count):
            tds = rows.nth(i).locator("td")
            n = await tds.count()
            if n < 6:
                continue
            name_cell = tds.nth(0)
            name_a = name_cell.locator("a").first
            name = tidy(await (name_a.inner_text() if await name_a.count() else name_cell.inner_text()))
            task_type = tidy(await tds.nth(1).inner_text())
            updated_stat = tidy(await tds.nth(2).inner_text())
            reward_type = tidy(await tds.nth(3).inner_text())
            raise_funds = tidy(await tds.nth(4).inner_text())
            moni_score = tidy(await tds.nth(5).inner_text())
            page_data.append({
                "name": name,
                "task_type": task_type,
                "updated_status": updated_stat,
                "reward_type": reward_type,
                "raise_funds_raw": raise_funds,
                "moni_score_raw": moni_score,
            })
    return page_data

async def run():
    all_data = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS, slow_mo=0 if HEADLESS else 200)
        page = await browser.new_page(user_agent="Mozilla/5.0")

        for page_no in range(1, TOTAL_PAGES + 1):
            url = BASE_URL.format(page_no=page_no)
            try:
                page_data = await parse_page(page, url)
                print(f"[INFO] Trang {page_no} thu được {len(page_data)} dòng")
                all_data.extend(page_data)
            except PWTimeout:
                print(f"[TIMEOUT] Trang {page_no} bị timeout, bỏ qua.")

        # Save JSON
        out_json = SAVE_DIR / "cryptorank_rows_all.json"
        out_json.write_text(json.dumps(all_data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[INFO] Tổng {len(all_data)} dòng → {out_json}")

        # Save Excel
        wanted_cols = ["name", "task_type", "updated_status", "reward_type", "raise_funds_raw", "moni_score_raw"]
        if all_data:
            wb = Workbook()
            ws = wb.active
            ws.title = "AirdropData"
            ws.append(wanted_cols)
            for row in all_data:
                ws.append([row.get(col, "") for col in wanted_cols])
            out_xlsx = SAVE_DIR / "cryptorank_rows_all.xlsx"
            wb.save(out_xlsx)
            print(f"[INFO] Saved Excel → {out_xlsx}")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(run())
