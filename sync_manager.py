"""
Data Synchronization Manager for MDGSS
Handles sync between Analyst DB and Master DB
"""
import json
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import logging
from auth_manager import DatabaseManager, DataValidator

logger = logging.getLogger(__name__)

class SyncManager:
    """Manages data synchronization between Analyst and Master databases"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self.validator = DataValidator(db_manager)
    
    def get_pending_changes(self, state_name: str = None) -> List[Dict]:
        """Get all pending changes from analyst DB"""
        try:
            where_clause = "WHERE m.sync_status = 'pending' AND m.is_active = TRUE"
            params = []
            
            if state_name:
                where_clause += " AND m.state_name = %s"
                params.append(state_name)
            
            query = f"""
            SELECT m.*, u.username as modified_by_username
            FROM mlos m
            LEFT JOIN users u ON m.updated_by = u.id
            {where_clause}
            ORDER BY m.updated_at DESC
            """
            
            return self.db.execute_query(query, tuple(params), db_type='analyst')
        except Exception as e:
            logger.error(f"Error getting pending changes: {e}")
            return []
    
    def get_sync_conflicts(self, state_name: str = None) -> List[Dict]:
        """Identify potential sync conflicts"""
        try:
            # Get records that have been modified in both databases since last sync
            query = """
            WITH master_records AS (
                SELECT id, settlement_name, state_name, updated_at as master_updated_at,
                       master_record_id
                FROM mlos 
                WHERE state_name = COALESCE(%s, state_name)
            ),
            analyst_records AS (
                SELECT id, settlement_name, state_name, updated_at as analyst_updated_at,
                       master_record_id, sync_status
                FROM mlos 
                WHERE state_name = COALESCE(%s, state_name) 
                AND sync_status = 'pending'
            )
            SELECT a.*, m.master_updated_at
            FROM analyst_records a
            JOIN master_records m ON a.master_record_id = m.id
            WHERE a.analyst_updated_at > m.master_updated_at
            """
            
            params = (state_name, state_name)
            return self.db.execute_query(query, params, db_type='analyst')
        except Exception as e:
            logger.error(f"Error checking sync conflicts: {e}")
            return []
    
    def validate_sync_data(self, records: List[Dict]) -> Dict:
        """Validate data before sync"""
        if records is None:
            records = []
            
        validation_summary = {
            'total_records': len(records),
            'valid_records': 0,
            'invalid_records': 0,
            'validation_errors': [],
            'can_sync': True
        }
        
        for record in records:
            errors = self.validator.validate_record(record)
            if errors:
                validation_summary['invalid_records'] += 1
                validation_summary['validation_errors'].append({
                    'record_id': record.get('id'),
                    'settlement_name': record.get('settlement_name'),
                    'errors': errors
                })
            else:
                validation_summary['valid_records'] += 1
        
        # Determine if sync can proceed
        validation_summary['can_sync'] = validation_summary['invalid_records'] == 0
        
        return validation_summary
    
    def sync_record_to_master(self, record: Dict, sync_mode: str = 'upsert') -> Dict:
        """Sync a single record to master database"""
        try:
            result = {'success': False, 'message': '', 'master_id': None}
            
            # Check if record exists in master
            if record.get('master_record_id'):
                # Update existing record
                update_query = """
                UPDATE mlos SET 
                    settlement_name = %s, state_name = %s, lga_name = %s, ward_name = %s,
                    longitude = %s, latitude = %s, population = %s, settlement_type = %s,
                    accessibility = %s, data_source = %s, collection_date = %s,
                    validation_status = %s, updated_at = CURRENT_TIMESTAMP, 
                    updated_by = %s, version = version + 1
                WHERE id = %s
                RETURNING id
                """
                
                params = (
                    record['settlement_name'], record['state_name'], record['lga_name'],
                    record['ward_name'], record['longitude'], record['latitude'],
                    record['population'], record['settlement_type'], record['accessibility'],
                    record['data_source'], record['collection_date'], record['validation_status'],
                    record['updated_by'], record['master_record_id']
                )
                
                master_result = self.db.execute_query(update_query, params, db_type='master')
                
                if master_result:
                    result['success'] = True
                    result['master_id'] = master_result[0]['id']
                    result['message'] = 'Record updated in master database'
                else:
                    result['message'] = 'Failed to update record in master database'
            
            else:
                # Insert new record or update existing (UPSERT)
                upsert_query = """
                INSERT INTO mlos (
                    settlement_name, state_name, lga_name, ward_name, longitude, latitude,
                    population, settlement_type, accessibility, data_source, collection_date,
                    validation_status, created_by, updated_by, sync_status
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'synced'
                )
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
                
                params = (
                    record['settlement_name'], record['state_name'], record['lga_name'],
                    record['ward_name'], record['longitude'], record['latitude'],
                    record['population'], record['settlement_type'], record['accessibility'],
                    record['data_source'], record['collection_date'], record['validation_status'],
                    record.get('created_by'), record.get('updated_by')
                )
                
                master_result = self.db.execute_query(upsert_query, params, db_type='master')
                
                if master_result:
                    result['success'] = True
                    result['master_id'] = master_result[0]['id']
                    result['message'] = 'Record inserted into master database'
                    
                    # Update analyst record with master_record_id
                    self.db.execute_query(
                        "UPDATE mlos SET master_record_id = %s WHERE id = %s",
                        (result['master_id'], record['id']),
                        db_type='analyst',
                        fetch=False
                    )
                else:
                    result['message'] = 'Failed to insert record into master database'
            
            return result
            
        except Exception as e:
            logger.error(f"Error syncing record to master: {e}")
            return {'success': False, 'message': f'Sync error: {str(e)}', 'master_id': None}
    
    def sync_state_data(self, state_name: str, user_id: int) -> Dict:
        """Sync all pending changes for a specific state"""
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
            
            # Get pending records for the state
            pending_records = self.get_pending_changes(state_name)
            if pending_records is None:
                pending_records = []
            
            sync_summary['total_records'] = len(pending_records)
            
            if not pending_records:
                sync_summary['success'] = True
                return sync_summary
            
            # Validate records before sync
            validation_result = self.validate_sync_data(pending_records)
            
            if not validation_result['can_sync']:
                sync_summary['success'] = False
                sync_summary['errors'] = validation_result['validation_errors']
                return sync_summary
            
            # Sync each record
            for record in pending_records:
                sync_result = self.sync_record_to_master(record)
                
                if sync_result['success']:
                    # Mark as synced in analyst DB
                    self.db.execute_query(
                        "UPDATE mlos SET sync_status = 'synced' WHERE id = %s",
                        (record['id'],),
                        db_type='analyst',
                        fetch=False
                    )
                    sync_summary['synced_records'] += 1
                else:
                    sync_summary['failed_records'] += 1
                    sync_summary['errors'].append({
                        'record_id': record['id'],
                        'settlement_name': record['settlement_name'],
                        'error': sync_result['message']
                    })
            
            # Update sync configuration
            self.update_sync_config(state_name, user_id)
            
            sync_summary['success'] = sync_summary['failed_records'] == 0
            
            return sync_summary
            
        except Exception as e:
            logger.error(f"Error syncing state data: {e}")
            return {
                'state_name': state_name,
                'success': False,
                'errors': [f'Sync failed: {str(e)}']
            }
    
    def sync_all_states(self, user_id: int) -> Dict:
        """Sync all pending changes across all states"""
        try:
            # Get all states with pending changes
            states_query = """
            SELECT DISTINCT state_name 
            FROM mlos 
            WHERE sync_status = 'pending' AND is_active = TRUE
            """
            states_result = self.db.execute_query(states_query, db_type='analyst')
            
            if not states_result or states_result is None:
                return {'success': True, 'message': 'No pending changes to sync'}
            
            overall_summary = {
                'success': True,
                'total_states': len(states_result),
                'synced_states': 0,
                'failed_states': 0,
                'state_results': [],
                'sync_time': datetime.now()
            }
            
            # Sync each state
            for state_row in states_result:
                state_name = state_row['state_name']
                state_result = self.sync_state_data(state_name, user_id)
                
                overall_summary['state_results'].append(state_result)
                
                if state_result['success']:
                    overall_summary['synced_states'] += 1
                else:
                    overall_summary['failed_states'] += 1
            
            overall_summary['success'] = overall_summary['failed_states'] == 0
            
            return overall_summary
            
        except Exception as e:
            logger.error(f"Error syncing all states: {e}")
            return {'success': False, 'error': f'Global sync failed: {str(e)}'}
    
    def update_sync_config(self, state_name: str, user_id: int):
        """Update sync configuration after successful sync"""
        try:
            upsert_query = """
            INSERT INTO sync_config (state_name, last_sync_time, updated_at)
            VALUES (%s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (state_name)
            DO UPDATE SET 
                last_sync_time = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            """
            
            self.db.execute_query(upsert_query, (state_name,), db_type='analyst', fetch=False)
            
        except Exception as e:
            logger.error(f"Error updating sync config: {e}")
    
    def get_sync_status_summary(self) -> Dict:
        """Get overall sync status summary"""
        try:
            query = """
            SELECT 
                state_name,
                COUNT(*) as total_records,
                COUNT(CASE WHEN sync_status = 'pending' THEN 1 END) as pending_records,
                COUNT(CASE WHEN sync_status = 'synced' THEN 1 END) as synced_records,
                MAX(updated_at) as last_update
            FROM mlos
            WHERE is_active = TRUE
            GROUP BY state_name
            ORDER BY state_name
            """
            
            state_status = self.db.execute_query(query, db_type='analyst')
            
            # Get sync config info
            config_query = """
            SELECT state_name, last_sync_time, auto_sync_enabled
            FROM sync_config
            """
            sync_configs = self.db.execute_query(config_query, db_type='analyst')
            
            # Combine results
            sync_config_dict = {
                config['state_name']: config for config in (sync_configs or [])
            }
            
            summary = []
            for state in (state_status or []):
                state_name = state['state_name']
                config = sync_config_dict.get(state_name, {})
                
                summary.append({
                    'state_name': state_name,
                    'total_records': state['total_records'],
                    'pending_records': state['pending_records'],
                    'synced_records': state['synced_records'],
                    'last_update': state['last_update'],
                    'last_sync_time': config.get('last_sync_time'),
                    'auto_sync_enabled': config.get('auto_sync_enabled', False),
                    'sync_needed': state['pending_records'] > 0
                })
            
            return {
                'states': summary,
                'total_pending': sum(s['pending_records'] for s in summary),
                'total_records': sum(s['total_records'] for s in summary)
            }
            
        except Exception as e:
            logger.error(f"Error getting sync status: {e}")
            return {'states': [], 'total_pending': 0, 'total_records': 0}
