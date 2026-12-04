import asyncio
import aio_pika
import psycopg
from consumer.validation import CompanyEvent
from pydantic import ValidationError
from pgvector.psycopg import register_vector
from consumer.embeddings import embed_description
from config import DATABASE_URL, RABBITMQ_URL

async def handle_message(message, db_connection):
    try:
        company_event = CompanyEvent.model_validate_json(message.body)
    except ValidationError as e:
        try:
            with db_connection.transaction():
                with db_connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO processed_messages (message_id)
                        VALUES (%s)
                        ON CONFLICT DO NOTHING
                        RETURNING message_id
                        """,
                        (
                            message.message_id,
                        )
                    )

                    #fetch the result
                    if cursor.fetchone() is not None:
                        cursor.execute(
                            """
                            INSERT INTO rejected_messages (
                                message_id, raw_body, reason
                            )
                            VALUES (%s, %s, %s)
                            """,
                            (
                                message.message_id,
                                message.body,
                                str(e),
                            ),
                        )

            await message.ack()
            print("Invalid message saved for investigation")
        except Exception:
            await message.nack(requeue=True)
            raise

        return
    

    try:
        data = company_event.data

        with db_connection.transaction():
            with db_connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO processed_messages (message_id)
                    VALUES(%s)
                    ON CONFLICT DO NOTHING
                    RETURNING message_id
                    """,
                    (message.message_id,)
                )

                if cursor.fetchone() is not None:
                    if company_event.type == "company-struck-off":
                        cursor.execute(
                            """
                            INSERT INTO companies (
                                registration_number,
                                source_updated_at,
                                status
                            )
                            VALUES (%s, %s, 'struck_off')
                            ON CONFLICT (registration_number)
                            DO UPDATE SET
                                status = 'struck_off',
                                source_updated_at = EXCLUDED.source_updated_at,
                                stored_at = NOW()
                            WHERE companies.source_updated_at IS NULL
                               OR EXCLUDED.source_updated_at
                                  > companies.source_updated_at
                            """,
                            (
                                company_event.registrationNumber,
                                company_event.updatedAt,
                            ),
                        )

                    else:
                        embedding = embed_description(data.natureOfBusiness)

                        cursor.execute(
                            """
                            INSERT INTO companies (
                                registration_number,
                                company_name,
                                nature_of_business,
                                state,
                                industry,
                                source_updated_at,
                                embedding
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (registration_number) DO UPDATE SET
                                company_name = EXCLUDED.company_name,
                                nature_of_business = EXCLUDED.nature_of_business,
                                state = EXCLUDED.state,
                                industry = EXCLUDED.industry,
                                source_updated_at = EXCLUDED.source_updated_at,
                                stored_at = NOW(),
                                embedding = EXCLUDED.embedding
                            WHERE companies.source_updated_at IS NULL
                                OR EXCLUDED.source_updated_at > companies.source_updated_at
                            """,
                            (
                                company_event.registrationNumber,
                                data.companyName,
                                data.natureOfBusiness,
                                data.state,
                                data.industry,
                                company_event.updatedAt,
                                embedding
                            )
                        )

        await message.ack()
        print("Saved.")
    except Exception:
        await message.nack(requeue=True)
        raise

async def main():
    connection = await aio_pika.connect_robust(
        RABBITMQ_URL
    )

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)

        queue = await channel.declare_queue(
            "company-events",
            durable=True,
        )

        print("Waiting for messages. Press Ctrl+C to stop.")

        with psycopg.connect(
            DATABASE_URL,
            connect_timeout=5,
        ) as db_connection:
            register_vector(db_connection)
            db_connection.commit()

            async with queue.iterator() as messages:
                async for message in messages:
                    await handle_message(message, db_connection)

if __name__ == "__main__":
    asyncio.run(main())
