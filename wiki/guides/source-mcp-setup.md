# Local setup for CDLI and Logeionicon

These experimental integrations launch commands you install yourself. Use the section for your plugin on macOS or Linux. Both need Git and a client that can launch local stdio processes. Review the linked upstream code before running it. The revisions below identify the tested sources. Agora does not verify the binary found on your PATH at startup.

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

## Connect the client

Add the following directory to the PATH inherited by your client. For a terminal client, run this in the same shell before starting it.

```sh
export PATH="$HOME/.local/share/agora/mcp-tools/bin:$PATH"
```

Run `command -v cdli-mcp-server` or `command -v logeionicon-mcp` and confirm the result points to the intended command under that directory. Restart the client after changing its environment. A desktop app may inherit a different PATH from your shell. Both services send queries to external providers.
