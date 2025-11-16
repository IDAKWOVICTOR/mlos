"""
Authentication and Database Management Module for MDGSS
"""
import hashlib
import secrets
import psycopg2
import psycopg2.extras
from typing import Optional, Dict, List, Tuple
import streamlit as st
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    """Handles database connections and operations"""
    
    def __init__(self):
        import os
        
        # Use environment variables for production deployment
        db_host = os.getenv('DB_HOST', 'postgresql-204632-0.cloudclusters.net')
        db_port = int(os.getenv('DB_PORT', '10081'))
        db_user = os.getenv('DB_USER', 'victor4994')
        db_password = os.getenv('DB_PASSWORD', 'victor@4994')
        
        self.master_db_config = {
            'host': db_host,
            'port': db_port,
            'database': os.getenv('MASTER_DB_NAME', 'master_mlos'),
            'user': db_user,
            'password': db_password
        }
        
        self.analyst_db_config = {
            'host': db_host,
            'port': db_port,
            'database': os.getenv('ANALYST_DB_NAME', 'mlos'),
            'user': db_user,
            'password': db_password
        }
    
    def get_connection(self, db_type: str = 'analyst'):
        """Get database connection"""
        try:
            config = self.master_db_config if db_type == 'master' else self.analyst_db_config
            conn = psycopg2.connect(**config)
            return conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            return None
    
    def execute_query(self, query: str, params: tuple = None, db_type: str = 'analyst', fetch: bool = True):
        """Execute SQL query"""
        conn = self.get_connection(db_type)
        if not conn:
            return None
        
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, params)
                if fetch:
                    result = cur.fetchall()
                else:
                    result = cur.rowcount
                conn.commit()
                return result
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            conn.rollback()
            return None
        finally:
            conn.close()

class AuthManager:
    """Handles user authentication and authorization"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def hash_password(self, password: str) -> str:
        """Hash password using SHA-256 with salt"""
        salt = secrets.token_hex(16)
        password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
        return f"{salt}:{password_hash}"
    
    def verify_password(self, password: str, stored_hash: str) -> bool:
        """Verify password against stored hash"""
        try:
            salt, hash_part = stored_hash.split(':')
            password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
            return password_hash == hash_part
        except:
            return False
    
    def create_user(self, username: str, email: str, password: str, 
                   role: str, state_name: str = None) -> bool:
        """Create new user"""
        try:
            password_hash = self.hash_password(password)
            
            # Get state_id if state_name provided
            state_id = None
            if state_name:
                state_result = self.db.execute_query(
                    "SELECT id FROM states WHERE state_name = %s", 
                    (state_name,)
                )
                if state_result:
                    state_id = state_result[0]['id']
            
            query = """
            INSERT INTO users (username, email, password_hash, role, state_id)
            VALUES (%s, %s, %s, %s, %s)
            """
            result = self.db.execute_query(
                query, 
                (username, email, password_hash, role, state_id),
                fetch=False
            )
            return result is not None
        except Exception as e:
            logger.error(f"User creation error: {e}")
            return False
    
    def authenticate_user(self, username: str, password: str) -> Optional[Dict]:
        """Authenticate user and return user info"""
        try:
            query = """
            SELECT u.*, s.state_name 
            FROM users u 
            LEFT JOIN states s ON u.state_id = s.id 
            WHERE u.username = %s AND u.is_active = TRUE
            """
            result = self.db.execute_query(query, (username,))
            
            if result and len(result) > 0:
                user = result[0]
                if self.verify_password(password, user['password_hash']):
                    # Update last login
                    self.db.execute_query(
                        "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = %s",
                        (user['id'],),
                        fetch=False
                    )
                    return {
                        'id': user['id'],
                        'username': user['username'],
                        'email': user['email'],
                        'role': user['role'],
                        'state_name': user['state_name'],
                        'state_id': user['state_id']
                    }
            return None
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return None
    
    def get_user_permissions(self, user_id: int) -> Dict:
        """Get user permissions based on role"""
        try:
            query = "SELECT role, state_id FROM users WHERE id = %s"
            result = self.db.execute_query(query, (user_id,))
            
            if result:
                user = result[0]
                permissions = {
                    'can_view_master': user['role'] == 'master_admin',
                    'can_sync_data': user['role'] == 'master_admin',
                    'can_edit_data': user['role'] in ['analyst', 'master_admin'],
                    'can_view_all_states': user['role'] == 'master_admin',
                    'assigned_state_id': user['state_id']
                }
                return permissions
            return {}
        except Exception as e:
            logger.error(f"Permission check error: {e}")
            return {}

class DataValidator:
    """Validates MLoS data against business rules"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def get_validation_rules(self) -> List[Dict]:
        """Get all validation rules from database"""
        query = "SELECT * FROM validation_rules WHERE is_active = TRUE"
        return self.db.execute_query(query) or []
    
    def validate_record(self, record: Dict) -> List[str]:
        """Validate a single record and return list of errors"""
        errors = []
        rules = self.get_validation_rules()
        
        for rule in rules:
            if rule['table_name'] == 'mlos':
                column_value = record.get(rule['column_name'])
                
                if rule['rule_type'] == 'not_null':
                    if column_value is None or column_value == '':
                        errors.append(rule['error_message'])
                
                elif rule['rule_type'] == 'range':
                    if column_value is not None:
                        try:
                            min_val, max_val = map(float, rule['rule_value'].split(','))
                            if not (min_val <= float(column_value) <= max_val):
                                errors.append(rule['error_message'])
                        except (ValueError, TypeError):
                            errors.append(f"Invalid {rule['column_name']} format")
                
                elif rule['rule_type'] == 'positive':
                    if column_value is not None:
                        try:
                            if float(column_value) <= 0:
                                errors.append(rule['error_message'])
                        except (ValueError, TypeError):
                            errors.append(f"Invalid {rule['column_name']} format")
        
        return errors
    
    def validate_batch(self, records: List[Dict]) -> Dict:
        """Validate multiple records"""
        validation_results = {
            'total_records': len(records),
            'valid_records': 0,
            'invalid_records': 0,
            'errors': []
        }
        
        for i, record in enumerate(records):
            errors = self.validate_record(record)
            if errors:
                validation_results['invalid_records'] += 1
                validation_results['errors'].append({
                    'record_index': i,
                    'settlement_name': record.get('settlement_name', 'Unknown'),
                    'errors': errors
                })
            else:
                validation_results['valid_records'] += 1
        
        return validation_results

# Streamlit authentication decorator
def require_auth(roles: List[str] = None):
    """Decorator to require authentication for Streamlit pages"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            if 'authenticated' not in st.session_state or not st.session_state.authenticated:
                st.error("Please log in to access this page")
                return None
            
            if roles and st.session_state.user_info['role'] not in roles:
                st.error("You don't have permission to access this page")
                return None
            
            return func(*args, **kwargs)
        return wrapper
    return decorator

def init_session_state():
    """Initialize Streamlit session state"""
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user_info' not in st.session_state:
        st.session_state.user_info = None
    if 'db_manager' not in st.session_state:
        st.session_state.db_manager = DatabaseManager()
    if 'auth_manager' not in st.session_state:
        st.session_state.auth_manager = AuthManager(st.session_state.db_manager)
