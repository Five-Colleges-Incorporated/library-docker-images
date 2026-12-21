"""Entrypoint for weekly circulation snapshot."""

import logging
import os
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime, timedelta

import boto3
import polars as pl
import psycopg
from botocore.exceptions import ClientError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()


class SnapshotAlreadyExistsError(Exception):
    """Raised when a snapshot already exists."""

    def __init__(self, key: str):
        """Initialize a new SnapshotAlreadyExistsError."""
        msg = f"Snapshot already taken for {key}"
        super().__init__(msg)


@contextmanager
def _create_spaces_client():
    session = boto3.session.Session()
    with closing(session.client("s3")) as s3:
        yield s3


def _snapshot_week_start() -> date:
    if len(ts := os.getenv("TODAY", "")) > 0:
        today = date.fromisoformat(ts)
    else:
        today = datetime.now(UTC).date()
    return today - timedelta(days=today.weekday() + 7)


def take_snapshot(week_start: date):
    """Downloads the latest uploaded users file to a fixed location."""
    database_url = os.getenv("LDLITE_URL", "")
    if len(database_url) == 0:
        msg = "Expected LDLITE_URL was not found"
        raise ValueError(msg)

    bucket = os.getenv("SNAPSHOT_BUCKET")
    key = f"snapshot_week={week_start.isoformat()}/data.parquet"

    logger.info("Checking for snapshot %s in %s", key, bucket)
    with _create_spaces_client() as s3:
        try:
            s3.head_object(Bucket=bucket, Key=key)
            raise SnapshotAlreadyExistsError(key)
        except ClientError as err:
            if err.response.get("ResponseMetadata", {}).get("HTTPStatusCode") != 404:
                raise

    logger.info("Querying for circ records")
    with psycopg.connect(database_url) as conn:
        snapshot_records = (
            pl.scan_database(
                """
SELECT
    c.id AS circ_id
    ,c.date AS circ_date
    ,u.type AS user_type
    ,u.custom_fields__user_type AS cf__user_type
    ,u.custom_fields__institution AS institution
    ,u.patron_group
FROM audit.circulation_logs__t c
LEFT JOIN users.users__t u ON
    c.user_barcode = u.barcode
WHERE
    c.date >= %s AND
    c.date < %s
            """,
                conn,
                params=[week_start, week_start + timedelta(days=7)],
            )
            .cast(
                {
                    "circ_id": pl.String,
                    "circ_date": pl.Datetime,
                    "user_type": pl.String,
                    "cf__user_type": pl.String,
                    "institution": pl.String,
                    "patron_group": pl.String,
                },
            )
            .collect()
        )
        logger.info("Found %s circ records", snapshot_records.height)

        s3_location = f"s3://{bucket}/{key}"
        snapshot_records.write_parquet(s3_location)
        logger.info("Wrote snapshot to %s", s3_location)


def main():
    """The cli entrypoint to run the snapshot."""
    take_snapshot(_snapshot_week_start())


if __name__ == "__main__":
    main()
