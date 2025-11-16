"""
Data Import Script for MDGSS
Script to import Excel data into the PostgreSQL database
"""
import pandas as pd
import psycopg2
from auth_manager import DatabaseManager
import logging
from datetime import datetime
import sys
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataImporter:
    """Handles data import from Excel files"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
    
    def import_excel_file(self, file_path: str, state_name: str = None, user_id: int = 1):
        """Import data from Excel file"""
        
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return False
        
        try:
            # Read Excel file
            logger.info(f"Reading Excel file: {file_path}")
            df = pd.read_excel(file_path)
            
            # Display column information
            logger.info(f"Columns in Excel file: {list(df.columns)}")
            logger.info(f"Total rows: {len(df)}")
            
            # Column mapping - adjust these based on your Excel structure
            column_mapping = {
                # Common MLoS column variations
                'Settlement Name': 'settlement_name',
                'Settlement_Name': 'settlement_name',
                'settlement_name': 'settlement_name',
                'name': 'settlement_name',
                
                'State': 'state_name',
                'State_Name': 'state_name',
                'state_name': 'state_name',
                'state': 'state_name',
                
                'LGA': 'lga_name',
                'LGA_Name': 'lga_name',
                'lga_name': 'lga_name',
                'lga': 'lga_name',
                
                'Ward': 'ward_name',
                'Ward_Name': 'ward_name',
                'ward_name': 'ward_name',
                'ward': 'ward_name',
                
                'Longitude': 'longitude',
                'longitude': 'longitude',
                'lng': 'longitude',
                'lon': 'longitude',
                
                'Latitude': 'latitude',
                'latitude': 'latitude',
                'lat': 'latitude',
                
                'Population': 'population',
                'population': 'population',
                'pop': 'population',
                'set_population': 'population',
                
                'Settlement Type': 'settlement_type',
                'Settlement_Type': 'settlement_type',
                'settlement_type': 'settlement_type',
                'type': 'settlement_type',
                'urban': 'settlement_type',
                'rural': 'settlement_type',
                
                'Accessibility': 'accessibility',
                'accessibility': 'accessibility',
                'accessibility_status': 'accessibility'
            }
            
            # Rename columns
            df_mapped = df.copy()
            for old_col, new_col in column_mapping.items():
                if old_col in df_mapped.columns:
                    df_mapped = df_mapped.rename(columns={old_col: new_col})
                    logger.info(f"Mapped column: {old_col} -> {new_col}")
            
            # Ensure required columns exist
            required_columns = ['settlement_name']
            for col in required_columns:
                if col not in df_mapped.columns:
                    logger.error(f"Required column '{col}' not found in Excel file")
                    return False
            
            # Add default values for missing columns
            if 'state_name' not in df_mapped.columns and state_name:
                df_mapped['state_name'] = state_name
                logger.info(f"Added state_name column with value: {state_name}")
            
            if 'data_source' not in df_mapped.columns:
                df_mapped['data_source'] = f"Excel Import - {os.path.basename(file_path)}"
            
            if 'collection_date' not in df_mapped.columns:
                df_mapped['collection_date'] = datetime.now().date()
            
            # Handle special column mappings
            df_mapped = self.handle_special_mappings(df_mapped)
            
            # Clean and validate data
            df_clean = self.clean_data(df_mapped)
            
            # Import to database
            success_count = self.bulk_insert_data(df_clean, user_id)
            
            logger.info(f"Successfully imported {success_count} out of {len(df_clean)} records")
            return success_count > 0
            
        except Exception as e:
            logger.error(f"Error importing Excel file: {e}")
            return False
    
    def handle_special_mappings(self, df):
        """Handle special column mappings and transformations"""
        
        # Determine settlement type from urban/rural columns
        if 'settlement_type' not in df.columns:
            if 'urban' in df.columns and 'rural' in df.columns:
                # If we have both urban and rural columns, determine type
                df['settlement_type'] = 'Unknown'
                df.loc[df['urban'] == 1, 'settlement_type'] = 'Urban'
                df.loc[df['rural'] == 1, 'settlement_type'] = 'Rural'
                df.loc[(df['urban'] != 1) & (df['rural'] != 1), 'settlement_type'] = 'Semi-Urban'
                logger.info("Created settlement_type from urban/rural columns")
        
        # Handle accessibility status mapping
        if 'accessibility' in df.columns:
            # Map accessibility status values
            accessibility_mapping = {
                'accessible': 'Good',
                'Accessible': 'Good', 
                'partially accessible': 'Fair',
                'Partially Accessible': 'Fair',
                'not accessible': 'Poor',
                'Not Accessible': 'Poor',
                'inaccessible': 'Inaccessible',
                'Inaccessible': 'Inaccessible'
            }
            
            df['accessibility'] = df['accessibility'].replace(accessibility_mapping)
        
        return df
    
    def clean_data(self, df):
        """Clean and validate data before import"""
        
        # Remove rows with missing settlement names
        df = df.dropna(subset=['settlement_name'])
        
        # Convert numeric columns
        numeric_columns = ['longitude', 'latitude', 'population']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Validate coordinates
        if 'longitude' in df.columns and 'latitude' in df.columns:
            # Remove rows with invalid coordinates
            df = df[
                (df['longitude'] >= -180) & (df['longitude'] <= 180) &
                (df['latitude'] >= -90) & (df['latitude'] <= 90) &
                df['longitude'].notna() & df['latitude'].notna()
            ]
        
        # Fill missing values with defaults
        df = df.fillna({
            'lga_name': '',
            'ward_name': '',
            'settlement_type': 'Unknown',
            'accessibility': 'Unknown',
            'population': 0
        })
        
        return df
    
    def bulk_insert_data(self, df, user_id, batch_size=1000):
        """Bulk insert data into database in batches"""
        
        success_count = 0
        total_rows = len(df)
        
        # Process data in batches to avoid connection timeouts
        for i in range(0, total_rows, batch_size):
            batch_df = df.iloc[i:i+batch_size]
            batch_success = self._insert_batch(batch_df, user_id, i+1, min(i+batch_size, total_rows), total_rows)
            success_count += batch_success
            
            if i % (batch_size * 5) == 0:  # Log progress every 5 batches
                logger.info(f"Processed {min(i+batch_size, total_rows)} / {total_rows} records")
        
        return success_count
    
    def _insert_batch(self, df_batch, user_id, start_idx, end_idx, total_rows):
        """Insert a single batch of data"""
        
        conn = self.db_manager.get_connection('analyst')
        if not conn:
            logger.error(f"Failed to get database connection for batch {start_idx}-{end_idx}")
            return 0
        
        success_count = 0
        
        try:
            cur = conn.cursor()
            upsert_query = """
            INSERT INTO mlos (
                settlement_name, state_name, lga_name, ward_name, longitude, latitude,
                population, settlement_type, accessibility, data_source, collection_date,
                created_by, updated_by
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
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
                updated_by = EXCLUDED.updated_by,
                updated_at = CURRENT_TIMESTAMP,
                version = mlos.version + 1
            """
            
            for _, row in df_batch.iterrows():
                try:
                    # Convert row to dict to avoid pandas Series issues
                    row_dict = row.to_dict()
                    
                    # Safely extract values
                    settlement_name = str(row_dict.get('settlement_name', ''))[:255]  # Limit length
                    state_name = str(row_dict.get('state_name', ''))[:100]
                    lga_name = str(row_dict.get('lga_name', ''))[:100]
                    ward_name = str(row_dict.get('ward_name', ''))[:100]
                    
                    # Handle numeric values
                    longitude = self._safe_float(row_dict.get('longitude'))
                    latitude = self._safe_float(row_dict.get('latitude'))
                    population = self._safe_int(row_dict.get('population', 0))
                    
                    settlement_type = str(row_dict.get('settlement_type', 'Unknown'))[:50]
                    accessibility = str(row_dict.get('accessibility', 'Unknown'))[:100]
                    data_source = str(row_dict.get('data_source', 'Excel Import'))[:100]
                    collection_date = row_dict.get('collection_date', datetime.now().date())
                    
                    cur.execute(upsert_query, (
                        settlement_name,
                        state_name,
                        lga_name,
                        ward_name,
                        longitude,
                        latitude,
                        population,
                        settlement_type,
                        accessibility,
                        data_source,
                        collection_date,
                        user_id,
                        user_id
                    ))
                    success_count += 1
                    
                except Exception as e:
                    settlement_name = row_dict.get('settlement_name', 'Unknown')
                    logger.error(f"Error inserting row {settlement_name}: {e}")
                    continue
            
            conn.commit()
            cur.close()
            
        except Exception as e:
            logger.error(f"Batch insert error for rows {start_idx}-{end_idx}: {e}")
            if conn:
                conn.rollback()
        
        finally:
            if conn:
                conn.close()
        
        return success_count
    
    def _safe_float(self, value):
        """Safely convert value to float"""
        if value is None or str(value).lower() in ['nan', 'none', '', 'null']:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
    
    def _safe_int(self, value):
        """Safely convert value to int"""
        if value is None or str(value).lower() in ['nan', 'none', '', 'null']:
            return 0
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return 0

def main():
    """Main function for command line usage"""
    
    if len(sys.argv) < 2:
        print("Usage: python data_import_script.py <excel_file_path> [state_name]")
        print("Example: python data_import_script.py Borno_MLoS_v12_Updated.xlsx Borno")
        return
    
    file_path = sys.argv[1]
    state_name = sys.argv[2] if len(sys.argv) > 2 else None
    
    importer = DataImporter()
    success = importer.import_excel_file(file_path, state_name)
    
    if success:
        print("Data import completed successfully!")
    else:
        print("Data import failed!")

if __name__ == "__main__":
    main()
