"""
Setup script specifically for the master database
"""
from auth_manager import DatabaseManager
import logging

logging.basicConfig(level=logging.INFO)

def setup_master_db():
    """Setup the master database schema"""
    
    db_manager = DatabaseManager()
    
    print("Setting up master database schema...")
    
    # Read SQL setup file
    with open('master_db_tables.sql', 'r') as f:
        sql_script = f.read()
    
    # Execute on master DB
    try:
        conn = db_manager.get_connection('master')
        if conn:
            with conn.cursor() as cur:
                cur.execute(sql_script)
            conn.commit()
            conn.close()
            print("Master database schema setup complete!")
        else:
            print("Failed to connect to master database")
    except Exception as e:
        print(f"Error setting up master database: {e}")

if __name__ == "__main__":
    setup_master_db()
