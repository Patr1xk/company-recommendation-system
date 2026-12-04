import psycopg
from config import DATABASE_URL

with psycopg.connect(
    DATABASE_URL
) as connection:
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        print("Connected to:", cursor.fetchone()[0])