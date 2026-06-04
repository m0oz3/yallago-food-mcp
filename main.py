import asyncio
from typing import Optional

from fastmcp import FastMCP

import database as db
import scraper

mcp = FastMCP("Yallago Food")

db.init_db()


@mcp.tool()
def get_db_status() -> dict:
    """Check how many restaurants and menu items are stored locally, and when data was last updated."""
    return db.get_status()


@mcp.tool()
def get_categories() -> list[str]:
    """Return all distinct restaurant categories available in the local database."""
    return db.get_categories()


@mcp.tool()
def list_restaurants(category: Optional[str] = None, open_only: bool = True) -> list[dict]:
    """
    List restaurants from the local database.

    Args:
        category: Optional filter by cuisine/category (partial match, e.g. "burger", "pizza").
        open_only: If True (default), only return currently open restaurants.
    """
    return db.list_restaurants(category=category, open_only=open_only)


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """
    Get the full menu for a specific restaurant, grouped by section.

    Args:
        restaurant_id: The restaurant ID (use list_restaurants to find IDs).
    """
    return db.get_menu(restaurant_id)


@mcp.tool()
def search_dishes(query: str) -> list[dict]:
    """
    Full-text search across all menu item names and descriptions.
    Returns matching dishes with restaurant name, price, and delivery info.

    Args:
        query: Search terms (e.g. "shawarma", "spicy chicken", "vegetarian").
    """
    return db.search_dishes(query)


@mcp.tool()
def update_data(city: str = "damascus") -> dict:
    """
    Fetch fresh restaurant and menu data from Yallago for the given city and update the local database.
    Uses direct API calls — typically completes in under a minute for 400+ restaurants.

    Args:
        city: City slug to scrape (default: "damascus").
    """
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(scraper.scrape_city(city))
    finally:
        loop.close()


if __name__ == "__main__":
    mcp.run()
