# Matthew's School 8: project notes

Source of truth. Update on every change.

## Basics
- Repo: `gnotesamsung7-hue/matthews-school-8` (public). Package name: `com.markdave.matthewsschool8`. Do not change it.
- Version: `const VERSION` in `docs/index.html`, plus the text in `docs/qr-card.html`. Current: **1.2.0** (31 Dec 2026).
- The whole game is one file, `docs/index.html` (three.js r128, qrcode.js, jsQR and the fonts are inside it). Nothing loads from the internet.

## Layout
```
docs/index.html      the game (GitHub Pages serves this folder; the workflow copies it into the app)
docs/qr-card.html    printable A6 QR card
models/              Blender script and .blend for every prop and character
docs/art/            optional pictures, see ART_PROMPTS.md
app/                 Android wrapper: MainActivity (WebView), LanBridge (Wi-Fi co-op)
.github/workflows/main.yml   builds the signed APK on every push to main
```

## Build and signing
- Built only on GitHub Actions. Link that always gets the newest build:
  `https://github.com/gnotesamsung7-hue/matthews-school-8/releases/latest/download/matthews-school-8.apk`
- GitHub Secrets needed: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`. The build stops with a clear message if the key is missing.
- The real key lives in `Documents/Secrets/matthews-school-8/` on the personal laptop, with a USB backup. Losing it means every phone must uninstall to update.

## Co-op (2 to 4 phones, app only)
- Host phone: TCP 47331, UDP announcement 47332. One JSON line per message.
- Player 1 is the authority: halls, glitches, hints, map, and the only one who opens doors. Guests' doors are votes.
- All phones must run the same version. Jump scares follow each phone's own SPOOK switch.
- The join QR holds `MS8:` plus Player 1's Wi-Fi addresses.

## Decisions
- Scary mode is web only (`?mode=scary`), so its QR needs GitHub Pages turned on (main, /docs).
- The app opens the game at `https://appassets.androidplatform.net/`, served from inside the APK, because the camera needs an https page.
- Sound studio: not built yet (left for later, 30 Dec 2026).

## Places and controls (1.2.0)
- Hall N shows place `(S.tour + N) % 8`, so no two halls in a run look the same. MAP changes the start, only in Hall 0.
- `PLACES` in `docs/index.html` holds each place: room shape, props, `tick` (idle animation) and its own glitches. A glitch only moves live models; `home()` puts everything back.
- Props come from `models/make_kit.py` (Blender, `pip install bpy`). It writes `kit.json`, which sits in `docs/index.html` in the `kitData` script tag. After changing a model, replace that tag's content.
- Rounded shapes only: Mark wants nothing blocky.
- Moving: tap = walk there, hold = walk and steer, swipe = look, button or Space = turn around. The arrow pad is gone. Walking stays within 1.75 of the middle, so you never walk through furniture.
- The game lowers its drawing sharpness by itself when it runs under about 33 frames a second.

## Tested / not tested
- Tested: full game and four simulated phones in a headless browser, QR codes decoded, Java Wi-Fi code over real sockets with 4 phones on one machine.
- APK build: green on GitHub Actions (30 Dec 2026), signed with the project key.
- Not tested: real phones, real Wi-Fi or hotspot, camera scan on a device, frame rate and sound on a phone.
