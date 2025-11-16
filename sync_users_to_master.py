"""
Sync users from analyst DB to master DB to resolve foreign key constraints
"""
from auth_manager import DatabaseManager
import logging

logging.basicConfig(level=logging.INFO)

def sync_users_to_master():
    """Copy users from analyst to master DB"""
    
    db_manager = DatabaseManager()
    
    # Get users from analyst DB
    analyst_conn = db_manager.get_connection('analyst')
    master_conn = db_manager.get_connection('master')
    
    if not analyst_conn or not master_conn:
        print("Failed to connect to databases")
        return
    
    try:
        # Get users from analyst DB
        with analyst_conn.cursor() as cur:
            cur.execute("SELECT id, username, email, password_hash, role, state_id, is_active FROM users")
            users = cur.fetchall()
        
        if not users:
            print("No users found in analyst DB")
            return
        
        # Insert users into master DB
        with master_conn.cursor() as cur:
            for user in users:
                insert_query = """
                INSERT INTO users (id, username, email, password_hash, role, state_id, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    username = EXCLUDED.username,
                    email = EXCLUDED.email,
                    role = EXCLUDED.role,
                    state_id = EXCLUDED.state_id,
                    is_active = EXCLUDED.is_active
                """
                cur.execute(insert_query, user)
        
        master_conn.commit()
        print(f"Synced {len(users)} users to master DB")
        
    except Exception as e:
        print(f"Error syncing users: {e}")
        if master_conn:
            master_conn.rollback()
    
    finally:
        if analyst_conn:
            analyst_conn.close()
        if master_conn:
            master_conn.close()

if __name__ == "__main__":
    sync_users_to_master()
