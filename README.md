# Yallago Food MCP

An MCP server that mirrors restaurant and menu data from [Yallago](https://delivery.yallago.net) into a local SQLite database, so Claude can help you choose food without you having to open the app.

## What it does

- Fetches all restaurants and full menus for a given city directly from the Yallago API
- Stores everything locally in SQLite with full-text search
- Exposes 6 MCP tools that Claude Desktop uses automatically when you chat about food

**Example prompts once installed:**
- *"I want something cheesy and filling under 500 SYP"*
- *"Find me an open shawarma place with a high rating"*
- *"What desserts are available right now?"*
- *"Help me pick lunch, I'm feeling something light"*

## Requirements

- Python 3.9+
- Claude Desktop

## Installation

### 1. Clone the repo

```bash
git clone https://github.com/b4n4n4s/yallago-food-mcp.git
cd yallago-food-mcp
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Register with Claude Desktop

Add the following to your Claude Desktop config file:

**macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`  
**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "yallago": {
      "command": "python",
      "args": ["/absolute/path/to/yallago-food-mcp/main.py"]
    }
  }
}
```

Replace `/absolute/path/to/yallago-food-mcp` with the actual path where you cloned the repo.

> **macOS tip:** Run `pwd` inside the cloned folder to get the absolute path.

If you have an existing `claude_desktop_config.json`, just add the `"yallago"` block inside `"mcpServers"`.

### 4. Restart Claude Desktop

Quit and reopen Claude Desktop. The `yallago` server will appear in the MCP tools panel.

### 5. Load the data

In any Claude conversation, ask:

> *"Update my Yallago data for Damascus"*

Claude will call `update_data()` which fetches all ~500 restaurants and their menus in about 30–60 seconds. You only need to do this once, and again whenever you want fresh data.

## Available tools

Claude calls these automatically — you don't need to invoke them manually.

| Tool | Description |
|------|-------------|
| `update_data(city)` | Fetch fresh data from Yallago for a city (default: `damascus`) |
| `get_db_status()` | Show how many restaurants/items are stored and when last updated |
| `list_restaurants(category, open_only)` | List restaurants, optionally filtered by cuisine |
| `get_menu(restaurant_id)` | Full menu for a specific restaurant, grouped by section |
| `search_dishes(query)` | Full-text search across all dish names and descriptions |
| `get_categories()` | All distinct cuisine categories in the database |

## Supported cities

Any city slug that Yallago supports, e.g. `damascus`, `aleppo`. Pass it to `update_data`:

> *"Update my Yallago data for Aleppo"*

## Notes

- Data is cached locally — no internet needed after the initial load
- The `data/` folder (SQLite DB) is gitignored and created on first run
- No API key or account required — uses Yallago's public endpoints
