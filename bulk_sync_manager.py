"""
Optimized bulk sync manager for faster data synchronization
"""
import logging
from typing import List, Dict
from datetime import datetime
import psycopg2.extras
from auth_manager import DatabaseManager, DataValidator

logger = logging.getLogger(__name__)

class BulkSyncManager:
    """Optimized bulk synchronization manager"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.validator = DataValidator(db_manager)
    
    def bulk_sync_state_data(self, state_name: str, user_id: int, batch_size: int = 500) -> Dict:
        """Bulk sync all pending changes for a state using optimized batch processing"""
        try:
            sync_summary = {
                'state_name': state_name,
                'total_records': 0,
                'synced_records': 0,
                'failed_records': 0,
                'errors': [],
                'success': True,
                'sync_time': datetime.now()
            }
            
            # Get all pending records for the state
            pending_records = self._get_pending_records_bulk(state_name)
            if not pending_records:
                return sync_summary
            
            sync_summary['total_records'] = len(pending_records)
            logger.info(f"Starting bulk sync of {len(pending_records)} records for {state_name}")
            
            # Process in batches for memory efficiency
            for i in range(0, len(pending_records), batch_size):
                batch = pending_records[i:i+batch_size]
                batch_result = self._sync_batch_to_master(batch, user_id)
                
                sync_summary['synced_records'] += batch_result['success_count']
                sync_summary['failed_records'] += batch_result['failed_count']
                sync_summary['errors'].extend(batch_result['errors'])
                
                # Update progress
                progress = min(i + batch_size, len(pending_records))
                logger.info(f"Synced {progress}/{len(pending_records)} records")
            
            # Mark all successfully synced records in analyst DB
            self._mark_records_as_synced(state_name)
            
            sync_summary['success'] = sync_summary['failed_records'] == 0
            return sync_summary
            
        except Exception as e:
            logger.error(f"Error in bulk sync: {e}")
            return {
                'state_name': state_name,
                'success': False,
                'errors': [f'Bulk sync failed: {str(e)}']
            }
    
    def _get_pending_records_bulk(self, state_name: str) -> List[Dict]:
        """Get all pending records efficiently"""
        query = """
        SELECT id, settlement_name, state_name, lga_name, ward_name, 
               longitude, latitude, population, settlement_type, accessibility,
               data_source, collection_date, validation_status, created_by, updated_by
        FROM mlos 
        WHERE state_name = %s AND sync_status = 'pending' AND is_active = TRUE
        ORDER BY id
        """
        
        try:
            return self.db.execute_query(query, (state_name,), db_type='analyst') or []
        except Exception as e:
            logger.error(f"Error getting pending records: {e}")
            return []
    
    def _sync_batch_to_master(self, batch: List[Dict], user_id: int) -> Dict:
        """Sync a batch of records using bulk operations"""
        
        result = {
            'success_count': 0,
            'failed_count': 0,
            'errors': []
        }
        
        master_conn = None
        try:
            # Get fresh connection for each batch to avoid timeout issues
            master_conn = self.db.get_connection('master')
            if not master_conn:
                result['failed_count'] = len(batch)
                result['errors'].append("Failed to connect to master database")
                return result
            
            cur = master_conn.cursor()
            # Prepare bulk insert data
            insert_data = []
            for record in batch:
                insert_data.append((
                    record['settlement_name'],
                    record['state_name'], 
                    record['lga_name'],
                    record['ward_name'],
                    record['longitude'],
                    record['latitude'],
                    record['population'],
                    record['settlement_type'],
                    record['accessibility'],
                    record['data_source'],
                    record['collection_date'],
                    record.get('validation_status', 'pending'),
                    user_id,  # created_by
                    user_id,  # updated_by
                    'synced'  # sync_status
                ))
            
            # Bulk upsert using execute_values with ON CONFLICT to prevent duplicates
            upsert_query = """
            INSERT INTO mlos (
                settlement_name, state_name, lga_name, ward_name,
                longitude, latitude, population, settlement_type,
                accessibility, data_source, collection_date,
                validation_status, created_by, updated_by, sync_status
            ) VALUES %s
            ON CONFLICT (settlement_name, state_name, COALESCE(longitude, 0), COALESCE(latitude, 0))
            WHERE is_active = TRUE
            DO UPDATE SET
                lga_name = EXCLUDED.lga_name,
                ward_name = EXCLUDED.ward_name,
                population = EXCLUDED.population,
                settlement_type = EXCLUDED.settlement_type,
                accessibility = EXCLUDED.accessibility,
                data_source = EXCLUDED.data_source,
                collection_date = EXCLUDED.collection_date,
                validation_status = EXCLUDED.validation_status,
                updated_by = EXCLUDED.updated_by,
                updated_at = CURRENT_TIMESTAMP,
                version = mlos.version + 1
            RETURNING id
            """
            
            # Use execute_values for bulk upsert - much faster than individual operations
            psycopg2.extras.execute_values(
                cur, upsert_query, insert_data,
                template=None, page_size=100
            )
            
            inserted_ids = cur.fetchall()
            result['success_count'] = len(inserted_ids)
            
            master_conn.commit()
            cur.close()
        
        except Exception as e:
            logger.error(f"Batch sync error: {e}")
            result['failed_count'] = len(batch)
            result['errors'].append(f"Batch insert failed: {str(e)}")
            if master_conn:
                master_conn.rollback()
        
        finally:
            if master_conn:
                master_conn.close()
        
        return result
    
    def _mark_records_as_synced(self, state_name: str):
        """Mark all records as synced in analyst DB"""
        analyst_conn = self.db.get_connection('analyst')
        if not analyst_conn:
            return
        
        try:
            with analyst_conn.cursor() as cur:
                # Bulk update sync status
                update_query = """
                UPDATE mlos 
                SET sync_status = 'synced', updated_at = CURRENT_TIMESTAMP
                WHERE state_name = %s AND sync_status = 'pending' AND is_active = TRUE
                """
                cur.execute(update_query, (state_name,))
                analyst_conn.commit()
                logger.info(f"Marked {cur.rowcount} records as synced for {state_name}")
                
        except Exception as e:
            logger.error(f"Error marking records as synced: {e}")
        finally:
            analyst_conn.close()

def main():
    """Test the bulk sync functionality"""
    logging.basicConfig(level=logging.INFO)
    
    db_manager = DatabaseManager()
    bulk_sync = BulkSyncManager(db_manager)
    
    print("Testing bulk sync...")
    result = bulk_sync.bulk_sync_state_data("Borno", 1)
    print(f"Sync result: {result}")

if __name__ == "__main__":
    main()
