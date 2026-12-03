import json, getpass
from pathlib import Path
from werkzeug.security import generate_password_hash
base = Path(__file__).resolve().parent
instance = base / 'instance'
instance.mkdir(exist_ok=True)
username = input('Choose an admin username: ').strip()
while not username:
    username = input('Username cannot be empty. Choose one: ').strip()
while True:
    password = getpass.getpass('Choose an admin password (at least 12 characters): ')
    if len(password) >= 12:
        confirm = getpass.getpass('Confirm password: ')
        if password == confirm:
            break
        print('Passwords do not match.')
    else:
        print('Use at least 12 characters.')
(instance / 'admin.json').write_text(json.dumps({'username': username, 'password_hash': generate_password_hash(password)}, indent=2), encoding='utf-8')
print('Admin account created. Keep your password private.')
