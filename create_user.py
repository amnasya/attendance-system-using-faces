#!/usr/bin/env python3
"""Utility script for creating admin and teacher users"""
import sys
import getpass
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.services.auth_service import AuthService
from src.repositories.user_repository import UserRepository


def create_user():
    """Interactive script to create a new user"""
    print("=" * 50)
    print("FASS User Creation Utility")
    print("=" * 50)
    print()
    
    # Get username
    while True:
        username = input("Enter username: ").strip()
        if not username:
            print("Error: Username cannot be empty")
            continue
        
        # Check if user already exists
        user_repo = UserRepository()
        if user_repo.user_exists(username):
            print(f"Error: User '{username}' already exists")
            retry = input("Try another username? (yes/no): ").strip().lower()
            if retry != 'yes':
                return
            continue
        
        break
    
    # Get password
    while True:
        password = getpass.getpass("Enter password: ")
        if not password:
            print("Error: Password cannot be empty")
            continue
        
        if len(password) < 6:
            print("Error: Password must be at least 6 characters")
            continue
        
        password_confirm = getpass.getpass("Confirm password: ")
        if password != password_confirm:
            print("Error: Passwords do not match")
            continue
        
        break
    
    # Get role
    while True:
        print("\nSelect role:")
        print("1. Admin (full access)")
        print("2. Teacher (view attendance only)")
        role_choice = input("Enter choice (1 or 2): ").strip()
        
        if role_choice == "1":
            role = "admin"
            break
        elif role_choice == "2":
            role = "teacher"
            break
        else:
            print("Error: Invalid choice")
    
    # Confirm
    print("\n" + "=" * 50)
    print("User Details:")
    print(f"  Username: {username}")
    print(f"  Role: {role}")
    print("=" * 50)
    
    confirm = input("\nCreate this user? (yes/no): ").strip().lower()
    if confirm != 'yes':
        print("User creation cancelled")
        return
    
    # Create user
    auth_service = AuthService()
    success = auth_service.register_user(username, password, role)
    
    if success:
        print(f"\n✓ User '{username}' created successfully!")
    else:
        print(f"\n✗ Failed to create user '{username}'")
        print("Please check database connection and try again")


def list_users():
    """List all existing users"""
    print("=" * 50)
    print("Existing Users")
    print("=" * 50)
    
    user_repo = UserRepository()
    users = user_repo.get_all_users()
    
    if not users:
        print("No users found in database")
        return
    
    print(f"\nTotal users: {len(users)}\n")
    
    for user in users:
        print(f"Username: {user.username}")
        print(f"  Role: {user.role}")
        print(f"  Created: {user.created_date.strftime('%Y-%m-%d %H:%M:%S')}")
        print()


def delete_user():
    """Delete an existing user"""
    print("=" * 50)
    print("Delete User")
    print("=" * 50)
    
    username = input("\nEnter username to delete: ").strip()
    if not username:
        print("Error: Username cannot be empty")
        return
    
    user_repo = UserRepository()
    user = user_repo.get_user_by_username(username)
    
    if not user:
        print(f"Error: User '{username}' not found")
        return
    
    print(f"\nUser found:")
    print(f"  Username: {user.username}")
    print(f"  Role: {user.role}")
    print(f"  Created: {user.created_date.strftime('%Y-%m-%d %H:%M:%S')}")
    
    confirm = input(f"\nAre you sure you want to delete '{username}'? (yes/no): ").strip().lower()
    if confirm != 'yes':
        print("Deletion cancelled")
        return
    
    success = user_repo.delete_user(username)
    
    if success:
        print(f"\n✓ User '{username}' deleted successfully!")
    else:
        print(f"\n✗ Failed to delete user '{username}'")


def main():
    """Main menu"""
    while True:
        print("\n" + "=" * 50)
        print("FASS User Management")
        print("=" * 50)
        print("1. Create new user")
        print("2. List all users")
        print("3. Delete user")
        print("4. Exit")
        print()
        
        choice = input("Enter choice (1-4): ").strip()
        
        if choice == "1":
            create_user()
        elif choice == "2":
            list_users()
        elif choice == "3":
            delete_user()
        elif choice == "4":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1-4")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
