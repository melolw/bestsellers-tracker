import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from pathlib import Path
import pandas as pd
DATA_PATH = Path("data/processed/bestsellers.csv")

def get_engine():
    """Create a SQLAlchemy engine for the local Postgres database.

    Reads the connection settings from the .env file.

    Returns:
        Engine: A SQLAlchemy engine connected to the bestsellers database.

    Raises:
        EnvironmentError: If a connection setting is missing from .env.
    """
    load_dotenv()
    settings = {}
    for name in ["POSTGRES_PORT", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"]:
        value = os.getenv(name)
        if not value:
            raise EnvironmentError(f"Missing {name} in the .env file.")
        settings[name] = value
    user = settings["POSTGRES_USER"]
    pw = settings["POSTGRES_PASSWORD"]
    port = settings["POSTGRES_PORT"]
    db = settings["POSTGRES_DB"]
    engine = create_engine(f"postgresql+psycopg://{user}:{pw}@localhost:{port}/{db}")
    return engine

def read_processed():
    """Read the processed bestsellers CSV produced by transform.py.

    Returns:
        DataFrame: One row per book, list and week, with parsed dates.
    """
    return pd.read_csv(DATA_PATH, parse_dates=["bs_published_date"])

def load_table(df, engine):
    """Replace the contents of the bestsellers table with the given data.

    Empties the table and inserts all rows in a single transaction, so the
    table is never left empty or half-filled if the insert fails. Running it
    again with the same data gives the same result.

    Args:
        df: The processed DataFrame.
        engine: The SQLAlchemy engine to load into.
    """
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE bestsellers"))
        df.to_sql("bestsellers", con=conn, if_exists="append", index=False)

def main():
    """Run the load step: processed CSV → Postgres table, with a row count check."""
    engine = get_engine()
    df = read_processed()

    load_table(df, engine)

    with engine.begin() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM bestsellers"))
        row_count = result.scalar()
        if len(df) != row_count:
            raise RuntimeError(f"Row count mismatch after load: CSV has {len(df)} rows, table has {row_count}.")
        print(f"Successfully added bestsellers table with {row_count} rows")

if __name__ == "__main__": 
    main()