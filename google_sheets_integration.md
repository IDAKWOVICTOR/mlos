# Google Sheets Integration Guide for MDGSS

This guide explains how to integrate Google Sheets with the MLoS Data Governance & Synchronization System using Coefficient.

## 🔌 What is Coefficient?

Coefficient is a powerful Google Sheets add-on that enables direct database connections, allowing you to:
- Import data from PostgreSQL/PostGIS databases directly into Google Sheets
- Write changes back to the database in real-time
- Set up automatic data refresh schedules
- Maintain data synchronization between Sheets and your MLoS database

## 🚀 Setup Instructions

### Step 1: Install Coefficient

1. Open Google Sheets
2. Go to **Extensions** → **Add-ons** → **Get add-ons**
3. Search for "Coefficient"
4. Click **Install** and grant necessary permissions
5. After installation, access via **Extensions** → **Coefficient**

### Step 2: Connect to Your MLoS Database

1. In Google Sheets, click **Extensions** → **Coefficient** → **Launch**
2. Click **"+ New Connection"**
3. Select **PostgreSQL** as your data source
4. Enter your database credentials:

```
Host: postgresql-204632-0.cloudclusters.net
Port: 10081
Database: mlos (for analysts) or master_mlos (for master users)
Username: [Your assigned username]
Password: [Your assigned password]
SSL Mode: Require (recommended)
```

### Step 3: Import MLoS Data

#### For State Analysts
Import your state's data only:

```sql
SELECT 
    id,
    settlement_name,
    state_name,
    lga_name,
    ward_name,
    longitude,
    latitude,
    population,
    settlement_type,
    accessibility,
    validation_status,
    sync_status,
    updated_at
FROM mlos 
WHERE state_name = 'Borno'  -- Replace with your assigned state
AND is_active = TRUE
ORDER BY settlement_name;
```

#### For Master DB Administrators
Import all data or specific queries:

```sql
-- All active settlements
SELECT * FROM mlos WHERE is_active = TRUE;

-- Data quality summary
SELECT * FROM v_data_quality_summary;

-- Sync status overview
SELECT * FROM v_sync_status;
```

### Step 4: Configure Two-Way Sync

1. **Enable Write-Back**: In Coefficient, enable "Write back to database"
2. **Map Primary Key**: Ensure the `id` column is mapped as the primary key
3. **Set Update Permissions**: Configure which columns can be edited
4. **Validation Rules**: Set up data validation in Google Sheets

## 📊 Recommended Sheet Structure

### Main Data Sheet (State Analysts)

| Column | Description | Editable | Validation |
|--------|-------------|----------|------------|
| id | Record ID | No | - |
| settlement_name | Settlement Name | Yes | Required |
| state_name | State | No | Auto-filled |
| lga_name | LGA Name | Yes | - |
| ward_name | Ward Name | Yes | - |
| longitude | Longitude | Yes | -180 to 180 |
| latitude | Latitude | Yes | -90 to 90 |
| population | Population | Yes | > 0 |
| settlement_type | Type | Yes | Dropdown |
| accessibility | Accessibility | Yes | Dropdown |
| validation_status | Status | No | System-managed |
| sync_status | Sync Status | No | System-managed |
| updated_at | Last Updated | No | Auto-timestamp |

### Data Validation Setup

1. **Settlement Type Dropdown**:
   - Values: Urban, Rural, Semi-Urban, Hamlet

2. **Accessibility Dropdown**:
   - Values: Good, Fair, Poor, Inaccessible

3. **Coordinate Validation**:
   - Longitude: Between -180 and 180
   - Latitude: Between -90 and 90

4. **Population Validation**:
   - Must be greater than 0
   - Format as number

## 🔄 Sync Workflows

### Analyst Workflow

1. **View Current Data**: Refresh to get latest data from database
2. **Make Edits**: Update settlements in Google Sheets
3. **Validate Changes**: Use built-in validation rules
4. **Push to Database**: Changes sync automatically or on-demand
5. **Monitor Status**: Check sync_status column for conflicts

### Master DB Workflow

1. **Monitor Changes**: View pending changes across all states
2. **Quality Review**: Check data quality summary sheet
3. **Approve Sync**: Use MDGSS Streamlit app to sync to master
4. **Generate Reports**: Export updated reports

## 📋 Sample Queries for Different Use Cases

### Quality Control Queries

```sql
-- Records missing coordinates
SELECT settlement_name, state_name, lga_name
FROM mlos 
WHERE (longitude IS NULL OR latitude IS NULL)
AND state_name = 'YourState'
AND is_active = TRUE;

-- Recently updated records
SELECT settlement_name, state_name, updated_at, sync_status
FROM mlos 
WHERE updated_at >= CURRENT_DATE - INTERVAL '7 days'
AND state_name = 'YourState'
ORDER BY updated_at DESC;

-- Validation issues
SELECT settlement_name, validation_status, state_name
FROM mlos 
WHERE validation_status = 'rejected'
AND state_name = 'YourState';
```

### Reporting Queries

```sql
-- Settlement count by LGA
SELECT lga_name, COUNT(*) as settlement_count, state_name
FROM mlos 
WHERE state_name = 'YourState' AND is_active = TRUE
GROUP BY lga_name, state_name
ORDER BY settlement_count DESC;

-- Population summary
SELECT 
    lga_name,
    COUNT(*) as settlements,
    SUM(population) as total_population,
    AVG(population) as avg_population
FROM mlos 
WHERE state_name = 'YourState' 
AND population > 0 
AND is_active = TRUE
GROUP BY lga_name;
```

## ⚙️ Advanced Features

### Automated Refresh

1. In Coefficient, set up **Auto-refresh**
2. Choose refresh frequency (hourly, daily, etc.)
3. Configure during business hours only
4. Set up email notifications for errors

### Conditional Formatting

Apply conditional formatting to highlight:
- **Red**: Records with validation errors
- **Orange**: Records pending sync
- **Green**: Successfully synced records
- **Blue**: Recently updated records

### Collaborative Editing

1. **Share Sheet**: Share with team members
2. **Edit Permissions**: Set appropriate edit permissions
3. **Comment System**: Use comments for data discussions
4. **Version History**: Track changes via Google Sheets history

## 🚨 Best Practices

### Data Entry
- ✅ Always fill required fields (settlement_name, coordinates)
- ✅ Use consistent naming conventions
- ✅ Validate coordinates before entry
- ✅ Check for duplicate settlements

### Error Handling
- 🔍 Monitor validation_status column
- 🔄 Refresh data before making bulk changes
- 📝 Use comments to document issues
- 🚫 Don't edit system-managed columns (id, timestamps)

### Performance
- 📊 Limit query results for large datasets
- ⏰ Use scheduled refreshes instead of real-time
- 🎯 Filter data by state/LGA for faster loading
- 💾 Keep backup copies of important sheets

### Security
- 🔒 Use view-only access for sensitive data
- 👥 Share sheets only with authorized personnel
- 🔐 Regularly review sheet permissions
- 📋 Audit data changes through audit_log table

## 🔧 Troubleshooting

### Common Issues

1. **Connection Timeouts**:
   - Check network connectivity
   - Verify database credentials
   - Reduce query result size

2. **Write-back Failures**:
   - Ensure primary key is correctly mapped
   - Check data validation rules
   - Verify user has write permissions

3. **Data Sync Conflicts**:
   - Refresh data before editing
   - Check for concurrent edits
   - Review audit log for conflicts

### Error Messages

- **"Permission denied"**: Check user role and state assignment
- **"Connection failed"**: Verify database credentials and network
- **"Validation error"**: Check data format and validation rules

## 📞 Support Resources

- **Coefficient Documentation**: https://coefficient.io/docs
- **PostgreSQL Connection Guide**: Coefficient's database connection docs
- **Google Sheets Functions**: Use for advanced data manipulation
- **MDGSS Support**: Contact system administrator for database issues

## 📈 Use Case Examples

### Daily Data Entry Workflow
1. Open your state's Google Sheet
2. Refresh data to get latest updates
3. Add new settlements or update existing ones
4. Validate entries using conditional formatting
5. Push changes to database via Coefficient
6. Monitor sync status in MDGSS Streamlit app

### Quality Assurance Process
1. Import data quality summary query
2. Identify records with missing or invalid data
3. Create correction tasks in separate sheet
4. Update main data sheet with corrections
5. Verify improvements in quality metrics

### Reporting and Analysis
1. Set up automated refresh for summary sheets
2. Create pivot tables for data analysis
3. Generate charts and visualizations
4. Export reports for stakeholder review
5. Schedule regular report distribution
