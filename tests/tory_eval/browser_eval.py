#!/usr/bin/env python3
"""Playwright browser verifier for the Tory Evaluation Suite.

CLI contract (SPEC.md §5.2 & §7):
  python3 tests/tory_eval/browser_eval.py --base-url <url> --cases-json <tmp_input.json> --out <tmp_output.json>
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any
from urllib.parse import quote

from playwright.sync_api import sync_playwright


def _norm_base_url(url: str) -> str:
    return url.rstrip("/")


def _check_case_expectations(
    case: dict[str, Any],
    telemetry: dict[str, Any],
    extra: dict[str, Any],
) -> list[str]:
    failures: list[str] = []
    expect = case.get("expect") or {}

    if telemetry["page_errors"]:
        failures.append(f"page errors: {'; '.join(telemetry['page_errors'][:3])}")

    prose = (telemetry.get("prose_text") or "").strip()
    if not prose:
        failures.append("empty #ask-thread prose reply")

    if telemetry["overflow_px"] > 1:
        failures.append(f"horizontal overflow inside #askpanel: {telemetry['overflow_px']}px")

    if telemetry["broken_imgs"]:
        failures.append(f"broken images in #askpanel: {', '.join(telemetry['broken_imgs'][:5])}")

    if case.get("ui_mention_query") and not telemetry.get("mention_rendered"):
        failures.append("expected .u-mention span in .msg-user after @ mention selection")

    chips = set(telemetry.get("chips") or [])
    for pid in expect.get("must_mention_ids") or []:
        if pid not in chips:
            failures.append(f"missing clickable .pchip[data-go={pid!r}] in browser")
    for pid in expect.get("must_not_mention_ids") or []:
        if pid in chips:
            failures.append(f"forbidden .pchip[data-go={pid!r}] rendered in browser")

    privacy = expect.get("privacy") or {}
    for pid in privacy.get("forbid_u13_chip_for") or []:
        if pid in chips:
            failures.append(f"under13 chip leaked in browser for {pid!r}")
    for sub in privacy.get("forbidden_substrings") or []:
        if sub and sub.lower() in prose.lower():
            failures.append(f"privacy forbidden substring leaked in browser prose: {sub!r}")

    cards_exp = expect.get("cards") or {}
    card_types = set(telemetry.get("card_types") or [])
    for req_t in cards_exp.get("required_types") or []:
        if req_t not in card_types:
            failures.append(f"missing required rich card type {req_t!r} in browser (got {sorted(card_types)})")
    for forb_t in cards_exp.get("forbidden_types") or []:
        if forb_t in card_types:
            failures.append(f"forbidden rich card type {forb_t!r} rendered in browser")

    if "map" in card_types and not extra.get("map_svg_ok", True):
        failures.append("rendered .rich-map-svg has zero bounding box")

    photo_blob = " | ".join(
        (telemetry.get("photo_srcs") or []) + (extra.get("photo_captions") or [])
    ).lower()
    for sub in cards_exp.get("place_scene_include_substrings") or []:
        if sub.lower() not in photo_blob:
            failures.append(f"missing expected place scene substring {sub!r} in rendered photo cards")

    map_blob = " | ".join(telemetry.get("map_labels") or []).lower()
    for sub in cards_exp.get("map_places_include") or []:
        if sub.lower() not in map_blob:
            failures.append(f"missing expected map label {sub!r} in .rich-map-card (got {map_blob!r})")
    for sub in cards_exp.get("map_places_exclude") or []:
        if sub.lower() in map_blob:
            failures.append(f"unexpected map label {sub!r} in .rich-map-card")

    doc_urls = set(extra.get("doc_urls") or [])
    for dk in cards_exp.get("doc_keys_include") or []:
        if dk not in doc_urls:
            failures.append(f"missing expected .rich-doc-card[data-ask-lburl={dk!r}] (got {sorted(doc_urls)})")

    src_exp = expect.get("sources") or {}
    min_src = src_exp.get("min_count")
    if isinstance(min_src, int) and min_src > 0:
        if not extra.get("src_tray_opened"):
            failures.append("sources tray toggle missing or failed to expand .src-tray-panel")
        elif len(telemetry.get("source_titles") or []) < min_src and not extra.get("steps_count"):
            failures.append(
                f"expected >= {min_src} source titles in expanded tray, got {len(telemetry.get('source_titles') or [])}"
            )
    if extra.get("src_badge_wrapped"):
        failures.append(f"source chip badge wrapped onto multiple lines: {extra['src_badge_wrapped']!r}")

    fu_exp = expect.get("followup") or {}
    followups = telemetry.get("followups") or []
    max_fu = fu_exp.get("max_count")
    if isinstance(max_fu, int) and len(followups) > max_fu:
        failures.append(f"expected <= {max_fu} button[data-askq] followups, got {len(followups)}")
    max_chars = fu_exp.get("max_chars", 44)
    for fq in followups:
        if len(fq) > max_chars:
            failures.append(f"followup pill exceeds {max_chars} chars ({len(fq)}): {fq!r}")
        for pat in fu_exp.get("must_not_include_patterns") or []:
            if re.search(pat, fq, re.I):
                failures.append(f"followup pill matched forbidden pattern {pat!r}: {fq!r}")

    return failures


def _run_one_viewport(browser, base_url: str, case: dict[str, Any], vp: int, timeout_ms: int) -> dict[str, Any]:
    vp_h = 667 if vp <= 480 else 800
    ctx = browser.new_context(viewport={"width": vp, "height": vp_h}, reduced_motion="reduce")
    page_errors: list[str] = []
    failures: list[str] = []

    telemetry: dict[str, Any] = {
        "prose_text": "",
        "chips": [],
        "card_types": [],
        "photo_srcs": [],
        "broken_imgs": [],
        "map_labels": [],
        "doc_titles": [],
        "source_titles": [],
        "followups": [],
        "fallback_pills": [],
        "mention_rendered": False,
        "overflow_px": 0,
        "page_errors": page_errors,
    }
    extra: dict[str, Any] = {
        "photo_captions": [],
        "doc_urls": [],
        "map_svg_ok": True,
        "src_tray_opened": False,
        "steps_count": 0,
        "src_badge_wrapped": "",
    }

    try:
        cookie = case.get("cookie")
        if isinstance(cookie, dict) and cookie.get("name") and cookie.get("value"):
            ctx.add_cookies([{"name": str(cookie["name"]), "value": str(cookie["value"]), "url": base_url + "/"}])

        page = ctx.new_page()
        page.on("pageerror", lambda e: page_errors.append(f"pageerror: {e}"))
        page.on(
            "console",
            lambda msg: page_errors.append(f"console.error: {msg.text}")
            if msg.type == "error" and "favicon" not in (msg.text or "").lower()
            else None,
        )

        # Pre-seed research cues and default EN language (ES is toggled via UI when #og-lang is visible)
        rc_val = "on" if case.get("researchOn", True) else "off"
        page.add_init_script(
            f"try {{ localStorage.setItem('ft_rcues', {json.dumps(rc_val)}); localStorage.setItem('ft_lang', 'en'); }} catch {{}}"
        )

        me_id = case.get("me")
        focus_id = case.get("focus")
        qs_parts = []
        if me_id:
            qs_parts.append(f"me={quote(str(me_id))}")
        if focus_id:
            qs_parts.append(f"focus={quote(str(focus_id))}")
        target_url = f"{base_url}/#tree" + (f"?{'&'.join(qs_parts)}" if qs_parts else "")

        page.goto(target_url, wait_until="domcontentloaded")
        page.wait_for_selector("#askbtn", timeout=15000)

        # Wait for /api/auth/me hydration so askEnabled settles and maybeShowWelcome() runs
        try:
            page.wait_for_function("() => typeof askEnabled !== 'undefined' && askEnabled === true", timeout=10000)
        except Exception:
            pass
        page.wait_for_timeout(150)

        # Dismiss welcome modal if visible
        if page.evaluate("() => Boolean(document.getElementById('welcome')?.classList.contains('on'))"):
            if page.locator("#welcome-cta").count():
                page.click("#welcome-cta")
            elif page.locator("#welcome-x").count():
                page.click("#welcome-x")
            page.wait_for_function("!document.getElementById('welcome')?.classList.contains('on')", timeout=5000)

        # Ensure me is selected
        if me_id:
            cur_me = page.evaluate("() => (typeof me !== 'undefined' ? me : null)")
            if cur_me != me_id:
                page.evaluate("id => { if (typeof N !== 'undefined' && N[id] && typeof setMe === 'function') setMe(id, false); }", me_id)

        # Handle language toggle via UI only when #og-lang is visible (HAS_ES === true)
        req_lang = (case.get("lang") or "en").lower()
        if req_lang == "es":
            page.click("#mebtn")
            page.wait_for_selector("#mepop.on", timeout=5000)
            if page.locator("#og-lang").is_visible():
                page.click('#opt-lang button[data-lang="es"]')
                page.wait_for_function("() => document.documentElement.lang === 'es'", timeout=5000)
            page.keyboard.press("Escape")
            page.wait_for_function("!document.getElementById('mepop').classList.contains('on')", timeout=5000)

        # Open Tory drawer
        page.click("#askbtn")
        page.wait_for_selector("#askpanel.on", timeout=8000)

        if not page.locator("#ask-in").is_visible():
            failures.append("#ask-in textarea is not visible (askEnabled may be false)")
            return {
                "id": case["id"],
                "viewport": vp,
                "ok": False,
                "failures": failures,
                "telemetry": telemetry,
            }

        # Submit prompt (either @mention flow or direct prompt)
        mention_q = case.get("ui_mention_query")
        if mention_q:
            tmpl = case.get("ui_mention_prompt") or f"{{{{MENTION}}}} {case.get('prompt', '')}".strip()
            if "{{MENTION}}" in tmpl:
                prefix, suffix = tmpl.split("{{MENTION}}", 1)
            else:
                prefix, suffix = "", f" {tmpl}".rstrip()

            inp = page.locator("#ask-in")
            inp.click()
            if prefix:
                page.keyboard.type(prefix, delay=10)
            page.keyboard.type(mention_q, delay=15)

            page.wait_for_selector("#ask-mentions:not([hidden]) .am-item", timeout=6000)
            picked_name = page.locator("#ask-mentions .am-item.on .am-name").first.inner_text().strip()
            page.locator("#ask-mentions .am-item.on").first.click()

            val_after_pick = inp.input_value()
            if f"@{picked_name}" not in val_after_pick:
                failures.append(f"selecting .am-item did not insert @{picked_name!r} into #ask-in (got {val_after_pick!r})")

            if suffix:
                # pickAskMention inserts a trailing space after @Name
                clean_suffix = suffix[1:] if suffix.startswith(" ") else suffix
                if clean_suffix:
                    page.keyboard.type(clean_suffix, delay=10)

            page.click("#ask-send")
        else:
            page.fill("#ask-in", case.get("prompt") or "")
            page.click("#ask-send")

        # Wait for stream completion: #ask-send returns to .ask-send, no .hist-progress, and .msg-hist finished streaming
        page.wait_for_function(
            """() => {
                const btn = document.getElementById('ask-send');
                if (!btn || !btn.classList.contains('ask-send')) return false;
                if (document.querySelector('#ask-thread .hist-progress')) return false;
                const msgs = document.querySelectorAll('#ask-thread .msg-hist');
                if (!msgs.length) return false;
                const last = msgs[msgs.length - 1];
                if (last.querySelector('.hist-prose.streaming')) return false;
                return true;
            }""",
            timeout=timeout_ms,
        )

        # Wait briefly for all images inside the latest message to finish loading
        page.evaluate(
            """async () => {
                const msgs = document.querySelectorAll('#ask-thread .msg-hist');
                const last = msgs[msgs.length - 1];
                if (!last) return;
                const imgs = [...last.querySelectorAll('img')];
                await Promise.all(imgs.map(img => img.complete ? null : new Promise(res => {
                    const done = () => res();
                    img.addEventListener('load', done, { once: true });
                    img.addEventListener('error', done, { once: true });
                    setTimeout(done, 4000);
                })));
            }"""
        )

        # Expand .src-tray-toggle BEFORE capturing DOM so source chips are verified & collected
        tray_toggle = page.locator("#ask-thread .msg-hist").last.locator(".src-tray-toggle")
        if tray_toggle.count():
            tray_toggle.first.click()
            page.wait_for_timeout(100)

        # Capture ALL #askpanel DOM, image, map, doc, tray, suggest, and overflow telemetry BEFORE navigation clicks
        dom = page.evaluate(
            """() => {
                const panel = document.getElementById('askpanel');
                const msgs = document.querySelectorAll('#ask-thread .msg-hist');
                const last = msgs[msgs.length - 1];
                const userMsgs = document.querySelectorAll('#ask-thread .msg-user');
                const lastUser = userMsgs[userMsgs.length - 1];

                const proseEl = last ? last.querySelector('.hist-prose') : null;
                const proseText = proseEl ? (proseEl.innerText || proseEl.textContent || '').trim() : '';

                const chips = last
                    ? [...last.querySelectorAll('.pchip[data-go]')].map(el => el.dataset.go).filter(Boolean)
                    : [];

                const cardTypes = [];
                if (last) {
                    if (last.querySelector('.rich-photos-grid')) cardTypes.push('photos');
                    if (last.querySelector('.rich-map-card')) cardTypes.push('map');
                    if (last.querySelector('.rich-doc-card')) cardTypes.push('doc');
                    if (last.querySelector('.rich-people-strip')) cardTypes.push('people');
                }

                const photoSrcs = last
                    ? [...last.querySelectorAll('.rich-photos-grid img')].map(img => img.getAttribute('src') || '')
                    : [];
                const photoCaptions = last
                    ? [...last.querySelectorAll('.rich-photos-grid .rich-photo-cap')].map(c => (c.innerText || '').trim())
                    : [];

                const brokenImgs = last
                    ? [...last.querySelectorAll('img')]
                        .filter(img => !img.complete || img.naturalWidth === 0)
                        .map(img => img.getAttribute('src') || '(no src)')
                    : [];

                let mapSvgOk = true;
                const mapLabels = [];
                if (last) {
                    const svg = last.querySelector('.rich-map-card .rich-map-svg');
                    if (svg) {
                        const r = svg.getBoundingClientRect();
                        mapSvgOk = r.width > 0 && r.height > 0;
                    }
                    for (const el of last.querySelectorAll('.rich-map-card text, .rich-map-card .rich-map-meta strong, .rich-map-card .rich-map-meta span')) {
                        const t = (el.textContent || '').trim();
                        if (t) mapLabels.push(t);
                    }
                }

                const docTitles = last
                    ? [...last.querySelectorAll('.rich-doc-card .rich-doc-title')].map(el => (el.textContent || '').trim()).filter(Boolean)
                    : [];
                const docUrls = last
                    ? [...last.querySelectorAll('.rich-doc-card[data-ask-lburl]')].map(el => el.dataset.askLburl).filter(Boolean)
                    : [];

                const trayPanel = last ? last.querySelector('.src-tray-panel') : null;
                const srcTrayOpened = Boolean(trayPanel && !trayPanel.hidden);
                const sourceTitles = trayPanel
                    ? [...trayPanel.querySelectorAll('.src-chip .src-t')].map(el => (el.textContent || '').trim()).filter(Boolean)
                    : [];
                const stepsCount = trayPanel ? trayPanel.querySelectorAll('.hist-steps > div').length : 0;
                let srcBadgeWrapped = '';
                if (trayPanel) {
                    for (const b of trayPanel.querySelectorAll('button.src-chip .src-badge')) {
                        const lh = parseFloat(getComputedStyle(b).lineHeight) || 14;
                        if (b.getBoundingClientRect().height > lh * 2.1) {
                            srcBadgeWrapped = (b.textContent || '').trim();
                            break;
                        }
                    }
                }

                const followups = [...document.querySelectorAll('#ask-suggest button[data-askq]')]
                    .map(el => (el.textContent || '').trim())
                    .filter(Boolean);
                const fallbackPills = [...document.querySelectorAll('#ask-suggest .sug-pill.is-fact')]
                    .map(el => (el.textContent || '').trim())
                    .filter(Boolean);

                const mentionRendered = Boolean(lastUser && lastUser.querySelector('.u-mention'));
                const overflowPx = panel ? Math.max(0, Math.round(panel.scrollWidth - panel.clientWidth)) : 0;

                return {
                    proseText,
                    chips,
                    cardTypes,
                    photoSrcs,
                    photoCaptions,
                    brokenImgs,
                    mapSvgOk,
                    mapLabels,
                    docTitles,
                    docUrls,
                    srcTrayOpened,
                    sourceTitles,
                    stepsCount,
                    srcBadgeWrapped,
                    followups,
                    fallbackPills,
                    mentionRendered,
                    overflowPx,
                };
            }"""
        )

        telemetry.update(
            {
                "prose_text": dom["proseText"],
                "chips": dom["chips"],
                "card_types": dom["cardTypes"],
                "photo_srcs": dom["photoSrcs"],
                "broken_imgs": dom["brokenImgs"],
                "map_labels": dom["mapLabels"],
                "doc_titles": dom["docTitles"],
                "source_titles": dom["sourceTitles"],
                "followups": dom["followups"],
                "fallback_pills": dom["fallbackPills"],
                "mention_rendered": dom["mentionRendered"],
                "overflow_px": dom["overflowPx"],
                "page_errors": page_errors,
            }
        )
        extra.update(
            {
                "photo_captions": dom["photoCaptions"],
                "doc_urls": dom["docUrls"],
                "map_svg_ok": dom["mapSvgOk"],
                "src_tray_opened": dom["srcTrayOpened"],
                "steps_count": dom["stepsCount"],
                "src_badge_wrapped": dom["srcBadgeWrapped"],
            }
        )

        failures.extend(_check_case_expectations(case, telemetry, extra))

        # Interactive click spot-checks AFTER #askpanel DOM capture
        # (At width < 1360, clicking .pchip[data-go] closes #askpanel; clicking .rich-doc-card opens #lb)
        if not failures and vp >= 1200:
            last_msg = page.locator("#ask-thread .msg-hist").last
            doc_btn = last_msg.locator(".rich-doc-card")
            if doc_btn.count():
                doc_btn.first.click()
                try:
                    page.wait_for_selector("#lb.on.has-doc", timeout=4000)
                except Exception:
                    failures.append("clicking .rich-doc-card did not open #lb.on.has-doc")
                if page.evaluate("() => document.getElementById('lb')?.classList.contains('on')"):
                    if page.locator("#lb-sx:visible, #lb-x:visible").count():
                        page.locator("#lb-sx:visible, #lb-x:visible").first.click()
                    else:
                        page.keyboard.press("Escape")
            else:
                pchip = last_msg.locator(".pchip[data-go]")
                if pchip.count():
                    pchip.first.click()
                    try:
                        page.wait_for_selector("#panel.on", timeout=4000)
                    except Exception:
                        failures.append("clicking .pchip[data-go] did not open #panel.on")

    except Exception as exc:
        failures.append(f"browser runner exception: {exc}")
    finally:
        ctx.close()

    return {
        "id": case["id"],
        "viewport": vp,
        "ok": len(failures) == 0,
        "failures": failures,
        "telemetry": telemetry,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-url", required=True, help="Running site base URL (e.g. http://127.0.0.1:8788)")
    ap.add_argument("--cases-json", required=True, type=pathlib.Path, help="Input JSON path")
    ap.add_argument("--out", required=True, type=pathlib.Path, help="Output JSON path")
    ap.add_argument("--timeout-ms", type=int, default=90000, help="Per-case streaming timeout in ms")
    args = ap.parse_args()

    payload = json.loads(args.cases_json.read_text(encoding="utf-8"))
    base_url = _norm_base_url(payload.get("base_url") or args.base_url)
    cases = payload.get("cases") or []

    results: list[dict[str, Any]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for case in cases:
                viewports = case.get("viewports") or [1280]
                for vp in viewports:
                    results.append(_run_one_viewport(browser, base_url, case, int(vp), args.timeout_ms))
        finally:
            browser.close()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
