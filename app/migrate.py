from sqlalchemy import inspect, text

from app.database import engine


migrations = {
    "hostels": {
        "quarterly_fee": "NUMERIC(10, 2) NOT NULL DEFAULT 0"
    },
    "student_hostel_allocations": {
        "vacated_on": "DATE"
    },
    "student_charges": {
        "source": "VARCHAR(30) NOT NULL DEFAULT 'regular'",
        "source_reference_id": "INTEGER"
    },
    "students": {
        "status": "VARCHAR(20) NOT NULL DEFAULT 'Active'"
    },
    "users": {
        "student_id": "INTEGER REFERENCES students(id)",
        "teacher_id": "INTEGER REFERENCES teachers(id)"
    },
    
    "payment_allocations": {
    "invoice_item_id": "INTEGER REFERENCES invoice_items(id)"
}
}


with engine.begin() as connection:
    inspector = inspect(connection)
    existing_tables = inspector.get_table_names()

    for table, columns in migrations.items():
        if table not in existing_tables:
            continue

        existing_columns = {
            column["name"]
            for column in inspector.get_columns(table)
        }

        for column_name, column_type in columns.items():
            if column_name not in existing_columns:
                connection.execute(
                    text(
                        f"ALTER TABLE {table} "
                        f"ADD COLUMN {column_name} {column_type}"
                    )
                )

print("Database migration completed.")