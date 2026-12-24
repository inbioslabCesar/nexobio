"""Creates the NexoBio role and database. Passwords arrive in environment variables."""

import os
import sys

import psycopg
from psycopg import sql

NAME = "nexobio"


def main() -> None:
    password = os.environ["NEXOBIO_DB_PASSWORD"]
    with psycopg.connect(
        host="127.0.0.1",
        port=int(os.getenv("NEXOBIO_DB_PORT", "5432")),
        user="postgres",
        password=os.environ["NEXOBIO_PG_ADMIN_PASSWORD"],
        dbname="postgres",
        autocommit=True,
    ) as connection:
        owner = connection.execute(
            "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s", (NAME,)
        ).fetchone()
        if owner and owner[0] != NAME:
            sys.exit(f"The database {NAME} already exists and belongs to {owner[0]}. Not changed.")

        role = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (NAME,)).fetchone()
        verb = "ALTER" if role else "CREATE"
        statement = verb + " ROLE {} LOGIN PASSWORD {}"
        connection.execute(sql.SQL(statement).format(sql.Identifier(NAME), sql.Literal(password)))
        if not owner:
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier(NAME), sql.Identifier(NAME)
                )
            )
    print("Base de datos lista.")


if __name__ == "__main__":
    main()
