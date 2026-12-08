# UI test: Admin Letter Composer + Letterhead downloads (Playwright, mobile viewport)
import asyncio, json, os
from playwright.async_api import async_playwright
BASE = "https://multi-sig-vault.preview.emergentagent.com"
TOK = open("/tmp/tok").read().strip()
results = []
def rec(name, ok, info=""):
    results.append((name, ok)); print(("PASS" if ok else "FAIL"), name, info)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        page = await ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        await page.goto(BASE + "/", wait_until="domcontentloaded")
        await page.evaluate("t => { localStorage.setItem('vaulted_token', JSON.stringify(t)); localStorage.removeItem('admin_letter_draft'); }", TOK)
        await page.goto(BASE + "/admin", wait_until="domcontentloaded")
        try:
            await page.wait_for_selector('[data-testid="letter-composer"]', timeout=30000)
            rec("composer card visible", True)
        except Exception as e:
            await page.screenshot(path="/tmp/lc_fail.png", quality=40, type="jpeg"); rec("composer card visible", False, str(e)); print(await page.inner_text("body")); return
        comp = page.locator('[data-testid="letter-composer"]')
        await comp.scroll_into_view_if_needed()
        # order: letterhead card above composer
        lh = await page.locator('[data-testid="letterhead-pdf"]').bounding_box()
        cb = await comp.bounding_box()
        rec("composer below letterhead", lh and cb and cb["y"] > lh["y"], f"{lh and lh['y']} vs {cb and cb['y']}")
        for k in ["recipient","subject","salutation","body","signoff","signer_name","signer_title"]:
            c = await page.locator(f'[data-testid="letter-{k}"]').count()
            rec(f"input letter-{k} present", c == 1)
        so = await page.input_value('[data-testid="letter-signoff"]')
        sn = await page.input_value('[data-testid="letter-signer_name"]')
        st = await page.input_value('[data-testid="letter-signer_title"]')
        rec("signoff prefilled", so == "Yours sincerely," and sn == "Umar Sani" and "Founder" in st, f"{so}|{sn}|{st}")
        await page.screenshot(path="/tmp/lc_1.jpg", quality=40, type="jpeg")
        # empty body error
        await page.click('[data-testid="letter-download-pdf"]', force=True)
        await page.wait_for_timeout(500)
        t = await page.inner_text('[data-testid="letter-result"]') if await page.locator('[data-testid="letter-result"]').count() else ""
        rec("empty body error", "body" in t.lower(), t)
        # fill
        await page.fill('[data-testid="letter-recipient"]', "TEST_Jane Smith\nCFO\nAcme Ltd")
        await page.fill('[data-testid="letter-subject"]', "TEST Partnership enquiry")
        await page.fill('[data-testid="letter-salutation"]', "Dear Ms Smith,")
        await page.fill('[data-testid="letter-body"]', "First paragraph of the test letter.\n\nSecond paragraph.")
        await page.wait_for_timeout(500)
        for fmt in ["pdf", "docx"]:
            try:
                async with page.expect_download(timeout=30000) as di:
                    await page.click(f'[data-testid="letter-download-{fmt}"]', force=True)
                d = await di.value
                path = f"/tmp/lc_dl.{fmt}"; await d.save_as(path)
                head = open(path,"rb").read(4)
                rec(f"{fmt} download name", d.suggested_filename == f"Phoenix-Atlas-TEST-Partnership-enquiry.{fmt}", d.suggested_filename)
                rec(f"{fmt} file valid", head.startswith(b"%PDF") if fmt=="pdf" else head.startswith(b"PK"), f"{os.path.getsize(path)} bytes")
                await page.wait_for_timeout(500)
                t = await page.inner_text('[data-testid="letter-result"]')
                rec(f"{fmt} result text", t.startswith("Downloaded") and fmt in t, t)
            except Exception as e:
                rec(f"{fmt} download", False, str(e))
        await page.screenshot(path="/tmp/lc_2.jpg", quality=40, type="jpeg")
        # persistence
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_selector('[data-testid="letter-composer"]', timeout=30000)
        await page.wait_for_timeout(1500)
        subj = await page.input_value('[data-testid="letter-subject"]')
        body = await page.input_value('[data-testid="letter-body"]')
        rec("draft persists after reload", subj == "TEST Partnership enquiry" and "Second paragraph" in body, f"{subj!r}")
        await page.click('[data-testid="letter-clear"]', force=True)
        await page.wait_for_timeout(500)
        subj = await page.input_value('[data-testid="letter-subject"]'); body = await page.input_value('[data-testid="letter-body"]')
        so = await page.input_value('[data-testid="letter-signoff"]')
        rec("clear resets", subj == "" and body == "" and so == "Yours sincerely,", f"{subj!r}|{so!r}")
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_selector('[data-testid="letter-composer"]', timeout=30000); await page.wait_for_timeout(1500)
        rec("cleared state persists after reload", await page.input_value('[data-testid="letter-subject"]') == "")
        # touch targets
        for tid in ["letter-download-pdf","letter-download-docx","letter-clear","letterhead-pdf","letterhead-docx"]:
            bb = await page.locator(f'[data-testid="{tid}"]').bounding_box()
            print("SIZE", tid, bb and (round(bb["width"]), round(bb["height"])))
        # letterhead template downloads
        for fmt in ["pdf","docx"]:
            try:
                async with page.expect_download(timeout=30000) as di:
                    await page.click(f'[data-testid="letterhead-{fmt}"]', force=True)
                d = await di.value
                rec(f"letterhead-{fmt} download", d.suggested_filename == f"Phoenix-Atlas-Letterhead.{fmt}", d.suggested_filename)
                await page.wait_for_timeout(800)
            except Exception as e:
                rec(f"letterhead-{fmt} download", False, str(e))
        await comp.scroll_into_view_if_needed()
        await page.screenshot(path="/tmp/lc_3.jpg", quality=40, type="jpeg")
        print("PAGE ERRORS:", errs[:5])
        print(f"TOTAL {sum(1 for _,o in results if o)}/{len(results)}")
        await b.close()
asyncio.run(main())
