"""
Reset sync status to retry synchronization
"""
from auth_manager import DatabaseManager
import logging

logging.basicConfig(level=logging.INFO)

def reset_sync_status():
    """Reset sync status for all records"""
    
    db_manager = DatabaseManager()
    
    # Reset sync status in analyst DB
    analyst_conn = db_manager.get_connection('analyst')
    if analyst_conn:
        try:
            with analyst_conn.cursor() as cur:
                # Reset all records to pending
                cur.execute("""
                    UPDATE mlos 
                    SET sync_status = 'pending', updated_at = CURRENT_TIMESTAMP 
                    WHERE is_active = TRUE
                """)
                analyst_conn.commit()
                print(f"Reset {cur.rowcount} records to pending sync status")
                
        except Exception as e:
            print(f"Error resetting sync status: {e}")
        finally:
            analyst_conn.close()

if __name__ == "__main__":
    reset_sync_status()
