import asyncio
import json
from unittest.mock import AsyncMock, Mock
from uuid import uuid4
from config import DATABASE_URL

import psycopg

from consumer.consume import handle_message

#test that a duplicate message is processed only once and does not create duplicate records in the database
def test_duplicate_message_is_processed_once(monkeypatch):
    registration = f"TEST-{uuid4().hex}".upper()
    message_id = uuid4().hex

    payload = {
        "type": "company-upserted",
        "registrationNumber": registration,
        "updatedAt": "2026-08-14T09:00:00+08:00",
        "data": {
            "companyName": "Duplicate Test Company",
            "natureOfBusiness": "Operating coffee shops",
        },
    }

    encoder = Mock(return_value=None)
    monkeypatch.setattr("consumer.consume.embed_description", encoder)

    with psycopg.connect(
        DATABASE_URL,
    ) as connection:
        # Roll back test records when this block ends.
        with connection.transaction(force_rollback=True):
            for _ in range(2):
                message = AsyncMock()
                message.message_id = message_id
                message.body = json.dumps(payload).encode()

                asyncio.run(handle_message(message, connection))

                message.ack.assert_awaited_once()
                message.nack.assert_not_awaited()

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM processed_messages
                    WHERE message_id = %s
                    """,
                    (message_id,),
                )
                assert cursor.fetchone()[0] == 1

                cursor.execute(
                    """
                    SELECT COUNT(*) FROM companies
                    WHERE registration_number = %s
                    """,
                    (registration,),
                )
                assert cursor.fetchone()[0] == 1

            encoder.assert_called_once()

#test that an older event does not overwrite newer data in the database
def test_older_event_does_not_overwrite_newer_data(monkeypatch):
    registration = f"TEST-{uuid4().hex}".upper()

    monkeypatch.setattr(
        "consumer.consume.embed_description",
        Mock(return_value=None),
    )

    events = [
        ("2026-08-14T12:00:00+08:00", "New Name"),
        ("2026-08-14T09:00:00+08:00", "Old Name"),
    ]

    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=5,
    ) as connection:
        with connection.transaction(force_rollback=True):
            for updated_at, company_name in events:
                payload = {
                    "type": "company-upserted",
                    "registrationNumber": registration,
                    "updatedAt": updated_at,
                    "data": {
                        "companyName": company_name,
                        "natureOfBusiness": "Operating coffee shops",
                    },
                }

                message = AsyncMock()
                message.message_id = uuid4().hex
                message.body = json.dumps(payload).encode()

                asyncio.run(handle_message(message, connection))

                message.ack.assert_awaited_once()
                message.nack.assert_not_awaited()

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT company_name, source_updated_at
                    FROM companies
                    WHERE registration_number = %s
                    """,
                    (registration,),
                )

                row = cursor.fetchone()

                assert row is not None
                assert row[0] == "New Name"

                from datetime import datetime

                assert row[1] == datetime.fromisoformat(
                    "2026-08-14T12:00:00+08:00"
                )