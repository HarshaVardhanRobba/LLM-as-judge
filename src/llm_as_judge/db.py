"""Database connection helper. Every module that talks to Postgres imports get_conn from here."""

import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_conn() -> psycopg.Connection:
    """Open a new psycopg connection to the database named by DATABASE_URL."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set; add it to .env or the environment.")
    return psycopg.connect(url)
