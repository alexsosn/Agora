# Local setup for CDLI, Logeionicon and IIIF MCP

These experimental integrations launch commands you install yourself. Use the section for your plugin on macOS or Linux. CDLI and Logeionicon need Git. All three need a client that can launch local stdio processes. Review the linked upstream code before running it. The revisions below identify the tested sources. Agora does not verify the binary found on your PATH at startup.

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

## Connect the client

Add the following directory to the PATH inherited by your client. For a terminal client, run this in the same shell before starting it.

```sh
export PATH="$HOME/.local/share/agora/mcp-tools/bin:$PATH"
```

Run `command -v cdli-mcp-server`, `command -v logeionicon-mcp` or `command -v iiif-mcp` and confirm the result points to the intended command under that directory. Restart the client after changing its environment. A desktop app may inherit a different PATH from your shell. These services send queries to external providers.
