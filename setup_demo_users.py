"""
Setup script to create demo users for MDGSS
Run this script to populate the system with demo users
"""
from auth_manager import DatabaseManager, AuthManager
import logging

logging.basicConfig(level=logging.INFO)

def setup_demo_users():
    """Create demo users for testing"""
    
    db_manager = DatabaseManager()
    auth_manager = AuthManager(db_manager)
    
    # Demo users data
    demo_users = [
        {
            'username': 'admin',
            'email': 'admin@ehealth.org',
            'password': 'admin123',
            'role': 'master_admin',
            'state_name': None
        },
        {
            'username': 'borno_analyst',
            'email': 'borno.analyst@ehealth.org',
            'password': 'analyst123',
            'role': 'analyst',
            'state_name': 'Borno'
        },
        {
            'username': 'adamawa_analyst',
            'email': 'adamawa.analyst@ehealth.org',
            'password': 'analyst123',
            'role': 'analyst',
            'state_name': 'Adamawa'
        },
        {
            'username': 'readonly_user',
            'email': 'readonly@ehealth.org',
            'password': 'readonly123',
            'role': 'readonly',
            'state_name': None
        }
    ]
    
    print("Setting up demo users...")
    
    for user_data in demo_users:
        try:
            success = auth_manager.create_user(
                username=user_data['username'],
                email=user_data['email'],
                password=user_data['password'],
                role=user_data['role'],
                state_name=user_data['state_name']
            )
            
            if success:
                print(f"Created user: {user_data['username']} ({user_data['role']})")
            else:
                print(f"Failed to create user: {user_data['username']}")
                
        except Exception as e:
            print(f"Error creating user {user_data['username']}: {e}")
    
    print("\nDemo users setup complete!")
    print("\nLogin credentials:")
    print("=" * 50)
    for user in demo_users:
        state_info = f" - {user['state_name']}" if user['state_name'] else ""
        print(f"Username: {user['username']}")
        print(f"Password: {user['password']}")
        print(f"Role: {user['role']}{state_info}")
        print("-" * 30)

if __name__ == "__main__":
    setup_demo_users()
