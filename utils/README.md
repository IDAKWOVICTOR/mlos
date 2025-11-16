# 🔧 Utilities and Tools

This directory contains utility scripts for development, debugging, and system administration.

## 📊 Status Checking Tools

### `check_sync_status.py`
Check record counts and sync status between Analyst and Master databases.
```bash
python utils/check_sync_status.py
```
**Output**: Shows total records, pending sync counts, and records by state in both databases.

### `check_data_location.py`
Verify where data is located and copy data between databases if needed.
```bash
python utils/check_data_location.py
```

## 🐛 Debug Tools

### `debug_pie_chart.py`
Debug pie chart data in Streamlit dashboards to understand sync status distribution.
```bash
python utils/debug_pie_chart.py
```

### `debug_rls.py`
Debug Row-Level Security (RLS) policies and test Google Sheets connectivity.
```bash
python utils/debug_rls.py
```

## 👥 User Management

### `create_postgres_users.py`
Create PostgreSQL roles that match application users with proper privileges.
```bash
python utils/create_postgres_users.py
```
Creates roles: `admin`, `borno_analyst`, `readonly_user`

### `create_yobe_analyst.py`
Create Yobe state analyst for testing row-level security.
```bash
python utils/create_yobe_analyst.py
```

### `fix_yobe_setup.py`
Fix Yobe analyst setup issues (application user creation and sample data).
```bash
python utils/fix_yobe_setup.py
```

## 🗄️ Data Management

### `remove_duplicates.py`
Remove duplicate records from master database and add unique constraints.
```bash
python utils/remove_duplicates.py
```

### `reset_sync_status.py`
Reset sync status to 'pending' for all active records in Analyst DB.
```bash
python utils/reset_sync_status.py
```
**Use case**: When sync fails but records are marked as synced.

## ⚠️ Important Notes

- **Database Credentials**: These scripts use the same database connection settings as the main application
- **Backup First**: Always backup your data before running cleanup or reset scripts
- **Production Use**: Test scripts in development environment before running in production
- **Row-Level Security**: Scripts respect RLS policies when run with appropriate user credentials

## 🚀 Quick Troubleshooting

1. **No records visible to analysts**: Run `check_data_location.py`
2. **Pie chart showing 100%**: Run `debug_pie_chart.py`
3. **Sync status stuck**: Run `reset_sync_status.py`
4. **Google Sheets empty**: Run `debug_rls.py`
5. **Duplicate records**: Run `remove_duplicates.py`

## 🔐 Security Considerations

- Scripts with `create_` prefix modify PostgreSQL roles and permissions
- Scripts with `debug_` prefix are read-only and safe to run
- Scripts with `reset_` prefix modify data states but don't delete records
- Always review script contents before execution in production environments
