#!/bin/bash

# ============================================================
# AWV Toolbox - GitHub Release Checker
#
# Controleert alle plugins uit config/tools.json:
# 1. JSON-structuur
# 2. GitHub-download
# 3. ZIP-integriteit
# 4. SHA-256
# 5. metadata.txt
# 6. Versienummer
#
# Werkt op macOS.
# Wijzigt geen bestaande plugins of GitHub-bestanden.
# ============================================================

set -u

# Ga naar de map waarin dit script staat.
cd "$(dirname "$0")" || exit 1

CATALOG="config/tools.json"

TEMP_DIR=$(mktemp -d)
trap 'rm -rf "$TEMP_DIR"' EXIT

MANIFEST="$TEMP_DIR/plugins.tsv"

ERRORS=0
CHECKED=0

echo ""
echo "=========================================="
echo " AWV TOOLBOX - RELEASE CONTROLE"
echo "=========================================="
echo ""

# ------------------------------------------------------------
# 1. Controleer benodigde programma's
# ------------------------------------------------------------

for command in python3 curl unzip shasum; do
    if ! command -v "$command" >/dev/null 2>&1; then
        echo "FOUT: $command ontbreekt."
        exit 1
    fi
done

# ------------------------------------------------------------
# 2. Controleer catalogus
# ------------------------------------------------------------

if [ ! -f "$CATALOG" ]; then
    echo "FOUT: $CATALOG ontbreekt."
    exit 1
fi

if ! python3 - "$CATALOG" > "$MANIFEST" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)

    tools = data["tools"]

    if not isinstance(tools, list) or not tools:
        raise ValueError("Geen tools gevonden")

    seen = set()

    for tool in tools:
        if tool.get("type") != "plugin":
            continue

        values = [
            tool["id"],
            tool["version"],
            tool["release_url"],
            tool["sha256"],
        ]

        if not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError("Ontbrekende of ongeldige velden")

        if any("\t" in v or "\n" in v for v in values):
            raise ValueError("Ongeldige tekens in catalogus")

        if values[0] in seen:
            raise ValueError("Dubbele plugin-ID: " + values[0])

        seen.add(values[0])

        if not values[2].startswith(
            "https://github.com/DavyMeeus/QGIS/releases/download/"
        ):
            raise ValueError("Onverwachte download-URL: " + values[0])

        if len(values[3]) != 64 or any(
            c not in "0123456789abcdefABCDEF"
            for c in values[3]
        ):
            raise ValueError("Ongeldige SHA-256: " + values[0])

        print("\t".join(values))

except (OSError, KeyError, ValueError, TypeError, json.JSONDecodeError) as e:
    print("Catalogusfout:", e, file=sys.stderr)
    sys.exit(1)
PY
then
    echo "FOUT: Cataloguscontrole mislukt."
    exit 1
fi

echo "Catalogus: OK"
echo ""

# ------------------------------------------------------------
# 3. Controleer iedere plugin
# ------------------------------------------------------------

while IFS="$(printf '\t')" read -r ID VERSION URL EXPECTED_SHA
do
    CHECKED=$((CHECKED + 1))

    echo "------------------------------------------"
    echo "Plugin: $ID"
    echo "Versie: $VERSION"
    echo "------------------------------------------"

    ZIP="$TEMP_DIR/$ID.zip"

    # Download
    HTTP_CODE=$(curl -L -sS \
        --connect-timeout 15 \
        --max-time 120 \
        --retry 2 \
        -w "%{http_code}" \
        -o "$ZIP" \
        "$URL")

    if [ "$HTTP_CODE" != "200" ]; then
        echo "FOUT: Download mislukt (HTTP $HTTP_CODE)"
        ERRORS=$((ERRORS + 1))
        echo ""
        continue
    fi

    echo "Download: OK (HTTP 200)"

    # ZIP-integriteit
    if ! unzip -tq "$ZIP" >/dev/null 2>&1; then
        echo "FOUT: Ongeldige ZIP"
        ERRORS=$((ERRORS + 1))
        echo ""
        continue
    fi

    echo "ZIP-integriteit: OK"

    # SHA-256
    ACTUAL_SHA=$(shasum -a 256 "$ZIP" | awk '{print $1}')

    if [ "$ACTUAL_SHA" = "$EXPECTED_SHA" ]; then
        echo "SHA-256: OK"
    else
        echo "FOUT: SHA-256 verschilt"
        echo "Verwacht: $EXPECTED_SHA"
        echo "Werkelijk: $ACTUAL_SHA"
        ERRORS=$((ERRORS + 1))
    fi

    # metadata.txt
    METADATA="$ID/metadata.txt"

    if ! unzip -Z1 "$ZIP" | grep -Fxq "$METADATA"; then
        echo "FOUT: $METADATA ontbreekt"
        ERRORS=$((ERRORS + 1))
        echo ""
        continue
    fi

    # Lees metadata via Python voor betrouwbare INI-verwerking.
    ACTUAL_VERSION=$(unzip -p "$ZIP" "$METADATA" |
        python3 -c '
import configparser
import sys

try:
    config = configparser.ConfigParser(interpolation=None)
    config.read_file(sys.stdin)
    print(config.get("general", "version"))
except Exception:
    sys.exit(1)
')

    if [ "$ACTUAL_VERSION" = "$VERSION" ]; then
        echo "Metadata-versie: OK ($VERSION)"
    else
        echo "FOUT: Metadata-versie verschilt"
        echo "Catalogus: $VERSION"
        echo "ZIP: ${ACTUAL_VERSION:-ontbreekt}"
        ERRORS=$((ERRORS + 1))
    fi

    echo ""

done < "$MANIFEST"

# ------------------------------------------------------------
# 4. Eindresultaat
# ------------------------------------------------------------

echo "=========================================="
echo " EINDRESULTAAT"
echo "=========================================="

echo "Gecontroleerde plugins: $CHECKED"
echo "Gevonden fouten: $ERRORS"

if [ "$CHECKED" -eq 0 ]; then
    echo "FOUT: Geen plugins gecontroleerd."
    exit 1
elif [ "$ERRORS" -eq 0 ]; then
    echo "SUCCES: Alle GitHub Releases zijn correct."
    exit 0
else
    echo "WAARSCHUWING: Corrigeer de gevonden fouten."
    exit 1
fi