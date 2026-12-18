"""Docker entry point. The published port is restricted to host loopback."""
from app import create_app

api = create_app(database='/data/events.sqlite3', graph=True)
