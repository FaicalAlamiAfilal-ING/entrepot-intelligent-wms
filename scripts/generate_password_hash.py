"""
Script to create hashed passwords for operators
Run this to generate password hashes for your users
"""

from src.infrastructure.auth.password_handler import hash_password

def main():
    print("=== Password Hash Generator ===\n")
    
    while True:
        password = input("Enter password to hash (or 'q' to quit): ")
        if password.lower() == 'q':
            break
        
        if not password:
            print("Please enter a password\n")
            continue
            
        hashed = hash_password(password)
        print(f"\nPassword: {password}")
        print(f"Hash: {hashed}\n")
        print("Copy this hash to add to your database or use in seeding.\n")
        print("-" * 50)

if __name__ == "__main__":
    main()
