# amar-get-local-time

A single-tool MCP (Model Context Protocol) server. The tool, `get_local_time`,
returns the current time — or converts a given time — into any IANA timezone
(or common abbreviation like IST/PST/EST), formatted as `HH:MM:SS` in 24-hour
time.

## Run locally (stdio — for Claude Code / Claude Desktop)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python server.py
```

Register with Claude Code:

```bash
claude mcp add amar-get-local-time -s user -- /absolute/path/to/venv/bin/python /absolute/path/to/server.py
```

Or add to Claude Desktop's `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "amar-get-local-time": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["/absolute/path/to/server.py"]
    }
  }
}
```

## Run remotely (HTTP — for claude.ai custom connectors)

The server auto-switches to streamable-HTTP transport when a `PORT`
environment variable is present (set automatically by most cloud hosts):

```bash
PORT=8000 python server.py
```

It then listens on `http://0.0.0.0:$PORT/mcp`.

### Deploy to Render

1. Push this repo to GitHub.
2. In the [Render dashboard](https://dashboard.render.com), click **New +** →
   **Blueprint**, and point it at this repo (Render will read `render.yaml`
   automatically). Or create a **Web Service** manually with:
   - Build command: `pip install -r requirements.txt`
   - Start command: `python server.py`
3. Once deployed, your MCP endpoint is:
   `https://<your-service-name>.onrender.com/mcp`

### Connect from claude.ai

1. Go to **claude.ai → Settings → Connectors → Add custom connector**.
2. Paste the deployed URL, e.g. `https://amar-get-local-time.onrender.com/mcp`.
3. Save, then enable the connector in a chat and ask things like
   "What time is it right now in Tokyo?" or "Convert 9am New York time to IST."

Note: this server has no authentication — anyone with the URL can call the
tool. That's an acceptable risk for a read-only time-lookup tool, but do not
put anything sensitive in a server deployed this way.
