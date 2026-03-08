# =============================================================================
# weather_server.py — An MCP Server that exposes weather tools to an AI agent
# =============================================================================
#
# WHAT IS THIS FILE?
# This file is an MCP (Model Context Protocol) *server*. Think of it like a
# waiter in a restaurant: it doesn't make decisions, it just takes orders
# (tool calls) from the AI and returns results (weather data).
#
# HOW DOES IT FIT IN THE BIG PICTURE?
#
#   You (terminal)  <-->  agent.py (the AI brain)  <-->  weather_server.py (this file)
#                                                              |
#                                                     Open-Meteo Weather API
#                                                       (free, no key needed)
#
# WHAT IS MCP?
# MCP is a standard way for AI models to discover and call external tools.
# Instead of hardcoding what tools exist, the agent asks the server at runtime:
# "What tools do you have?" — and the server replies with a list of tools and
# their descriptions. The AI reads those descriptions and decides when to use them.
#
# =============================================================================


# --- IMPORTS -----------------------------------------------------------------
# Python comes with many built-in modules. We also install third-party ones.

import asyncio          # Lets Python do multiple things "at once" (async/await)
import httpx            # A library for making HTTP requests (calling weather APIs)
import json             # Converts Python dicts <-> JSON strings

# These come from the official MCP Python SDK (pip install mcp)
from mcp.server import Server           # The base MCP server class
from mcp.server.stdio import stdio_server  # Makes the server talk over stdin/stdout
from mcp.types import (
    Tool,               # Represents a tool definition (name, description, schema)
    TextContent,        # Wraps a text result to send back to the agent
)


# --- CONSTANTS ---------------------------------------------------------------
# Constants are values that don't change. Using ALL_CAPS is a Python convention.

# Open-Meteo is a free weather API — no API key required!
# It takes latitude/longitude and returns weather data.
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo doesn't take city names — it needs lat/lng coordinates.
# We use a separate free API (geocoding) to convert city names → coordinates.
GEOCODING_API_URL = "https://geocoding-api.open-meteo.com/v1/search"

# WMO Weather Interpretation Codes — Open-Meteo returns a number like "61"
# instead of "rainy". This dictionary maps those numbers to human-readable text.
# Source: https://open-meteo.com/en/docs
WMO_WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Slight showers", 81: "Moderate showers", 82: "Violent showers",
    85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}


# --- HELPER FUNCTIONS --------------------------------------------------------
# Helper functions do one specific job and are called by the main tool functions.

async def get_coordinates(city: str) -> tuple[float, float, str]:
    """
    Converts a city name into latitude and longitude coordinates.

    WHY async? Because this function makes a network request, which takes time.
    Instead of freezing the whole program while waiting, async lets Python do
    other things. The 'await' keyword means "pause here until the result arrives".

    Args:
        city: A string like "London" or "New York"

    Returns:
        A tuple of (latitude, longitude, full_city_name)
        e.g. (51.5074, -0.1278, "London, England, United Kingdom")

    Raises:
        ValueError: If the city is not found
    """
    # httpx.AsyncClient is like opening a browser tab to make web requests
    async with httpx.AsyncClient() as client:
        response = await client.get(
            GEOCODING_API_URL,
            params={"name": city, "count": 1, "language": "en", "format": "json"}
            # params= adds query parameters to the URL, like:
            # https://geocoding-api.open-meteo.com/v1/search?name=London&count=1...
        )
        data = response.json()  # Parse the JSON response into a Python dictionary

    # Check if the API found any results
    if not data.get("results"):
        raise ValueError(f"City '{city}' not found. Try a different spelling.")

    result = data["results"][0]  # Take the first (best) match

    # Build a readable location name like "London, England, United Kingdom"
    full_name = result["name"]
    if result.get("admin1"):   # admin1 = state/province/region
        full_name += f", {result['admin1']}"
    if result.get("country"):
        full_name += f", {result['country']}"

    return result["latitude"], result["longitude"], full_name


async def fetch_current_weather(lat: float, lon: float) -> dict:
    """
    Fetches current weather data from Open-Meteo for given coordinates.

    Args:
        lat: Latitude (e.g. 51.5074)
        lon: Longitude (e.g. -0.1278)

    Returns:
        A dictionary with weather data like temperature, wind speed, etc.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            WEATHER_API_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": [          # Which "current" fields to include
                    "temperature_2m",         # Air temp at 2 metres above ground
                    "relative_humidity_2m",   # Humidity %
                    "apparent_temperature",   # "Feels like" temperature
                    "precipitation",          # Rain/snow in last hour (mm)
                    "weather_code",           # WMO code (we decode with WMO_WEATHER_CODES)
                    "wind_speed_10m",         # Wind speed at 10m height
                    "wind_direction_10m",     # Wind direction in degrees
                ],
                "wind_speed_unit": "mph",
                "temperature_unit": "celsius",
            }
        )
        return response.json()


async def fetch_forecast(lat: float, lon: float, days: int) -> dict:
    """
    Fetches a multi-day weather forecast from Open-Meteo.

    Args:
        lat: Latitude
        lon: Longitude
        days: Number of forecast days (1–7)

    Returns:
        A dictionary with daily forecast data
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            WEATHER_API_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": [
                    "weather_code",
                    "temperature_2m_max",   # Highest temp of the day
                    "temperature_2m_min",   # Lowest temp of the day
                    "precipitation_sum",    # Total rain/snow for the day (mm)
                    "wind_speed_10m_max",   # Max wind speed of the day
                ],
                "forecast_days": days,
                "wind_speed_unit": "mph",
                "temperature_unit": "celsius",
            }
        )
        return response.json()


def wind_direction_to_compass(degrees: float) -> str:
    """
    Converts wind direction in degrees to a compass direction.

    Example: 90 degrees → "E" (East)

    Args:
        degrees: Wind direction in degrees (0–360)

    Returns:
        A compass abbreviation like "N", "SW", "NNE", etc.
    """
    directions = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    # There are 16 compass points. Each covers 360/16 = 22.5 degrees.
    # We divide degrees by 22.5, round to nearest int, and use modulo to wrap around.
    index = round(degrees / 22.5) % 16
    return directions[index]


# --- MCP SERVER SETUP --------------------------------------------------------

# Create the MCP server instance. The name "weather-server" is what the agent
# will see when it connects and asks "who are you?".
server = Server("weather-server")


# --- TOOL DEFINITIONS --------------------------------------------------------
# @server.list_tools() is a "decorator" — it tells MCP: "call this function
# whenever someone asks what tools are available".
#
# Think of this as the menu in a restaurant. The AI reads this menu and decides
# which dish (tool) to order.

@server.list_tools()
async def list_tools() -> list[Tool]:
    """Returns the list of tools this server exposes."""
    return [
        Tool(
            name="get_current_weather",
            description=(
                "Get the current weather conditions for any city. "
                "Returns temperature, humidity, wind speed, and a description "
                "of current conditions. Use this for present-moment weather questions."
            ),
            # inputSchema defines what arguments this tool accepts.
            # It uses JSON Schema format — a standard way to describe data shapes.
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "The city name, e.g. 'London' or 'New York'"
                    }
                },
                "required": ["city"]  # 'city' must always be provided
            }
        ),
        Tool(
            name="get_weather_forecast",
            description=(
                "Get a multi-day weather forecast for any city. "
                "Returns daily high/low temperatures, precipitation, and conditions "
                "for up to 7 days. Use this for future weather questions."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "The city name, e.g. 'Tokyo' or 'Paris'"
                    },
                    "days": {
                        "type": "integer",
                        "description": "Number of forecast days (1 to 7)",
                        "minimum": 1,
                        "maximum": 7,
                        "default": 3
                    }
                },
                "required": ["city"]
            }
        ),
    ]


# --- TOOL EXECUTION ----------------------------------------------------------
# @server.call_tool() is another decorator. This function runs whenever the AI
# actually decides to *use* one of the tools from the list above.

@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """
    Executes the requested tool and returns the result.

    Args:
        name:      The tool name the AI wants to call (e.g. "get_current_weather")
        arguments: The arguments the AI is passing (e.g. {"city": "London"})

    Returns:
        A list containing a TextContent object with the result as a string.
        MCP always expects a list back, even if there's only one result.
    """

    # --- Tool: get_current_weather ---
    if name == "get_current_weather":
        city = arguments["city"]

        try:
            # Step 1: Convert city name to lat/lng
            lat, lon, full_name = await get_coordinates(city)

            # Step 2: Fetch current weather using those coordinates
            data = await fetch_current_weather(lat, lon)

            # Step 3: Extract the values we care about from the API response
            current = data["current"]
            temp        = current["temperature_2m"]
            feels_like  = current["apparent_temperature"]
            humidity    = current["relative_humidity_2m"]
            precip      = current["precipitation"]
            wind_speed  = current["wind_speed_10m"]
            wind_deg    = current["wind_direction_10m"]
            weather_code = current["weather_code"]

            # Step 4: Decode the weather code to human-readable text
            conditions = WMO_WEATHER_CODES.get(weather_code, f"Unknown (code {weather_code})")
            wind_dir   = wind_direction_to_compass(wind_deg)

            # Step 5: Format everything into a readable text response
            result = (
                f"Current weather in {full_name}:\n"
                f"  Conditions:   {conditions}\n"
                f"  Temperature:  {temp}°C (feels like {feels_like}°C)\n"
                f"  Humidity:     {humidity}%\n"
                f"  Precipitation:{precip} mm (last hour)\n"
                f"  Wind:         {wind_speed} mph {wind_dir}\n"
            )

        except ValueError as e:
            # If get_coordinates raised a ValueError (city not found), return it
            result = f"Error: {e}"
        except Exception as e:
            # Catch any other unexpected errors gracefully
            result = f"Unexpected error fetching weather: {e}"

        # Wrap the result string in TextContent and return it in a list
        return [TextContent(type="text", text=result)]

    # --- Tool: get_weather_forecast ---
    elif name == "get_weather_forecast":
        city = arguments["city"]
        days = arguments.get("days", 3)  # .get() with a default = use 3 if not provided

        try:
            lat, lon, full_name = await get_coordinates(city)
            data = await fetch_forecast(lat, lon, days)

            daily = data["daily"]

            # Build the forecast output day by day
            lines = [f"{days}-day forecast for {full_name}:\n"]

            # zip() lets us loop over multiple lists at the same time
            # e.g. date[0], code[0], max[0], min[0], precip[0] together
            for date, code, t_max, t_min, precip, wind in zip(
                daily["time"],
                daily["weather_code"],
                daily["temperature_2m_max"],
                daily["temperature_2m_min"],
                daily["precipitation_sum"],
                daily["wind_speed_10m_max"],
            ):
                conditions = WMO_WEATHER_CODES.get(code, f"Unknown ({code})")
                lines.append(
                    f"  {date}: {conditions}, "
                    f"{t_min}–{t_max}°C, "
                    f"precip: {precip}mm, "
                    f"wind: {wind}mph"
                )

            result = "\n".join(lines)  # Join all lines into a single string

        except ValueError as e:
            result = f"Error: {e}"
        except Exception as e:
            result = f"Unexpected error fetching forecast: {e}"

        return [TextContent(type="text", text=result)]

    # --- Unknown tool ---
    else:
        # This shouldn't happen, but it's good practice to handle it
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


# --- ENTRY POINT -------------------------------------------------------------
# In Python, this block only runs when you execute this file directly:
#   python weather_server.py
#
# It does NOT run when another file imports this file.

if __name__ == "__main__":
    async def main():
        # stdio_server sets up communication over stdin/stdout.
        # This is how the MCP agent talks to the server — by reading and writing
        # to standard input/output streams (like pipes between processes).
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options()
            )

    # asyncio.run() starts the async event loop and runs our main() coroutine.
    # Think of it as pressing the "start" button for our async program.
    asyncio.run(main())
