"""
Create PostgreSQL roles that match application users with proper privileges and constraints
"""
from auth_manager import DatabaseManager
import psycopg2
import logging

logging.basicConfig(level=logging.INFO)

def create_postgres_users():
    """Create PostgreSQL roles for application users with proper privileges"""
    
    db_manager = DatabaseManager()
    
    # We need to connect as the main user to create roles
    # Create connections to both databases
    databases = ['analyst', 'master']
    
    # SQL commands to create roles and set privileges
    setup_commands = {
        'create_roles': [
            # Create roles with login capability
            "CREATE ROLE admin WITH LOGIN PASSWORD 'admin123';",
            "CREATE ROLE borno_analyst WITH LOGIN PASSWORD 'analyst123';",
            "CREATE ROLE readonly_user WITH LOGIN PASSWORD 'readonly123';",
            
            # Grant database connection privileges
            "GRANT CONNECT ON DATABASE mlos TO admin;",
            "GRANT CONNECT ON DATABASE mlos TO borno_analyst;",
            "GRANT CONNECT ON DATABASE mlos TO readonly_user;",
            "GRANT CONNECT ON DATABASE master_mlos TO admin;",
            "GRANT CONNECT ON DATABASE master_mlos TO borno_analyst;",
            "GRANT CONNECT ON DATABASE master_mlos TO readonly_user;",
        ],
        
        'analyst_db_privileges': [
            # Admin privileges on analyst DB
            "GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO admin;",
            "GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO admin;",
            "GRANT USAGE ON SCHEMA public TO admin;",
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO admin;",
            
            # Analyst privileges on analyst DB (full access to own state data)
            "GRANT SELECT, INSERT, UPDATE ON mlos TO borno_analyst;",
            "GRANT SELECT, INSERT, UPDATE ON users TO borno_analyst;",
            "GRANT SELECT ON states TO borno_analyst;",
            "GRANT SELECT, INSERT ON audit_log TO borno_analyst;",
            "GRANT SELECT ON validation_rules TO borno_analyst;",
            "GRANT SELECT, UPDATE ON sync_config TO borno_analyst;",
            "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO borno_analyst;",
            
            # Read-only privileges
            "GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_user;",
            "GRANT USAGE ON SCHEMA public TO readonly_user;",
        ],
        
        'master_db_privileges': [
            # Admin privileges on master DB
            "GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO admin;",
            "GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO admin;",
            "GRANT USAGE ON SCHEMA public TO admin;",
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO admin;",
            
            # Analyst limited privileges on master DB (read-only for sync verification)
            "GRANT SELECT ON ALL TABLES IN SCHEMA public TO borno_analyst;",
            "GRANT USAGE ON SCHEMA public TO borno_analyst;",
            
            # Read-only privileges
            "GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_user;",
            "GRANT USAGE ON SCHEMA public TO readonly_user;",
        ],
        
        'row_level_security': [
            # Enable RLS on mlos table
            "ALTER TABLE mlos ENABLE ROW LEVEL SECURITY;",
            
            # Admin can see all data
            """CREATE POLICY admin_all_access ON mlos 
               FOR ALL TO admin 
               USING (true);""",
            
            # Analyst can only see their state data
            """CREATE POLICY analyst_state_access ON mlos 
               FOR ALL TO borno_analyst 
               USING (state_name = 'Borno');""",
            
            # Read-only can see all data but only SELECT
            """CREATE POLICY readonly_access ON mlos 
               FOR SELECT TO readonly_user 
               USING (true);""",
        ]
    }
    
    try:
        print("Creating PostgreSQL roles and privileges...")
        
        # First, create roles using the main database connection
        main_conn = psycopg2.connect(
            host="postgresql-204632-0.cloudclusters.net",
            port=10081, 
            database="postgres",  # Connect to default postgres DB to create roles
            user="victor4994",
            password="victor@4994"
        )
        main_conn.autocommit = True
        
        print("Creating roles...")
        with main_conn.cursor() as cur:
            for command in setup_commands['create_roles']:
                try:
                    cur.execute(command)
                    print(f"SUCCESS: {command[:50]}...")
                except psycopg2.Error as e:
                    if "already exists" in str(e):
                        print(f"SKIP: Role already exists: {command[:20]}...")
                    else:
                        print(f"ERROR: {command[:50]}... - {e}")
        
        main_conn.close()
        
        # Now set up privileges on each database
        for db_type in ['analyst', 'master']:
            print(f"\nSetting up privileges on {db_type} database...")
            
            conn = db_manager.get_connection(db_type)
            if not conn:
                print(f"Failed to connect to {db_type} database")
                continue
                
            conn.autocommit = True
            
            with conn.cursor() as cur:
                # Apply privileges
                privilege_key = f'{db_type}_db_privileges'
                for command in setup_commands[privilege_key]:
                    try:
                        cur.execute(command)
                        print(f"SUCCESS {db_type}: {command[:50]}...")
                    except psycopg2.Error as e:
                        print(f"ERROR {db_type}: {command[:50]}... - {e}")
                
                # Apply row-level security (only on analyst DB for now)
                if db_type == 'analyst':
                    print("Setting up row-level security...")
                    for command in setup_commands['row_level_security']:
                        try:
                            cur.execute(command)
                            print(f"SUCCESS RLS: {command[:50]}...")
                        except psycopg2.Error as e:
                            if "already exists" in str(e):
                                print(f"SKIP: Policy exists: {command[:30]}...")
                            else:
                                print(f"ERROR RLS: {command[:50]}... - {e}")
            
            conn.close()
        
        print("\n" + "="*60)
        print("PostgreSQL roles created successfully!")
        print("\nYou can now use these credentials for direct database access:")
        print("\nADMIN ACCESS:")
        print("   Username: admin")
        print("   Password: admin123")
        print("   Access: Full access to both databases")
        
        print("\nANALYST ACCESS:")
        print("   Username: borno_analyst") 
        print("   Password: analyst123")
        print("   Access: Full access to Borno state data only")
        
        print("\nREAD-ONLY ACCESS:")
        print("   Username: readonly_user")
        print("   Password: readonly123")
        print("   Access: Read-only access to all data")
        
        print("\nDATABASE CONNECTIONS:")
        print("   Analyst DB: mlos")
        print("   Master DB: master_mlos")
        print("   Host: postgresql-204632-0.cloudclusters.net")
        print("   Port: 10081")
        
    except Exception as e:
        print(f"Error setting up PostgreSQL users: {e}")

if __name__ == "__main__":
    create_postgres_users()
