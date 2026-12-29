#!/usr/bin/env bash
# Bengü Android — GitHub Actions'ın ürettiği imzasız APK ve AAB'yi imzalar.
# Kullanım:  BENGU_ANAHTAR=bengu.jks BENGU_PAROLA_DOSYASI=parola.txt android/araclar/imzala.sh <indirilen klasör> <çıktı klasörü>
# Gerekenler: JDK (jarsigner) ve Android build-tools ya da `apt install apksigner zipalign`.
set -euo pipefail
kaynak=$1 cikti=$2
: "${BENGU_ANAHTAR:?imza anahtarı}" "${BENGU_PAROLA_DOSYASI:?parola dosyası}"
surum=$(sed -n 's/^SURUM = "\(.*\)"/\1/p' "$(dirname "$0")/../../surum.py")
mkdir -p "$cikti"
apk=$(find "$kaynak" -name '*-unsigned.apk') aab=$(find "$kaynak" -name '*.aab')
zipalign -c 4 "$apk"  # Gradle hizalar; burada yalnız denetlenir
apksigner sign --ks "$BENGU_ANAHTAR" --ks-key-alias bengu --ks-pass "file:$BENGU_PAROLA_DOSYASI" --v1-signing-enabled false --v4-signing-enabled false \
  --out "$cikti/Bengu-$surum.apk" "$apk"
apksigner verify --verbose --print-certs "$cikti/Bengu-$surum.apk" | grep -E '^Verified|certificate (DN|SHA-256)'
jarsigner -keystore "$BENGU_ANAHTAR" -storepass:file "$BENGU_PAROLA_DOSYASI" -signedjar "$cikti/Bengu-$surum.aab" "$aab" bengu >/dev/null
jarsigner -verify "$cikti/Bengu-$surum.aab" | grep verified
(cd "$cikti" && sha256sum "Bengu-$surum".* | tee "Bengu-$surum.sha256")
