from werkzeug.security import generate_password_hash

# Replace 'your_admin_password' with the actual password you want to set for your admin
hashed_password = generate_password_hash('Password123')
print(hashed_password)