def load_config():
    """
    Returns a dictionary of database connection parameters.
    """
    return {
        "host": "localhost",
        "database": "phonebook_db",
        "user": "postgres",
        "password": "galym2080",
        "port": 5432  # Default PostgreSQL port
    }