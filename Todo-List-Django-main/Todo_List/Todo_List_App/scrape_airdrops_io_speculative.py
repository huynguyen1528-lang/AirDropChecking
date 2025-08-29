import os
import re
import json
import asyncio
from openpyxl import Workbook
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

URL = os.getenv("CR_URL", "https://cryptorank.io/drophunting?page=1")
HEADLESS = os.getenv("HEADLESS", "false").lower() != "false"  # đặt HEADLESS=false để xem trình duyệt
WAIT_TIMEOUT = int(os.getenv("WAIT_TIMEOUT_MS", "20000"))     # ms

SAVE_DIR = Path("pw_debug")
SAVE_DIR.mkdir(exist_ok=True)

def tidy(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())

async def save_state(page, label: str):
    """Lưu HTML + screenshot để soi DOM khi cần."""
    html_path = SAVE_DIR / f"{label}.html"
    png_path  = SAVE_DIR / f"{label}.png"
    html = await page.content()
    html_path.write_text(html, encoding="utf-8")
    try:
        await page.screenshot(path=str(png_path), full_page=True)
    except Exception:
        pass
    print(f"[DEBUG] Saved => {html_path} | {png_path}")

async def run():
    print(f"[INFO] Target URL: {URL}")
    print(f"[INFO] HEADLESS={HEADLESS}  TIMEOUT={WAIT_TIMEOUT}ms")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS, slow_mo=0 if HEADLESS else 200)
        page = await browser.new_page(user_agent="Mozilla/5.0")

        # 1) Gắn logger console
        page.on("console", lambda msg: print(f"[CONSOLE] {msg.type()}: {msg.text()}"))
        # 2) Gắn logger network (lọc URL nghi ngờ là API)
        def on_response(resp):
            u = resp.url
            if any(k in u for k in ["drop", "drophunting", "api", "graphql", "table"]):
                print(f"[NET] {resp.status} {u}")
        page.on("response", on_response)

        print("[STEP] goto()…")
        await page.goto(URL, wait_until="networkidle")  # đợi network idle lần 1
        await save_state(page, "01_after_goto")

        # Một số trang cần cuộn nhẹ để kích hoạt lazy-load
        await page.evaluate("window.scrollBy(0, 300)")
        await page.wait_for_timeout(500)
        await save_state(page, "02_after_scroll")

        # Thử nhận dạng bảng: CryptoRank dùng grid ARIA hoặc table, nên chờ theo 2 selector
        ROW_SEL_1 = 'div[role="row"]'        # grid-based
        ROW_SEL_2 = "table tbody tr"         # table-based

        # Đánh dấu checkpoint để biết CHÍNH XÁC chỗ timeout
        print("[STEP] wait_for_selector grid row (div[role=row])…")
        try:
            await page.wait_for_selector(ROW_SEL_1, timeout=WAIT_TIMEOUT)
            print("[OK ] Found grid rows")
        except PWTimeout:
            print("[TIMEOUT] Không thấy grid rows theo selector:", ROW_SEL_1)

        print("[STEP] wait_for_selector table row (table tbody tr)…")
        try:
            await page.wait_for_selector(ROW_SEL_2, timeout=WAIT_TIMEOUT)
            print("[OK ] Found table rows")
        except PWTimeout:
            print("[TIMEOUT] Không thấy table rows theo selector:", ROW_SEL_2)

        # Đếm số row hiện có theo cả 2 cách để bạn biết thực tế DOM có gì
        grid_rows = await page.locator(ROW_SEL_1).count()
        tbl_rows  = await page.locator(ROW_SEL_2).count()
        print(f"[INFO] grid_rows={grid_rows}  |  table_rows={tbl_rows}")
        await save_state(page, "03_after_waits")

        # Nếu cả hai đều 0, coi như KO dữ liệu render → báo lỗi rõ ràng và gợi ý bật HEADLESS=false
        if grid_rows <= 1 and tbl_rows == 0:
            print("[ERROR] Không tìm thấy hàng dữ liệu. Có thể trang còn loading, bị chặn, hoặc selector không khớp.")
            print("        Gợi ý: set HEADLESS=false để xem trình duyệt, tăng WAIT_TIMEOUT_MS, hoặc kiểm tra tab Network để tìm API JSON.")
            await browser.close()
            return

        # Chọn nguồn dữ liệu: ưu tiên grid ARIA (div[role=row])
        data = []
        if grid_rows > 1:
            print("[STEP] Parse theo grid (div[role=row] / div[role=cell])")
            rows = page.locator(ROW_SEL_1)
            count = await rows.count()
            for i in range(1, count):  # i=0 thường là header
                cells = rows.nth(i).locator('div[role="cell"]')
                n = await cells.count()
                if n < 6:
                    continue
                # 6 cột theo ảnh: Name, Task Type, Updated Status, Reward Type, Raise/Funds, Moni Score
                name_cell = cells.nth(0)
                name_a = name_cell.locator("a").first
                name = tidy(await (name_a.inner_text() if await name_a.count() else name_cell.inner_text()))
                task_type     = tidy(await cells.nth(1).inner_text())
                updated_stat  = tidy(await cells.nth(2).inner_text())
                reward_type   = tidy(await cells.nth(3).inner_text())
                raise_funds   = tidy(await cells.nth(4).inner_text())
                moni_score    = tidy(await cells.nth(5).inner_text())
                data.append({
                    "name": name,
                    "task_type": task_type,
                    "updated_status": updated_stat,
                    "reward_type": reward_type,
                    "raise_funds_raw": raise_funds,
                    "moni_score_raw": moni_score,
                })
        else:
            print("[STEP] Parse theo table (table tbody tr > td)")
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
                task_type     = tidy(await tds.nth(1).inner_text())
                updated_stat  = tidy(await tds.nth(2).inner_text())
                reward_type   = tidy(await tds.nth(3).inner_text())
                raise_funds   = tidy(await tds.nth(4).inner_text())
                moni_score    = tidy(await tds.nth(5).inner_text())
                data.append({
                    "name": name,
                    "task_type": task_type,
                    "updated_status": updated_stat,
                    "reward_type": reward_type,
                    "raise_funds_raw": raise_funds,
                    "moni_score_raw": moni_score,
                })

        # Lưu kết quả để kiểm tra
                # Lưu kết quả để kiểm tra
        out_json = SAVE_DIR / "cryptorank_rows.json"
        out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[INFO] Rows parsed: {len(data)} → {out_json}")

        # ====== ✨ Xuất Excel (.xlsx) chỉ 6 cột cần thiết ✨ ======
        wanted_cols = [
            "name",
            "task_type",
            "updated_status",
            "reward_type",
            "raise_funds_raw",
            "moni_score_raw",
        ]

        if data:
            wb = Workbook()
            ws = wb.active
            ws.title = "AirdropData"

            # Header
            ws.append(wanted_cols)

            # Rows
            for row in data:
                ws.append([row.get(col, "") for col in wanted_cols])

            out_xlsx = SAVE_DIR / "cryptorank_rows.xlsx"
            wb.save(out_xlsx)
            print(f"[INFO] Saved Excel → {out_xlsx}")
        else:
            print("[INFO] Không có dữ liệu để xuất Excel.")


      

        await browser.close()

if __name__ == "__main__":
    try:
        asyncio.run(run())
    except PWTimeout:
        print("[FATAL] Timeout ngoài cùng khi chạy. Set HEADLESS=false để debug trực quan.")
