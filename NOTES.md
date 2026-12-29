# Matthew's School 8: project notes

Source of truth. Update on every change.

## Basics
- Repo: `gnotesamsung7-hue/matthews-school-8` (public). Package name: `com.markdave.matthewsschool8`. Do not change it.
- Version: `const VERSION` in `docs/index.html`, plus the text in `docs/qr-card.html`. Current: **1.1.0** (30 Dec 2026).
- The whole game is one file, `docs/index.html` (three.js r128, qrcode.js, jsQR and the fonts are inside it). Nothing loads from the internet.

## Layout
```
docs/index.html      the game (GitHub Pages serves this folder; the workflow copies it into the app)
docs/qr-card.html    printable A6 QR card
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

## Tested / not tested
- Tested: full game and four simulated phones in a headless browser, QR codes decoded, Java Wi-Fi code over real sockets with 4 phones on one machine.
- APK build: green on GitHub Actions (30 Dec 2026), signed with the project key.
- Not tested: real phones, real Wi-Fi or hotspot, camera scan on a device, frame rate and sound on a phone.
