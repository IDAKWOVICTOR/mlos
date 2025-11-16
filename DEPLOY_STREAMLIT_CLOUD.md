# 🚀 Deploying MLoS to Streamlit Cloud

This guide walks you through deploying the MLoS Data Governance & Synchronization System to Streamlit Cloud.

## ⚠️ Important: Database Connectivity

**Note**: The current application connects to a private CloudClusters PostgreSQL database. Streamlit Cloud may not have direct access to your private database instance.

## 🛠️ Deployment Steps

### 1. Prepare Repository
Ensure your GitHub repository is up to date with the latest changes:
```bash
git add .
git commit -m "Prepare for Streamlit Cloud deployment"
git push origin main
```

### 2. Configure Database Secrets
In your Streamlit Cloud app settings, add these secrets:

```toml
DB_HOST = "postgresql-204632-0.cloudclusters.net"
DB_PORT = "10081"
DB_USER = "victor4994"
DB_PASSWORD = "victor@4994"
MASTER_DB_NAME = "master_mlos"
ANALYST_DB_NAME = "mlos"
```

**Steps to add secrets:**
1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Select your deployed app
3. Click "⚙️ Settings" → "Secrets"
4. Add each variable above

### 3. Database Access Configuration

#### Option A: Whitelist Streamlit Cloud IPs
Configure your CloudClusters database to allow connections from Streamlit Cloud's IP ranges.

#### Option B: Use Connection Pooling Service
Consider using a service like:
- **Supabase**: PostgreSQL with built-in connection pooling
- **Neon**: Serverless PostgreSQL
- **Railway**: PostgreSQL hosting
- **Heroku Postgres**: Managed PostgreSQL

#### Option C: Deploy Database Publicly
Modify your CloudClusters settings to allow public connections (less secure).

## 🔧 Alternative: Local Environment Variables

For local development with environment variables:

```bash
# Create .env file (never commit this!)
DB_HOST=postgresql-204632-0.cloudclusters.net
DB_PORT=10081
DB_USER=victor4994
DB_PASSWORD=victor@4994
MASTER_DB_NAME=master_mlos
ANALYST_DB_NAME=mlos
```

Then install python-dotenv:
```bash
pip install python-dotenv
```

## 🚨 Troubleshooting Common Issues

### 1. "Error installing requirements"
- **Issue**: Incompatible package versions
- **Solution**: Use flexible version ranges in `requirements.txt`
- **Check**: Ensure all packages support Python 3.9+ (Streamlit Cloud default)

### 2. "Database connection error"
- **Issue**: Cannot connect to CloudClusters database
- **Solutions**:
  - Verify database secrets are correctly configured
  - Check if CloudClusters allows external connections
  - Consider using a publicly accessible PostgreSQL instance

### 3. "Module not found"
- **Issue**: Missing dependencies
- **Solution**: Add all required packages to `requirements.txt`

### 4. "Memory limit exceeded"
- **Issue**: Large Excel files or too many records
- **Solution**: Implement data pagination and streaming

## 📋 Deployment Checklist

- [ ] Repository pushed to GitHub
- [ ] `requirements.txt` has flexible version constraints
- [ ] Database secrets configured in Streamlit Cloud
- [ ] Database allows external connections
- [ ] App works locally with environment variables
- [ ] Remove any hardcoded sensitive data

## 🌐 Production Considerations

### Database Security
- Use connection pooling for better performance
- Enable SSL connections to database
- Use read-only replicas for reporting features
- Implement proper backup strategies

### App Performance
- Cache database queries with `@st.cache_data`
- Implement pagination for large datasets
- Use async operations for better responsiveness
- Monitor resource usage in Streamlit Cloud

### Monitoring
- Set up logging for production issues
- Monitor database connection health
- Track user activity and performance metrics

## 🆘 Getting Help

If you continue to have deployment issues:

1. **Check Streamlit Cloud Logs**: View detailed error messages in the app management panel
2. **Streamlit Community**: Post questions on the [Streamlit Community Forum](https://discuss.streamlit.io/)
3. **Database Provider**: Contact CloudClusters support for connection issues
4. **GitHub Issues**: Open an issue in this repository for app-specific problems

## 🔄 Alternative Deployment Options

If Streamlit Cloud doesn't work for your use case:

1. **Heroku**: Deploy with Heroku Postgres
2. **Railway**: Easy deployment with managed PostgreSQL
3. **AWS/GCP/Azure**: Full control with cloud providers
4. **Self-hosted**: Deploy on your own servers with Docker

---

**Remember**: Database connectivity is the main challenge for deploying to Streamlit Cloud with private databases. Consider using a publicly accessible PostgreSQL instance for production deployments.
