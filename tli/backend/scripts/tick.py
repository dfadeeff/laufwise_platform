"""Run the clock once by hand (ladder, day links, sending) and print what it did.

    .venv/bin/python -m scripts.tick

Writes to the database like the worker does; the worker itself stays off (settings.worker_an).
"""

import asyncio

from app.main import uhr_tick

if __name__ == "__main__":
    print(asyncio.run(uhr_tick()))
