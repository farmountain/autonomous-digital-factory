import os

import psycopg

password = os.environ["POSTGRES_PASSWORD"]

connection = psycopg.connect(
    host="localhost",
    port=5432,
    dbname="adf",
    user="adf",
    password=password,
)

with connection:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")

        result = cursor.fetchone()

        print("Database connection successful:", result)

connection.close()
