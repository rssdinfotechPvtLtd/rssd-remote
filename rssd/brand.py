#!/usr/bin/env python3
"""Turn a RustDesk 1.5.5 checkout into RSSD-Remote. Usage:
   brand.py <checkout> --host HOST --key SERVER_PUBLIC_KEY --source URL [--logo logo.png]
Every edit must match exactly the expected number of times, otherwise it stops."""
import argparse, base64, re, shutil, subprocess, sys
from pathlib import Path

NAME, APPID = "RSSD-Remote", "com.rssdinfotech.remote"
SITE = "https://www.rssdinfotech.com"
p = argparse.ArgumentParser()
p.add_argument("src", type=Path)
for a in ("--host", "--key", "--source"): p.add_argument(a, required=True)
p.add_argument("--logo", type=Path)
a = p.parse_args(); S = a.src
if len(base64.b64decode(a.key, validate=True)) != 32: sys.exit("server key must be 32 bytes, base64")

def sub(f, old, new, n=1):
    q = S / f; t = q.read_text(encoding="utf-8"); c = t.count(old)
    if c != n: sys.exit(f"{f}: expected {n} of {old!r}, found {c}")
    q.write_text(t.replace(old, new), encoding="utf-8")

# hbb_common becomes a normal folder so our changes live in our own repository
hc = S / "libs/hbb_common"
if (hc / ".git").exists():
    g = hc / ".git"; shutil.rmtree(g) if g.is_dir() else g.unlink()
    (S / ".gitmodules").unlink()
    subprocess.run(["git", "-C", S, "rm", "-q", "--cached", "libs/hbb_common"], check=True)

C = "libs/hbb_common/src/config.rs"
sub(C, 'APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned())', f'APP_NAME: RwLock<String> = RwLock::new("{NAME}".to_owned())')
sub(C, '&["rs-ny.rustdesk.com"]', f'&["{a.host}"]')
sub(C, "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=", a.key)
# The person at the computer must press Accept, unless they change it in Settings
sub(C, "pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = Default::default();",
    'pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = RwLock::new(HashMap::from([("approve-mode".to_owned(), "click".to_owned())]));')

# Windows
sub("flutter/windows/runner/Runner.rc", '"RustDesk Remote Desktop"', f'"{NAME} Remote Desktop"')
sub("flutter/windows/runner/Runner.rc", '"ProductName", "RustDesk"', f'"ProductName", "{NAME}"')
for f in ("Cargo.toml", "libs/portable/Cargo.toml"):
    sub(f, 'ProductName = "RustDesk"', f'ProductName = "{NAME}"')
    sub(f, 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{NAME} Remote Desktop"')
# macOS
sub("flutter/macos/Runner/Configs/AppInfo.xcconfig", "PRODUCT_NAME = RustDesk", f"PRODUCT_NAME = {NAME}")
q = S / "flutter/macos/Runner.xcodeproj/project.pbxproj"; t = q.read_text()
t = t.replace("PRODUCT_BUNDLE_IDENTIFIER = com.carriez.rustdesk;", f"PRODUCT_BUNDLE_IDENTIFIER = {APPID};")
q.write_text(t.replace("path = RustDesk.app;", f'path = "{NAME}.app";').replace("RustDesk.app", f"{NAME}.app"))
sub("flutter/macos/Runner/Info.plist", "com.carriez.rustdesk", APPID)
sub("flutter/macos/Runner/Info.plist", "<string>rustdesk</string>", f"<string>{NAME.lower()}</string>")
b = S / "build.py"; b.write_text(b.read_text().replace("RustDesk.app", f"{NAME}.app"))
# Android
sub("flutter/android/app/build.gradle", 'applicationId "com.carriez.flutter_hbb"', f'applicationId "{APPID}"')
M = "flutter/android/app/src/main/"
sub(M + "AndroidManifest.xml", 'android:label="RustDesk"', f'android:label="{NAME}"')
sub(M + "AndroidManifest.xml", 'android:label="RustDesk Input"', f'android:label="{NAME} Input"')
sub(M + "AndroidManifest.xml", 'android:scheme="rustdesk"', f'android:scheme="{NAME.lower()}"')
sub(M + "res/values/strings.xml", "RustDesk", NAME, 3)
K = M + "kotlin/com/carriez/flutter_hbb/"
sub(K + "BootReceiver.kt", '"RustDesk is Open"', f'"{NAME} is Open"')
sub(K + "MainService.kt", 'DEFAULT_NOTIFY_TITLE = "RustDesk"', f'DEFAULT_NOTIFY_TITLE = "{NAME}"')
sub(K + "MainService.kt", '"RustDesk Service"', f'"{NAME} Service"')
# App screens: our links, original copyright kept, source link added (AGPL)
D = "flutter/lib/desktop/pages/desktop_setting_page.dart"
PRIV = f"https://{a.host}/privacy.html"
sub(D, "https://rustdesk.com/privacy.html", PRIV)
sub(D, "launchUrlString('https://rustdesk.com');", f"launchUrlString('{SITE}');")
sub(D, "              Container(\n                decoration: const BoxDecoration(color: Color(0xFF2c8cff)),",
f"""              InkWell(
                  onTap: () {{
                    launchUrlString('{a.source}');
                  }},
                  child: Text(
                    'Source code (AGPL-3.0, based on RustDesk)',
                    style: linkStyle,
                  ).marginSymmetric(vertical: 4.0)),
              Container(
                decoration: const BoxDecoration(color: Color(0xFF2c8cff)),""")
P = "flutter/lib/mobile/pages/settings_page.dart"
sub(P, "https://rustdesk.com/privacy.html", PRIV)
sub(P, "'https://rustdesk.com/'", f"'{SITE}'", 2)
sub(P, "Text('rustdesk.com',", "Text('www.rssdinfotech.com',", 2)
sub(P, f"                  launchUrlString('{PRIV}'),\n              leading: Icon(Icons.privacy_tip),\n            )",
f"""                  launchUrlString('{PRIV}'),
              leading: Icon(Icons.privacy_tip),
            ),
            SettingsTile(
              title: Text('Source code (AGPL-3.0, based on RustDesk)'),
              onPressed: (context) => launchUrlString('{a.source}'),
              leading: Icon(Icons.code),
            )""")
I = "flutter/lib/desktop/pages/install_page.dart"
sub(I, "https://rustdesk.com/privacy.html", PRIV, 2)
sub("flutter/lib/desktop/widgets/tabbar_widget.dart", '"RustDesk",', f'"{NAME}",')

# Build only Windows 64-bit, Mac (Intel + Apple chip) and Android
W = S / ".github/workflows/flutter-build.yml"; L = W.read_text().split("\n")
off = {"generate-sbom", "build-for-windows-sciter", "build-rustdesk-ios", "publish_unsigned", "publish-signed-update-metadata",
       "build-rustdesk-linux", "build-rustdesk-linux-riscv64", "build-rustdesk-linux-sciter", "build-appimage", "build-flatpak", "build-rustdesk-web"}
out, job, seen = [], None, set()
for l in L:
    m = re.fullmatch(r"  ([\w-]+):", l)
    if m: job = m[1]
    if job in off and re.match(r"    if: ", l): continue
    out.append(l)
    if m and job in off: out.append("    if: false"); seen.add(job)
if seen != off: sys.exit(f"jobs not found: {off - seen}")
t = "\n".join(out)
i = t.index("          - {\n              target: aarch64-pc-windows-msvc,"); j = t.index("            }\n", i) + len("            }\n"); t = t[:i] + t[j:]
for step in ("Build msi", "Build pre-built MSI template", "Upload unsigned msi template"):
    i = t.index(f"      - name: {step}\n"); j = t.index("        if: env.UPLOAD_ARTIFACT == 'true'", i)
    if "- name:" in t[i + 10:j]: sys.exit(step)
    t = t[:j] + "        if: false" + t[j + len("        if: env.UPLOAD_ARTIFACT == 'true'"):]
t = t.replace("RustDesk.app/Contents/MacOS/RustDesk", f"{NAME}.app/Contents/MacOS/{NAME}").replace("RustDesk.app", f"{NAME}.app")
W.write_text(t)
for f in ("flutter-nightly.yml", "flutter-tag.yml", "ci.yml", "flutter-ci.yml", "fdroid.yml", "playground.yml", "clear-cache.yml", "pr-evidence-check.yml", "update-webpki-roots.yml"):
    (S / ".github/workflows" / f).unlink()
(S / ".github/workflows/rssd-build.yml").write_text("""name: Build RSSD-Remote apps
on:
  workflow_dispatch:
permissions:
  contents: write
jobs:
  build:
    uses: ./.github/workflows/flutter-build.yml
    secrets: inherit
    with:
      upload-artifact: true
      upload-tag: "rssd-remote-1.0"
""")

if a.logo:
    from PIL import Image
    im = Image.open(a.logo).convert("RGBA"); s = max(im.size)
    sq = Image.new("RGBA", (s, s), (0, 0, 0, 0)); sq.paste(im, ((s - im.width) // 2, (s - im.height) // 2)); im = sq
    def png(f, n): im.resize((n, n), Image.LANCZOS).save(S / f)
    for f in [q for q in (S / "res").glob("*.png") if "tray" not in q.name] + list((S / M / "res").glob("mipmap-*/ic_launcher*.png")):
        n = Image.open(f).size[0]; k = im.resize((n, n), Image.LANCZOS)
        if "foreground" in f.name:  # phones cut the edges of this one, so keep the picture inside
            t2 = round(n * .72); k = Image.new("RGBA", (n, n), im.resize((1, 1), Image.BOX, (0, 0, im.width, 20)).getpixel((0, 0)))
            k.paste(im.resize((t2, t2), Image.LANCZOS), ((n - t2) // 2,) * 2)
        k.save(f)
    for f in ("res/icon.ico", "res/tray-icon.ico", "flutter/windows/runner/resources/app_icon.ico"):
        im.save(S / f, sizes=[(n, n) for n in (16, 32, 48, 64, 128, 256)])
    png("flutter/assets/icon.png", 256)
    for f in (S / "flutter/macos").rglob("*.icns"): im.resize((1024, 1024), Image.LANCZOS).save(f)
r = S / "README.md"
r.write_text(f"# {NAME}\n\nRemote support app by RSSD Infotech Pvt Ltd. It is a modified version of [RustDesk 1.5.5](https://github.com/rustdesk/rustdesk) "
 f"and is released under the same licence, AGPL-3.0 (see `LICENCE`). RSSD Infotech is not affiliated with RustDesk or Purslane.\n\n"
 f"Changes: app name and icons, default connection server, links, accept-by-click as the default, and a smaller build workflow.\n\n---\n\n" + r.read_text(encoding="utf-8"), encoding="utf-8")
print("branded OK")
