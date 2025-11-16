"""
Remove duplicate records from master database and add unique constraints
"""
from auth_manager import DatabaseManager
import logging

logging.basicConfig(level=logging.INFO)

def remove_duplicates_and_add_constraints():
    """Remove duplicates and add unique constraints"""
    
    db_manager = DatabaseManager()
    master_conn = db_manager.get_connection('master')
    
    if not master_conn:
        print("Failed to connect to master database")
        return
    
    try:
        with master_conn.cursor() as cur:
            print("Checking for duplicates...")
            
            # Check current count
            cur.execute("SELECT COUNT(*) FROM mlos WHERE is_active = TRUE")
            total_before = cur.fetchone()[0]
            print(f"Total records before cleanup: {total_before}")
            
            # Find duplicates based on settlement_name, state_name, longitude, latitude
            duplicate_check_query = """
            SELECT settlement_name, state_name, longitude, latitude, COUNT(*) as count
            FROM mlos 
            WHERE is_active = TRUE
            GROUP BY settlement_name, state_name, longitude, latitude
            HAVING COUNT(*) > 1
            ORDER BY count DESC
            """
            
            cur.execute(duplicate_check_query)
            duplicates = cur.fetchall()
            
            if duplicates:
                print(f"Found {len(duplicates)} sets of duplicate records")
                
                # Remove duplicates, keeping only the earliest record (lowest id)
                remove_duplicates_query = """
                DELETE FROM mlos 
                WHERE id NOT IN (
                    SELECT MIN(id)
                    FROM mlos 
                    WHERE is_active = TRUE
                    GROUP BY settlement_name, state_name, COALESCE(longitude, 0), COALESCE(latitude, 0)
                )
                AND is_active = TRUE
                """
                
                cur.execute(remove_duplicates_query)
                removed_count = cur.rowcount
                print(f"Removed {removed_count} duplicate records")
            else:
                print("No duplicates found")
            
            # Check count after cleanup
            cur.execute("SELECT COUNT(*) FROM mlos WHERE is_active = TRUE")
            total_after = cur.fetchone()[0]
            print(f"Total records after cleanup: {total_after}")
            
            # Add unique constraint to prevent future duplicates
            print("Adding unique constraint...")
            
            try:
                # Create unique index on key fields to prevent duplicates
                constraint_query = """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_mlos_unique_settlement 
                ON mlos (settlement_name, state_name, COALESCE(longitude, 0), COALESCE(latitude, 0))
                WHERE is_active = TRUE
                """
                cur.execute(constraint_query)
                print("Added unique constraint on settlement + location")
                
            except Exception as e:
                print(f"Note: Constraint may already exist or conflict: {e}")
            
            master_conn.commit()
            print("Duplicate removal and constraint addition completed!")
            
    except Exception as e:
        print(f"Error during cleanup: {e}")
        if master_conn:
            master_conn.rollback()
    
    finally:
        if master_conn:
            master_conn.close()

if __name__ == "__main__":
    remove_duplicates_and_add_constraints()
