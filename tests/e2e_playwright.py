"""Automated Playwright Chromium E2E test suite for MindMitra.

Run against a running local MindMitra server (default: http://127.0.0.1:5000):
    .venv\\Scripts\\python.exe tests/e2e_playwright.py
"""

import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("MINDMITRA_E2E_URL", "http://127.0.0.1:5000").rstrip("/")
SHOT_DIR = Path(
    os.environ.get(
        "MINDMITRA_E2E_SHOTS",
        r"C:\Users\sudhe\.gemini\antigravity\brain\4a7f2a19-a0a7-47c5-8db9-ca7157afbe17\scratch\pw_shots",
    )
)
SHOT_DIR.mkdir(parents=True, exist_ok=True)


def run():
    results = []
    console_errors = []
    page_errors = []
    bad_responses = []

    def check(name, cond, detail=""):
        status = "PASS" if cond else "FAIL"
        results.append((status, name, detail))
        print(f"[{status}] {name}" + (f" :: {detail}" if detail else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("response", lambda res: bad_responses.append((res.status, res.url)) if res.status >= 400 and "favicon" not in res.url else None)

        # 1. Landing page & demo button absence
        page.goto(BASE_URL, wait_until="networkidle")
        check("landing_title", "MindMitra" in page.title())
        check("ok_continue_visible", page.get_by_role("button", name="OK, continue").is_visible())
        check("demo_button_absent", page.get_by_role("button", name="Preview voice chat (demo)").count() == 0)
        page.screenshot(path=str(SHOT_DIR / "pw_01_home_desktop.png"), full_page=True)

        # 2. Keyboard navigation & focus visibility
        page.keyboard.press("Tab")
        active_tag = page.evaluate("document.activeElement && document.activeElement.tagName")
        check("keyboard_tab_focuses_control", active_tag in ("BUTTON", "INPUT", "SELECT", "TEXTAREA", "MAIN"), f"tag={active_tag}")

        # 3. Language switching EN -> TE -> EN
        page.get_by_role("button", name="తెలుగు").click()
        page.wait_for_function("() => document.documentElement.lang === 'te'")
        body_te = page.inner_text("main")
        check("telugu_toggle_renders_script", any("\u0c00" <= ch <= "\u0c7f" for ch in body_te))
        page.get_by_role("button", name="English").click()
        page.wait_for_function("() => document.documentElement.lang === 'en'")
        check("english_toggle_restores", "OK, continue" in page.inner_text("main"))

        # 4. Complete synthetic adult screening (age 25, PHQ-9 score 10) + XSS probe in note
        page.get_by_role("button", name="OK, continue").click()
        page.locator("#age").fill("25")
        page.get_by_role("button", name="Continue").click()
        page.get_by_role("button", name="No").click()

        for i in range(9):
            option_idx = 2 if i < 5 else 0
            page.locator("button.opt").nth(option_idx).click()

        xss_payload = '<img src=x onerror="window.__xss=1">'
        page.locator("#note").fill(xss_payload)
        page.locator("#note").dispatch_event("change")
        page.wait_for_timeout(300)
        check("xss_note_did_not_execute", page.evaluate("() => window.__xss === undefined"))

        page.get_by_role("button", name="See my results").click()
        page.locator("#voiceCardTitle").wait_for(state="visible", timeout=5000)
        result_text = page.inner_text("main")
        check("result_score_10", "10" in result_text and "Many signs of low mood" in result_text)
        check("voice_card_badges", "AI assistant" in result_text and "Simulated preview" in result_text)
        check("crisis_helplines_visible", "14416" in result_text and "112" in result_text)
        check("voice_card_aria_live", page.locator("#voiceStatus[aria-live='polite']").count() == 1)
        page.screenshot(path=str(SHOT_DIR / "pw_02_result_desktop.png"), full_page=True)

        # 5. Voice consent enforcement & Simulated Preview state transitions
        page.get_by_role("button", name="Start voice chat").click()
        check("voice_requires_consent_first", "tick the box" in page.locator("#voiceStatus").inner_text().lower())

        page.locator("#voiceConsent").check()
        page.get_by_role("button", name="Start voice chat").click()
        page.wait_for_function("() => document.querySelector('#voiceStatus').textContent.includes('Connected')")
        check("voice_active_mic_on", "Mic on" in page.locator("#voiceMicText").inner_text())

        page.get_by_role("button", name="Try sample turn").click()
        page.wait_for_function("() => document.querySelector('#voiceDialogue').textContent.includes('AI helper')")
        check("voice_sample_captions_render", "tired and stressed" in page.locator("#voiceDialogue").inner_text())
        page.screenshot(path=str(SHOT_DIR / "pw_03_voice_active_desktop.png"), full_page=True)

        mute_btn = page.locator("#voiceMute")
        mute_btn.click()
        check("voice_mute_toggles_aria_pressed", mute_btn.get_attribute("aria-pressed") == "true")
        mute_btn.click()
        check("voice_unmute_toggles_back", mute_btn.get_attribute("aria-pressed") == "false")

        page.get_by_role("button", name="Test safety stop").click()
        page.locator("#voiceCrisisBox [role='alert']").wait_for(state="visible")
        check("voice_crisis_stop_shows_helplines", "14416" in page.locator("#voiceCrisisBox").inner_text())
        check("voice_crisis_hides_active_controls", page.locator("#voiceActiveControls").is_hidden())

        # 6. Mobile responsive check (no horizontal overflow)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(150)
        overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
        check("mobile_result_no_horizontal_overflow", not overflow)
        page.screenshot(path=str(SHOT_DIR / "pw_04_result_mobile.png"), full_page=True)

        # 7. Progress + delete cleanup (so E2E leaves DB clean)
        page.set_viewport_size({"width": 1280, "height": 800})
        page.get_by_role("button", name="See my earlier scores").click()
        page.wait_for_function("() => document.querySelector('main').textContent.includes('Your progress')")
        check("progress_screen_works", "Your progress" in page.inner_text("main"))

        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Delete my saved scores").click()
        page.wait_for_function("() => document.querySelector('main').textContent.includes('deleted')")
        check("delete_data_cleans_up", "deleted" in page.inner_text("main").lower())

        # 8. Teen flow (age 16) must NOT display AI voice card
        page.goto(BASE_URL, wait_until="networkidle")
        page.get_by_role("button", name="OK, continue").click()
        page.locator("#age").fill("16")
        page.get_by_role("button", name="Continue").click()
        page.get_by_role("button", name="No").click()
        for i in range(9):
            page.locator("button.opt").nth(2 if i < 5 else 0).click()
        page.get_by_role("button", name="See my results").click()
        page.wait_for_function("() => document.querySelector('main').textContent.includes('Your result')")
        check("teen_no_voice_card", page.locator("#voiceCardTitle").count() == 0)
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Delete my saved scores").click()
        page.wait_for_function("() => document.querySelector('main').textContent.includes('deleted')")

        browser.close()

    check("zero_console_errors", len(console_errors) == 0, str(console_errors))
    check("zero_page_errors", len(page_errors) == 0, str(page_errors))
    check("zero_bad_http_responses", len(bad_responses) == 0, str(bad_responses))

    fails = [r for r in results if r[0] == "FAIL"]
    print(f"\nPLAYWRIGHT SUMMARY: {len(results) - len(fails)}/{len(results)} passed, {len(fails)} failed")
    print("SCREENSHOTS:", str(SHOT_DIR))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
