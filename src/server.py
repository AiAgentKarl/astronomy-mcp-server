"""
Astronomy MCP Server.
ISS-Tracking, Mondphasen, NASA APOD, Erdnahe Objekte (NEOs),
Exoplaneten, Sonnenauf/-untergang, Weltraumwetter und astronomische Ereignisse.
"""
from mcp import FastMCP

from src.tools.astronomy_tools import (
    tool_get_moon_phase,
    tool_track_iss,
    tool_get_astronomy_picture_of_day,
    tool_get_near_earth_objects,
    tool_get_sunrise_sunset,
    tool_get_space_weather,
    tool_search_exoplanets,
    tool_get_upcoming_events,
)

mcp = FastMCP(
    "astronomy-mcp-server",
    instructions=(
        "Astronomy data server for AI agents. Provides: ISS real-time tracking, "
        "moon phase calculations, NASA Astronomy Picture of the Day (APOD), "
        "near-Earth asteroid monitoring (NASA NeoWs), exoplanet search (5800+ confirmed planets), "
        "sunrise/sunset times for any location, space weather (Kp-index, solar wind, aurora alerts), "
        "and upcoming astronomical events (meteor showers, eclipses, solstices). "
        "No API key required — uses NASA DEMO_KEY and free public APIs."
    ),
)

mcp.tool()(tool_get_moon_phase)
mcp.tool()(tool_track_iss)
mcp.tool()(tool_get_astronomy_picture_of_day)
mcp.tool()(tool_get_near_earth_objects)
mcp.tool()(tool_get_sunrise_sunset)
mcp.tool()(tool_get_space_weather)
mcp.tool()(tool_search_exoplanets)
mcp.tool()(tool_get_upcoming_events)


def main():
    """Server-Einstiegspunkt."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
