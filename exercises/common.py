"""Loads the Sparkov training data for the exercises. No need to edit this file."""

import sqlite3
from pathlib import Path

import pandas as pd

TRAIN = Path(__file__).resolve().parents[1] / "data" / "fraudTrain.csv"
# Names, street and the card number itself are left out on purpose.
COLUMNS = ["trans_date_trans_time", "cc_num", "merchant", "category", "amt",
           "lat", "long", "merch_lat", "merch_long", "unix_time", "is_fraud"]


def load():
    """Return the training transactions as a DataFrame, oldest first."""
    df = pd.read_csv(TRAIN, usecols=COLUMNS)
    df["time"] = pd.to_datetime(df.pop("trans_date_trans_time"))
    df["card_id"] = pd.factorize(df.pop("cc_num"))[0]
    df["merchant"] = df["merchant"].str.removeprefix("fraud_")
    return df.sort_values(["time", "unix_time"]).reset_index(drop=True)


def database(df):
    """Copy the DataFrame into an in-memory SQLite table called tx (takes a little while)."""
    connection = sqlite3.connect(":memory:")
    df.assign(time=df["time"].astype(str)).to_sql("tx", connection, index=False)
    return connection


def sql(connection, query):
    """Run a SQL query and return the result as a DataFrame."""
    return pd.read_sql_query(query, connection)
