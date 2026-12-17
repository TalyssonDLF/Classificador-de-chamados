#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../web/downloads
cargo build --release --locked --target x86_64-pc-windows-gnu --target aarch64-apple-darwin
python3 notices.py
cp "$(find target/x86_64-pc-windows-gnu/release/build/webview2-com-sys-*/out/x64 -name WebView2Loader.dll -print -quit)" target/WebView2Loader.dll
makensis -V2 installer.nsi
bundle=target/Nexo.app/Contents
mkdir -p "$bundle/MacOS" "$bundle/Resources"
cp Info.plist "$bundle/"
cp target/aarch64-apple-darwin/release/nexo "$bundle/MacOS/Nexo"
cp Nexo.icns target/Avisos.txt "$bundle/Resources/"
rcodesign sign target/Nexo.app
(cd target && zip -q -r -FS ../../web/downloads/Nexo-1.0.0-macOS-arm64.zip Nexo.app)
(cd ../web/downloads && sha256sum Nexo-1.0.0-* > SHA256SUMS.txt)
