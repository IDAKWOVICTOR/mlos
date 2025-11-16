"""
Create Yobe analyst user for testing row-level security
"""
from auth_manager import DatabaseManager, AuthManager
import psycopg2
import logging

logging.basicConfig(level=logging.INFO)

def create_yobe_analyst():
    """Create Yobe analyst for both PostgreSQL and application"""
    
    db_manager = DatabaseManager()
    auth_manager = AuthManager(db_manager)
    
    try:
        print("Creating Yobe analyst credentials...")
        
        # Step 1: Create PostgreSQL role
        print("\n1. Creating PostgreSQL role...")
        main_conn = psycopg2.connect(
            host="postgresql-204632-0.cloudclusters.net",
            port=10081, 
            database="postgres",
            user="victor4994",
            password="victor@4994"
        )
        main_conn.autocommit = True
        
        with main_conn.cursor() as cur:
            # Create role
            try:
                cur.execute("CREATE ROLE yobe_analyst WITH LOGIN PASSWORD 'yobe123';")
                print("SUCCESS: Created yobe_analyst PostgreSQL role")
            except psycopg2.Error as e:
                if "already exists" in str(e):
                    print("SKIP: Role already exists")
                else:
                    print(f"ERROR: {e}")
            
            # Grant database connections
            cur.execute("GRANT CONNECT ON DATABASE mlos TO yobe_analyst;")
            cur.execute("GRANT CONNECT ON DATABASE master_mlos TO yobe_analyst;")
            print("SUCCESS: Granted database connections")
        
        main_conn.close()
        
        # Step 2: Grant privileges on both databases
        print("\n2. Setting up database privileges...")
        
        for db_type in ['analyst', 'master']:
            conn = db_manager.get_connection(db_type)
            if not conn:
                print(f"Failed to connect to {db_type} database")
                continue
                
            conn.autocommit = True
            
            with conn.cursor() as cur:
                if db_type == 'analyst':
                    # Full analyst privileges on analyst DB
                    privileges = [
                        "GRANT SELECT, INSERT, UPDATE ON mlos TO yobe_analyst;",
                        "GRANT SELECT, INSERT, UPDATE ON users TO yobe_analyst;",
                        "GRANT SELECT ON states TO yobe_analyst;",
                        "GRANT SELECT, INSERT ON audit_log TO yobe_analyst;",
                        "GRANT SELECT ON validation_rules TO yobe_analyst;",
                        "GRANT SELECT, UPDATE ON sync_config TO yobe_analyst;",
                        "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO yobe_analyst;"
                    ]
                else:
                    # Read-only on master DB
                    privileges = [
                        "GRANT SELECT ON ALL TABLES IN SCHEMA public TO yobe_analyst;",
                        "GRANT USAGE ON SCHEMA public TO yobe_analyst;"
                    ]
                
                for privilege in privileges:
                    try:
                        cur.execute(privilege)
                        print(f"SUCCESS {db_type}: {privilege[:40]}...")
                    except psycopg2.Error as e:
                        print(f"ERROR {db_type}: {privilege[:40]}... - {e}")
            
            conn.close()
        
        # Step 3: Create Row-Level Security policy for Yobe
        print("\n3. Creating RLS policy for Yobe...")
        analyst_conn = db_manager.get_connection('analyst')
        if analyst_conn:
            analyst_conn.autocommit = True
            with analyst_conn.cursor() as cur:
                try:
                    rls_policy = """
                    CREATE POLICY yobe_analyst_access ON mlos 
                    FOR ALL TO yobe_analyst 
                    USING (state_name = 'Yobe');
                    """
                    cur.execute(rls_policy)
                    print("SUCCESS: Created Yobe RLS policy")
                except psycopg2.Error as e:
                    if "already exists" in str(e):
                        print("SKIP: RLS policy already exists")
                    else:
                        print(f"ERROR RLS: {e}")
            analyst_conn.close()
        
        # Step 4: Create application user
        print("\n4. Creating application user...")
        
        # First, ensure Yobe state exists
        analyst_conn = db_manager.get_connection('analyst')
        if analyst_conn:
            with analyst_conn.cursor() as cur:
                try:
                    cur.execute("INSERT INTO states (state_name, state_code) VALUES ('Yobe', 'YO') ON CONFLICT (state_name) DO NOTHING;")
                    cur.execute("SELECT id FROM states WHERE state_name = 'Yobe';")
                    yobe_state_id = cur.fetchone()[0]
                    analyst_conn.commit()
                    print(f"SUCCESS: Yobe state ID: {yobe_state_id}")
                except Exception as e:
                    print(f"ERROR creating state: {e}")
                    yobe_state_id = None
            analyst_conn.close()
        
        # Create the application user
        if yobe_state_id:
            try:
                success = auth_manager.create_user(
                    username="yobe_analyst",
                    email="yobe@analyst.com", 
                    password="yobe123",
                    role="analyst",
                    state_id=yobe_state_id
                )
                if success:
                    print("SUCCESS: Created application user for yobe_analyst")
                else:
                    print("ERROR: Failed to create application user")
            except Exception as e:
                print(f"ERROR creating app user: {e}")
        
        print("\n" + "="*50)
        print("Yobe analyst created successfully!")
        print("\nYOBE ANALYST CREDENTIALS:")
        print("   Username: yobe_analyst")
        print("   Password: yobe123")
        print("   Access: Full access to Yobe state data only")
        print("\nTEST INSTRUCTIONS:")
        print("1. Use yobe_analyst credentials in:")
        print("   - Streamlit app (should only see Yobe data)")
        print("   - PostgreSQL client (should only see Yobe records)")
        print("2. Try querying: SELECT * FROM mlos;") 
        print("   (Should only return Yobe state records)")
        
    except Exception as e:
        print(f"Error creating Yobe analyst: {e}")

def add_sample_yobe_data():
    """Add a few sample Yobe records for testing"""
    
    db_manager = DatabaseManager()
    conn = db_manager.get_connection('analyst')
    
    if not conn:
        print("Failed to connect to analyst database")
        return
    
    try:
        with conn.cursor() as cur:
            # Add sample Yobe data
            sample_data = [
                ("Damaturu", "Yobe", "Damaturu", "Central", 11.7167, 11.9667, 15000, "Urban", "Accessible"),
                ("Gashua", "Yobe", "Bade", "Gashua", 12.8667, 11.0500, 8000, "Urban", "Partially Accessible"),
                ("Potiskum", "Yobe", "Potiskum", "Central", 11.7167, 11.1500, 12000, "Urban", "Accessible"),
                ("Nguru", "Yobe", "Nguru", "Central", 12.8833, 10.4500, 6000, "Rural", "Poor Access"),
                ("Geidam", "Yobe", "Geidam", "Central", 13.0333, 11.9167, 4500, "Rural", "Inaccessible")
            ]
            
            upsert_query = """
            INSERT INTO mlos (
                settlement_name, state_name, lga_name, ward_name,
                longitude, latitude, population, settlement_type,
                accessibility, data_source, collection_date, created_by, updated_by
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Test Data', CURRENT_DATE, 1, 1
            )
            ON CONFLICT (settlement_name, state_name, COALESCE(longitude, 0), COALESCE(latitude, 0))
            WHERE is_active = TRUE
            DO UPDATE SET
                population = EXCLUDED.population,
                updated_at = CURRENT_TIMESTAMP
            """
            
            for data in sample_data:
                cur.execute(upsert_query, data)
            
            conn.commit()
            print(f"SUCCESS: Added {len(sample_data)} sample Yobe records")
    
    except Exception as e:
        print(f"Error adding sample data: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    create_yobe_analyst()
    print("\n" + "="*50)
    print("Adding sample Yobe data for testing...")
    add_sample_yobe_data()
