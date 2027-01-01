# Local setup for source and bundled tools

These integrations launch commands you install yourself. Use the section for your plugin on macOS or Linux. CDLI and Logeionicon need Git. All tools need a client that can launch local stdio processes. Review the linked upstream code before running it. The revisions below identify the tested sources. Agora does not verify the binary found on your PATH at startup.

## CDLI

Install Node.js with npm. Build [cdli-mcp-server](https://github.com/macayu17/cdli-mcp-server) once in a persistent directory. npm links the command to the checkout, so keep that directory after setup.

```sh
(
  set -eu
  prefix="$HOME/.local/share/agora/mcp-tools"
  mkdir -p "$prefix"
  git clone --no-checkout https://github.com/macayu17/cdli-mcp-server.git "$prefix/cdli"
  cd "$prefix/cdli"
  git checkout --detach fb78bae5f734420bf5c5d4566d331e6d92267a74
  npm ci --ignore-scripts --no-audit --no-fund
  npm run build
  npm install --global --prefix "$prefix" --ignore-scripts --no-audit --no-fund .
)
```

[Connect the client](#connect-the-client), install `cdli@agora` and ask it to call `get_periods`. A list of historical periods confirms live catalogue access. The `ping` tool tests the local process only.

## Logeionicon

Install uv. Keep the [Logeionicon checkout](https://github.com/Corykidios/logeionicon_mcp) in place. The server stores your personal dictionary in `logeionicon/favorites.json` there. Back up this file before replacing the checkout. The setup creates a launcher in the private prefix and refuses to overwrite an existing launcher.

```sh
(
  set -eu
  prefix="$HOME/.local/share/agora/mcp-tools"
  mkdir -p "$prefix/bin"
  git clone --no-checkout https://github.com/Corykidios/logeionicon_mcp.git "$prefix/logeionicon"
  cd "$prefix/logeionicon"
  git checkout --detach 26148efd6746c0834e3556514cec18be8471715c
  uv venv --python 3.13 .venv
  uv pip install --python .venv/bin/python -r requirements.txt 'mcp<2'
  set -C
  cat > "$prefix/bin/logeionicon-mcp" <<'LAUNCH'
#!/bin/sh
root="$HOME/.local/share/agora/mcp-tools/logeionicon"
exec "$root/.venv/bin/python" -E -s "$root/logeionicon.py"
LAUNCH
  chmod +x "$prefix/bin/logeionicon-mcp"
)
```

[Connect the client](#connect-the-client), install `logeionicon@agora` and ask it to look up λόγος. Expect a dictionary entry. The separate favorites tool can modify local data.

## IIIF MCP

Install Node.js, curl and shasum. The upstream [v1.1.0 bundle](https://github.com/code4history/IIIF_MCP/releases/tag/v1.1.0) corresponds to commit `57e71e96f200e08dfc96b99058a6b47007f46ab9`. Verify its release digest before making the launcher available.

```sh
(
  set -eu
  prefix="$HOME/.local/share/agora/mcp-tools"
  mkdir -p "$prefix/bin"
  mkdir "$prefix/iiif-mcp"
  cd "$prefix/iiif-mcp"
  curl -fLsS https://github.com/code4history/IIIF_MCP/releases/download/v1.1.0/iiif-mcp-bundle.js -o iiif-mcp-bundle.js
  echo '22821b1ae016a7549cf1dac72a00cefc4b867184224b7cc4efe6a12d576c6bf2  iiif-mcp-bundle.js' | shasum -a 256 -c -
  set -C
  cat > "$prefix/bin/iiif-mcp" <<'LAUNCH'
#!/bin/sh
exec node "$HOME/.local/share/agora/mcp-tools/iiif-mcp/iiif-mcp-bundle.js"
LAUNCH
  chmod +x "$prefix/bin/iiif-mcp"
)
```

[Connect the client](#connect-the-client), install `iiif-mcp@agora` and ask for the label of the [IIIF Cookbook example](https://iiif.io/api/cookbook/recipe/0001-mvm-image/manifest.json). Expect “Simplest Image Example” in the label. Use trusted public URLs and avoid passing credentials.

## Ugarit OCR

[UgaritOCR](https://github.com/alexsosn/UgaritOCR#readme) recognizes **printed Latin transliteration** with signs such as ḥ, ṣ, ṯ and ʿ. Use it for scanned editions and dictionaries. It cannot decipher tablet photographs. Install Git, uv and Poppler (`pdfinfo` and `pdftoppm`). Allow space for Python 3.11, Kraken, PyTorch and downloaded checkpoints.

```sh
(
  set -eu
  prefix="$HOME/.local/share/agora/mcp-tools"
  mkdir -p "$prefix/bin" "$HOME/UgaritOCR"
  git clone --no-checkout https://github.com/alexsosn/UgaritOCR.git "$prefix/ugarit-ocr"
  cd "$prefix/ugarit-ocr"
  git checkout --detach 523f72194dc51ca45ca6cb20ad440242d69cba76
  uv sync --locked --python 3.11
  set -C
  cat > "$prefix/bin/ugarit-ocr-mcp" <<'LAUNCH'
#!/bin/sh
set -eu
cd "$HOME/.local/share/agora/mcp-tools/ugarit-ocr"
export UGARITIC_OCR_ALLOWED_ROOTS="${UGARITIC_OCR_ALLOWED_ROOTS:-$HOME/UgaritOCR}"
exec .venv/bin/python -E -s -m mcp_server
LAUNCH
  chmod +x "$prefix/bin/ugarit-ocr-mcp"
)
```

[Connect the client](#connect-the-client) and install `ugarit-ocr@agora`. Place a test scan under `~/UgaritOCR`. The launcher restricts input to this directory by default. Upstream also permits its checkout. To use other directories, set `UGARITIC_OCR_ALLOWED_ROOTS` to a colon-separated list of absolute paths before starting the client.

Ask for `ugaritic_list_models`. If empty, list releases and use `ugaritic_download_model` to cache the published v2 checkpoint. Then call `ugaritic_ocr_image` on the absolute path to one page and compare diacritics with the scan. Use a copy for PDF text-layer replacement. PDF jobs run asynchronously, so keep the session open until you have retrieved the result.

## Connect the client

Add the following directory to the PATH inherited by your client. For a terminal client, run this in the same shell before starting it.

```sh
export PATH="$HOME/.local/share/agora/mcp-tools/bin:$PATH"
```

Run `command -v cdli-mcp-server`, `command -v logeionicon-mcp`, `command -v iiif-mcp` or `command -v ugarit-ocr-mcp` and confirm the result points to the intended command under that directory. Restart the client after changing its environment. A desktop app may inherit a different PATH from your shell. CDLI, Logeionicon and IIIF MCP send requests to external services. UgaritOCR runs recognition locally.
