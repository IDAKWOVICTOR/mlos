"""
MLoS Data Governance & Synchronization System (MDGSS)
Main Streamlit Application
"""
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from auth_manager import AuthManager, DatabaseManager, init_session_state, require_auth
from sync_manager import SyncManager
from bulk_sync_manager import BulkSyncManager
import json

# Page configuration
st.set_page_config(
    page_title="MDGSS - MLoS Data Governance System",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
try:
    init_session_state()
except Exception as e:
    st.error("⚠️ **Database Connection Error**")
    st.error("This application requires database connectivity. Please check your connection settings.")
    st.info("If deploying to Streamlit Cloud, ensure database environment variables are configured.")
    st.stop()

def login_page():
    """Login page for authentication"""
    st.title("🗺️ MLoS Data Governance & Synchronization System")
    
    # Platform Overview Section
    st.markdown("---")
    
    # Hero section
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("""
        ### 📊 Master List of Settlements (MLoS) Data Management Platform
        
        **A comprehensive data governance and synchronization system for immunization campaign management across Nigeria.**
        
        This platform enables seamless collaboration between field analysts and master database administrators, 
        ensuring data integrity and real-time synchronization of settlement-level information for effective 
        immunization planning and execution.
        """)
        
    with col2:
        st.info("""
        **Quick Stats**
        - Multi-state coverage
        - Real-time sync
        - Role-based access
        - Audit trails
        - Data validation
        """)
    
    # Key Features
    st.subheader("🚀 Key Features")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        **🔐 Role-Based Access**
        - State-level data isolation
        - Analyst workspace
        - Master admin controls
        - Secure authentication
        """)
    
    with col2:
        st.markdown("""
        **⚡ Real-Time Sync**
        - Bulk data synchronization
        - Conflict resolution
        - Version tracking
        - Audit logging
        """)
    
    with col3:
        st.markdown("""
        **📈 Data Quality**
        - Validation rules
        - Quality reports
        - Data completeness
        - Error tracking
        """)
    
    st.markdown("---")
    st.subheader("🔑 System Access")
    
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")
        
        if submitted:
            user_info = st.session_state.auth_manager.authenticate_user(username, password)
            if user_info:
                st.session_state.authenticated = True
                st.session_state.user_info = user_info
                st.success(f"Welcome, {user_info['username']}!")
                st.rerun()
            else:
                st.error("Invalid username or password")
    
    # Demo credentials info
    with st.expander("Demo Credentials"):
        st.info("""
        **Master DB Admin:**
        - Username: admin
        - Password: admin123
        
        **Analyst (Borno State):**
        - Username: borno_analyst
        - Password: analyst123
        
        **Analyst (Yobe State):**
        - Username: yobe_analyst
        - Password: yobe123
        """)
    
    # System Architecture - moved to bottom
    st.markdown("---")
    st.subheader("🏗️ System Architecture")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **📊 Analyst Database**
        - Field data collection
        - State-specific access
        - Real-time editing
        - Draft submissions
        """)
    
    with col2:
        st.markdown("""
        **🏛️ Master Database** 
        - Validated final data
        - Cross-state integration
        - Historical records
        - Official reporting
        """)

def logout():
    """Logout function"""
    st.session_state.authenticated = False
    st.session_state.user_info = None
    st.rerun()

def analyst_dashboard():
    """Dashboard for analysts"""
    st.title("📊 Analyst Dashboard")
    
    user_info = st.session_state.user_info
    state_name = user_info.get('state_name', 'Unknown')
    
    st.subheader(f"State: {state_name}")
    
    # Get data summary for user's state
    db = st.session_state.db_manager
    
    # Data summary query
    summary_query = """
    SELECT * FROM v_data_quality_summary 
    WHERE state_name = %s
    """
    summary_data = db.execute_query(summary_query, (state_name,))
    
    if summary_data:
        summary = summary_data[0]
        
        # Metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Records", summary['total_records'])
        
        with col2:
            st.metric("Validated Records", summary['validated_records'])
        
        with col3:
            st.metric("Pending Records", summary['pending_records'])
        
        with col4:
            st.metric("Synced Records", summary['synced_records'])
        
        # Data quality chart
        st.subheader("Data Quality Overview")
        
        # Create two charts: Validation Status and Sync Status
        col1, col2 = st.columns(2)
        
        with col1:
            # Validation Status Chart
            validation_data = {
                'Status': ['Validated', 'Pending Validation'],
                'Count': [summary.get('validated_records', 0), summary.get('pending_records', 0)]
            }
            
            # Filter out zero values
            validation_filtered = {
                'Status': [s for s, c in zip(validation_data['Status'], validation_data['Count']) if c > 0],
                'Count': [c for c in validation_data['Count'] if c > 0]
            }
            
            if validation_filtered['Count']:
                fig_validation = px.pie(
                    values=validation_filtered['Count'],
                    names=validation_filtered['Status'],
                    title="Validation Status"
                )
                st.plotly_chart(fig_validation, use_container_width=True)
            else:
                st.info("No validation data available")
        
        with col2:
            # Sync Status Chart
            pending_sync = summary.get('total_records', 0) - summary.get('synced_records', 0)
            synced_count = summary.get('synced_records', 0)
            
            sync_data = {
                'Status': ['Pending Sync', 'Synced'],
                'Count': [pending_sync, synced_count]
            }
            
            # Filter out zero values
            sync_filtered = {
                'Status': [s for s, c in zip(sync_data['Status'], sync_data['Count']) if c > 0],
                'Count': [c for c in sync_data['Count'] if c > 0]
            }
            
            if sync_filtered['Count']:
                fig_sync = px.pie(
                    values=sync_filtered['Count'],
                    names=sync_filtered['Status'],
                    title="Sync Status",
                    color_discrete_map={
                        'Pending Sync': '#ff7f0e',
                        'Synced': '#2ca02c'
                    }
                )
                st.plotly_chart(fig_sync, use_container_width=True)
            else:
                st.info("No sync data available")
        
        # Recent changes
        st.subheader("Recent Changes")
        
        recent_changes_query = """
        SELECT settlement_name, operation, timestamp, sync_status
        FROM audit_log 
        WHERE state_name = %s 
        ORDER BY timestamp DESC 
        LIMIT 10
        """
        recent_changes = db.execute_query(recent_changes_query, (state_name,))
        
        if recent_changes:
            changes_df = pd.DataFrame(recent_changes)
            st.table(changes_df)
        else:
            st.info("No recent changes found")
        
        # Current issues
        st.subheader("Current Data Issues")
        
        issues = []
        
        if summary['missing_coordinates'] > 0:
            issues.append(f"🚨 {summary['missing_coordinates']} records missing coordinates")
        
        if summary['missing_names'] > 0:
            issues.append(f"⚠️ {summary['missing_names']} records missing settlement names")
        
        if summary['pending_sync_records'] > 0:
            issues.append(f"🔄 {summary['pending_sync_records']} records pending sync to master")
        
        if issues:
            for issue in issues:
                st.warning(issue)
        else:
            st.success("✅ No data quality issues found!")
        
        # Last update info
        if summary['last_update']:
            st.info(f"Last updated: {summary['last_update']}")
    
    else:
        st.warning(f"No data found for state: {state_name}")
    
    # Data editing section
    st.subheader("Quick Data Entry")
    
    with st.form("data_entry_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            settlement_name = st.text_input("Settlement Name")
            lga_name = st.text_input("LGA Name")
            ward_name = st.text_input("Ward Name")
            population = st.number_input("Population", min_value=0)
        
        with col2:
            longitude = st.number_input("Longitude", format="%.6f")
            latitude = st.number_input("Latitude", format="%.6f")
            settlement_type = st.selectbox("Settlement Type", 
                                         ["Urban", "Rural", "Semi-Urban", "Hamlet"])
            accessibility = st.selectbox("Accessibility", 
                                       ["Good", "Fair", "Poor", "Inaccessible"])
        
        submitted = st.form_submit_button("Add Settlement")
        
        if submitted and settlement_name:
            # Insert new record
            insert_query = """
            INSERT INTO mlos (
                settlement_name, state_name, lga_name, ward_name, longitude, latitude,
                population, settlement_type, accessibility, data_source, collection_date,
                created_by, updated_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            result = db.execute_query(
                insert_query,
                (settlement_name, state_name, lga_name, ward_name, longitude, latitude,
                 population, settlement_type, accessibility, "Manual Entry", 
                 datetime.now().date(), user_info['id'], user_info['id']),
                fetch=False
            )
            
            if result is not None:
                st.success("Settlement added successfully!")
                st.rerun()
            else:
                st.error("Failed to add settlement")

def master_db_dashboard():
    """Dashboard for Master DB administrators"""
    st.title("🎛️ Master Database Dashboard")
    
    db = st.session_state.db_manager
    sync_manager = SyncManager(db)
    
    # Get sync status summary
    sync_status = sync_manager.get_sync_status_summary()
    
    # Overall metrics
    st.subheader("System Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Records", sync_status['total_records'])
    
    with col2:
        st.metric("Pending Sync", sync_status['total_pending'])
    
    with col3:
        total_states = len(sync_status['states'])
        st.metric("Total States", total_states)
    
    with col4:
        states_needing_sync = sum(1 for s in sync_status['states'] if s['sync_needed'])
        st.metric("States Needing Sync", states_needing_sync)
    
    # State-by-state status
    st.subheader("State Synchronization Status")
    
    if sync_status['states']:
        states_df = pd.DataFrame(sync_status['states'])
        
        # Add status indicators
        states_df['Status'] = states_df.apply(
            lambda row: '🔄 Sync Needed' if row['sync_needed'] else '✅ Up to Date', axis=1
        )
        
        # Display table
        st.table(
            states_df[['state_name', 'total_records', 'pending_records', 'synced_records', 
                      'last_update', 'last_sync_time', 'Status']]
        )
        
        # Sync actions
        st.subheader("Synchronization Actions")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Individual state sync
            state_to_sync = st.selectbox(
                "Select State to Sync",
                options=[s['state_name'] for s in sync_status['states'] if s['sync_needed']]
            )
            
            if st.button("Sync Selected State", type="primary"):
                if state_to_sync:
                    with st.spinner(f"Syncing {state_to_sync} (optimized bulk sync)..."):
                        # Use bulk sync for much faster performance
                        bulk_sync_manager = BulkSyncManager(db)
                        result = bulk_sync_manager.bulk_sync_state_data(
                            state_to_sync, 
                            st.session_state.user_info['id']
                        )
                        
                        if result['success']:
                            st.success(f"✅ Successfully synced {result['synced_records']} records from {state_to_sync}")
                        else:
                            st.error(f"❌ Sync failed for {state_to_sync}")
                            for error in result.get('errors', []):
                                st.error(f"Error: {error}")
                    
                    st.rerun()
        
        with col2:
            # Sync all states
            if st.button("Sync All States", type="secondary"):
                with st.spinner("Syncing all states (optimized bulk sync)..."):
                    # Use bulk sync for all states with pending changes
                    bulk_sync_manager = BulkSyncManager(db)
                    
                    # Get states with pending changes
                    states_to_sync = [s['state_name'] for s in sync_status['states'] if s['sync_needed']]
                    all_results = []
                    
                    for state in states_to_sync:
                        state_result = bulk_sync_manager.bulk_sync_state_data(state, st.session_state.user_info['id'])
                        all_results.append(state_result)
                    
                    # Aggregate results
                    total_synced = sum(r['synced_records'] for r in all_results)
                    successful_states = sum(1 for r in all_results if r['success'])
                    
                    result = {
                        'success': successful_states == len(states_to_sync),
                        'synced_states': successful_states,
                        'state_results': all_results,
                        'total_synced': total_synced
                    }
                    
                    if result['success']:
                        st.success(f"✅ Successfully synced {result['synced_states']} states")
                    else:
                        st.error(f"❌ Sync completed with errors")
                    
                    # Show detailed results
                    for state_result in result.get('state_results', []):
                        if state_result['success']:
                            st.info(f"{state_result['state_name']}: {state_result['synced_records']} records synced")
                        else:
                            st.error(f"{state_result['state_name']}: Sync failed")
                
                st.rerun()
        
        # Sync visualization
        st.subheader("Sync Status Visualization")
        
        fig_sync = px.bar(
            states_df,
            x='state_name',
            y=['synced_records', 'pending_records'],
            title="Records by Sync Status",
            barmode='stack'
        )
        st.plotly_chart(fig_sync, use_container_width=True)
    
    else:
        st.warning("No state data available")

def reports_page():
    """Generate and download reports"""
    st.title("📋 Reports & Downloads")
    
    db = st.session_state.db_manager
    
    # Report generation
    st.subheader("Generate Reports")
    
    col1, col2 = st.columns(2)
    
    with col1:
        report_type = st.selectbox(
            "Report Type",
            ["Data Quality Summary", "Sync Status Report", "Audit Log", "Complete Dataset"]
        )
    
    with col2:
        date_range = st.date_input(
            "Date Range",
            value=[datetime.now().date() - timedelta(days=30), datetime.now().date()],
            max_value=datetime.now().date()
        )
    
    if st.button("Generate Report"):
        if report_type == "Data Quality Summary":
            query = "SELECT * FROM v_data_quality_summary ORDER BY state_name"
            data = db.execute_query(query)
            
            if data:
                df = pd.DataFrame(data)
                st.table(df)
                
                # Download button
                csv = df.to_csv(index=False)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"data_quality_report_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
        
        elif report_type == "Sync Status Report":
            sync_manager = SyncManager(db)
            sync_status = sync_manager.get_sync_status_summary()
            
            if sync_status['states']:
                df = pd.DataFrame(sync_status['states'])
                st.table(df)
                
                csv = df.to_csv(index=False)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"sync_status_report_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
        
        elif report_type == "Audit Log":
            start_date, end_date = date_range if len(date_range) == 2 else (date_range[0], date_range[0])
            
            query = """
            SELECT * FROM audit_log 
            WHERE timestamp BETWEEN %s AND %s 
            ORDER BY timestamp DESC
            """
            
            data = db.execute_query(query, (start_date, end_date))
            
            if data:
                df = pd.DataFrame(data)
                st.table(df)
                
                csv = df.to_csv(index=False)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"audit_log_{start_date}_{end_date}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No audit log data found for the selected date range")

def user_management_page():
    """User Management page for master admins"""
    st.title("👥 User Management")
    st.markdown("Create and manage users for both Streamlit app and PostgreSQL database access")
    
    # Initialize database and auth manager
    db = DatabaseManager()
    
    tab1, tab2 = st.tabs(["Create User", "Manage Existing Users"])
    
    with tab1:
        st.subheader("🆕 Create New User")
        
        with st.form("create_user_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                username = st.text_input("Username", help="Username for both Streamlit and PostgreSQL")
                email = st.text_input("Email Address")
                password = st.text_input("Password", type="password")
                confirm_password = st.text_input("Confirm Password", type="password")
            
            with col2:
                user_role = st.selectbox("User Role", [
                    "analyst", 
                    "master_admin", 
                    "readonly_user"
                ], help="Role determines access level in Streamlit")
                
                access_level = st.selectbox("Database Access Level", [
                    "full_access",
                    "read_only"
                ], help="PostgreSQL permission level")
                
                # State selection (only for analysts)
                state_options = ["None"]
                try:
                    states_query = "SELECT state_name FROM states ORDER BY state_name"
                    states_data = db.execute_query(states_query, db_type='analyst')
                    if states_data:
                        state_options.extend([s['state_name'] for s in states_data])
                except:
                    pass
                
                selected_state = st.selectbox("Assigned State", state_options, 
                                            help="Required for analyst role, optional for others")
            
            submitted = st.form_submit_button("Create User", type="primary")
            
            if submitted:
                # Validation
                if not all([username, email, password, confirm_password]):
                    st.error("All fields are required")
                elif password != confirm_password:
                    st.error("Passwords do not match")
                elif user_role == "analyst" and selected_state == "None":
                    st.error("State assignment is required for analyst role")
                else:
                    # Create user
                    success = create_user_with_postgres_access(
                        db, username, email, password, user_role, 
                        access_level, selected_state if selected_state != "None" else None
                    )
                    
                    if success:
                        st.success(f"""
                        ✅ User '{username}' created successfully!
                        
                        **Streamlit Access:**
                        - Username: {username}
                        - Role: {user_role}
                        
                        **PostgreSQL Access:**
                        - Username: {username}
                        - Password: {password}
                        - Access Level: {access_level}
                        - Database: mlos (analyst), master_mlos (master)
                        """)
                    else:
                        st.error("Failed to create user. Username may already exist.")
    
    with tab2:
        st.subheader("👤 Existing Users")
        
        # List existing users
        try:
            users_query = """
            SELECT u.username, u.email, u.role, s.state_name, u.is_active, u.created_at
            FROM users u
            LEFT JOIN states s ON u.state_id = s.id
            ORDER BY u.created_at DESC
            """
            users_data = db.execute_query(users_query, db_type='analyst')
            
            if users_data:
                users_df = pd.DataFrame(users_data)
                st.table(users_df)
                
                # Deactivate user section
                st.subheader("🔒 Deactivate User")
                user_to_deactivate = st.selectbox(
                    "Select user to deactivate",
                    options=[u['username'] for u in users_data if u['is_active']],
                    help="This will disable both Streamlit and PostgreSQL access"
                )
                
                if st.button("Deactivate User", type="secondary"):
                    if deactivate_user_access(db, user_to_deactivate):
                        st.success(f"User '{user_to_deactivate}' deactivated successfully")
                        st.rerun()
                    else:
                        st.error("Failed to deactivate user")
            else:
                st.info("No users found")
        except Exception as e:
            st.error(f"Error loading users: {e}")

def data_upload_page():
    """Data Upload page for master admins"""
    st.title("📤 Data Upload")
    st.markdown("Upload Excel/CSV files to append data to the database")
    
    # Initialize database
    db = DatabaseManager()
    
    tab1, tab2 = st.tabs(["Upload Data", "Upload History"])
    
    with tab1:
        st.subheader("📁 Upload New Data")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose Excel or CSV file",
            type=['xlsx', 'xls', 'csv'],
            help="Upload settlement data to append to the database"
        )
        
        if uploaded_file:
            # Display file info
            st.info(f"📄 File: {uploaded_file.name} ({uploaded_file.size} bytes)")
            
            # Configuration
            col1, col2 = st.columns(2)
            
            with col1:
                target_database = st.selectbox("Target Database", [
                    "analyst",
                    "master"
                ], help="Choose which database to upload to")
                
                state_name = st.text_input("State Name", 
                                         help="State name for the uploaded data")
            
            with col2:
                data_source = st.text_input("Data Source", 
                                          value="Admin Upload",
                                          help="Description of data source")
                
                overwrite_duplicates = st.checkbox(
                    "Update existing records",
                    help="If checked, existing records will be updated. Otherwise, duplicates will be skipped."
                )
            
            # Preview data
            try:
                if uploaded_file.name.endswith('.csv'):
                    preview_df = pd.read_csv(uploaded_file, nrows=5)
                else:
                    preview_df = pd.read_excel(uploaded_file, nrows=5)
                
                st.subheader("📋 Data Preview")
                st.table(preview_df)
                
                # Column mapping
                st.subheader("🔗 Column Mapping")
                st.markdown("Map your file columns to database fields:")
                
                file_columns = preview_df.columns.tolist()
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    settlement_col = st.selectbox("Settlement Name", [""] + file_columns)
                    lga_col = st.selectbox("LGA Name", [""] + file_columns)
                    longitude_col = st.selectbox("Longitude", [""] + file_columns)
                
                with col2:
                    state_col = st.selectbox("State Name", [""] + file_columns)
                    ward_col = st.selectbox("Ward Name", [""] + file_columns)
                    latitude_col = st.selectbox("Latitude", [""] + file_columns)
                
                with col3:
                    population_col = st.selectbox("Population", [""] + file_columns)
                    settlement_type_col = st.selectbox("Settlement Type", [""] + file_columns)
                    accessibility_col = st.selectbox("Accessibility", [""] + file_columns)
                
                # Upload button
                if st.button("🚀 Upload Data", type="primary"):
                    if not all([settlement_col, state_name]):
                        st.error("Settlement Name column and State Name are required")
                    else:
                        with st.spinner("Processing upload..."):
                            success = process_data_upload(
                                uploaded_file, target_database, state_name,
                                data_source, overwrite_duplicates, {
                                    'settlement_name': settlement_col,
                                    'state_name': state_col,
                                    'lga_name': lga_col,
                                    'ward_name': ward_col,
                                    'longitude': longitude_col,
                                    'latitude': latitude_col,
                                    'population': population_col,
                                    'settlement_type': settlement_type_col,
                                    'accessibility': accessibility_col
                                }
                            )
                            
                            if success:
                                st.success("✅ Data uploaded successfully!")
                                st.balloons()
                            else:
                                st.error("❌ Upload failed. Please check the data format.")
            
            except Exception as e:
                st.error(f"Error reading file: {e}")
    
    with tab2:
        st.subheader("📊 Upload Statistics")
        
        # Display database statistics
        try:
            stats_query = """
            SELECT 
                state_name,
                data_source,
                COUNT(*) as record_count,
                MAX(created_at) as last_upload
            FROM mlos 
            WHERE is_active = TRUE 
            GROUP BY state_name, data_source
            ORDER BY last_upload DESC
            """
            
            for db_type in ['analyst', 'master']:
                st.write(f"**{db_type.title()} Database:**")
                stats_data = db.execute_query(stats_query, db_type=db_type)
                if stats_data:
                    stats_df = pd.DataFrame(stats_data)
                    st.table(stats_df)
                else:
                    st.info(f"No data found in {db_type} database")
                st.markdown("---")
                
        except Exception as e:
            st.error(f"Error loading statistics: {e}")

# Helper functions for the new pages
def create_user_with_postgres_access(db, username, email, password, role, access_level, state_name):
    """Create user with both Streamlit and PostgreSQL access"""
    import psycopg2
    import hashlib
    
    try:
        # Get state ID if provided
        state_id = None
        if state_name:
            state_query = "SELECT id FROM states WHERE state_name = %s"
            state_result = db.execute_query(state_query, (state_name,), db_type='analyst')
            if state_result:
                state_id = state_result[0]['id']
        
        # Create application user
        analyst_conn = db.get_connection('analyst')
        with analyst_conn.cursor() as cur:
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            
            insert_user_query = """
            INSERT INTO users (username, email, password_hash, role, state_id, is_active)
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            cur.execute(insert_user_query, (username, email, password_hash, role, state_id, True))
            analyst_conn.commit()
        analyst_conn.close()
        
        # Create PostgreSQL role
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
            cur.execute(f"CREATE ROLE {username} WITH LOGIN PASSWORD '{password}';")
            
            # Grant database connections
            cur.execute(f"GRANT CONNECT ON DATABASE mlos TO {username};")
            cur.execute(f"GRANT CONNECT ON DATABASE master_mlos TO {username};")
        main_conn.close()
        
        # Set database privileges
        for db_type in ['analyst', 'master']:
            conn = db.get_connection(db_type)
            conn.autocommit = True
            
            with conn.cursor() as cur:
                if access_level == "read_only":
                    cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {username};")
                    cur.execute(f"GRANT USAGE ON SCHEMA public TO {username};")
                else:
                    if role == "analyst":
                        cur.execute(f"GRANT SELECT, INSERT, UPDATE ON mlos TO {username};")
                        cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {username};")
                        cur.execute(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {username};")
                        
                        # Create RLS policy for analyst
                        if state_name and db_type == 'analyst':
                            policy_name = f"{username}_access"
                            cur.execute(f"""
                                CREATE POLICY {policy_name} ON mlos 
                                FOR ALL TO {username} 
                                USING (state_name = '{state_name}');
                            """)
                    else:
                        cur.execute(f"GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO {username};")
                        cur.execute(f"GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO {username};")
            
            conn.close()
        
        return True
        
    except Exception as e:
        st.error(f"Error creating user: {e}")
        return False

def deactivate_user_access(db, username):
    """Deactivate user in both Streamlit and PostgreSQL"""
    import psycopg2
    
    try:
        # Deactivate in application
        analyst_conn = db.get_connection('analyst')
        with analyst_conn.cursor() as cur:
            cur.execute("UPDATE users SET is_active = FALSE WHERE username = %s", (username,))
            analyst_conn.commit()
        analyst_conn.close()
        
        # Revoke PostgreSQL access
        main_conn = psycopg2.connect(
            host="postgresql-204632-0.cloudclusters.net",
            port=10081,
            database="postgres",
            user="victor4994",
            password="victor@4994"
        )
        main_conn.autocommit = True
        
        with main_conn.cursor() as cur:
            cur.execute(f"ALTER ROLE {username} NOLOGIN;")
        main_conn.close()
        
        return True
    except Exception as e:
        st.error(f"Error deactivating user: {e}")
        return False

def process_data_upload(uploaded_file, target_db, state_name, data_source, overwrite_duplicates, column_mapping):
    """Process uploaded Excel/CSV file"""
    try:
        # Read the file
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        else:
            df = pd.read_excel(uploaded_file)
        
        # Initialize database
        db = DatabaseManager()
        conn = db.get_connection(target_db)
        
        success_count = 0
        
        with conn.cursor() as cur:
            for _, row in df.iterrows():
                try:
                    # Map columns
                    settlement_name = str(row.get(column_mapping.get('settlement_name', ''), ''))[:255]
                    state = str(row.get(column_mapping.get('state_name', ''), state_name))[:100]
                    lga_name = str(row.get(column_mapping.get('lga_name', ''), ''))[:100]
                    ward_name = str(row.get(column_mapping.get('ward_name', ''), ''))[:100]
                    
                    # Handle numeric values
                    longitude = None
                    latitude = None
                    population = 0
                    
                    if column_mapping.get('longitude'):
                        try:
                            longitude = float(row.get(column_mapping['longitude'], 0))
                        except:
                            pass
                    
                    if column_mapping.get('latitude'):
                        try:
                            latitude = float(row.get(column_mapping['latitude'], 0))
                        except:
                            pass
                    
                    if column_mapping.get('population'):
                        try:
                            population = int(row.get(column_mapping['population'], 0))
                        except:
                            pass
                    
                    settlement_type = str(row.get(column_mapping.get('settlement_type', ''), 'Unknown'))[:50]
                    accessibility = str(row.get(column_mapping.get('accessibility', ''), 'Unknown'))[:100]
                    
                    if overwrite_duplicates:
                        # Use UPSERT
                        upsert_query = """
                        INSERT INTO mlos (
                            settlement_name, state_name, lga_name, ward_name,
                            longitude, latitude, population, settlement_type,
                            accessibility, data_source, collection_date,
                            created_by, updated_by
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, 1, 1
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
                            updated_at = CURRENT_TIMESTAMP
                        """
                        cur.execute(upsert_query, (
                            settlement_name, state, lga_name, ward_name,
                            longitude, latitude, population, settlement_type,
                            accessibility, data_source
                        ))
                    else:
                        # Simple insert (will skip duplicates due to constraint)
                        insert_query = """
                        INSERT INTO mlos (
                            settlement_name, state_name, lga_name, ward_name,
                            longitude, latitude, population, settlement_type,
                            accessibility, data_source, collection_date,
                            created_by, updated_by
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, 1, 1
                        )
                        ON CONFLICT DO NOTHING
                        """
                        cur.execute(insert_query, (
                            settlement_name, state, lga_name, ward_name,
                            longitude, latitude, population, settlement_type,
                            accessibility, data_source
                        ))
                    
                    success_count += 1
                    
                except Exception as row_error:
                    continue  # Skip problematic rows
            
            conn.commit()
        conn.close()
        
        st.info(f"Processed {success_count} records successfully")
        return True
        
    except Exception as e:
        st.error(f"Upload processing error: {e}")
        return False

def main():
    """Main application"""
    
    # Check authentication
    if not st.session_state.authenticated:
        login_page()
        return
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    
    user_info = st.session_state.user_info
    st.sidebar.write(f"Welcome, **{user_info['username']}**")
    st.sidebar.write(f"Role: {user_info['role']}")
    
    if user_info['state_name']:
        st.sidebar.write(f"State: {user_info['state_name']}")
    
    # Navigation based on role
    if user_info['role'] == 'master_admin':
        page = st.sidebar.selectbox(
            "Select Page",
            ["Master DB Dashboard", "User Management", "Data Upload", "Reports & Downloads"]
        )
    elif user_info['role'] == 'analyst':
        page = st.sidebar.selectbox(
            "Select Page",
            ["Analyst Dashboard", "Reports & Downloads"]
        )
    else:
        page = "Reports & Downloads"
    
    if st.sidebar.button("Logout"):
        logout()
    
    # Render selected page
    if page == "Analyst Dashboard":
        analyst_dashboard()
    elif page == "Master DB Dashboard":
        master_db_dashboard()
    elif page == "User Management":
        user_management_page()
    elif page == "Data Upload":
        data_upload_page()
    elif page == "Reports & Downloads":
        reports_page()
    
    # Footer
    st.sidebar.markdown("---")
    st.sidebar.markdown("**MDGSS v1.0**")
    st.sidebar.markdown("MLoS Data Governance & Synchronization System")

if __name__ == "__main__":
    main()
