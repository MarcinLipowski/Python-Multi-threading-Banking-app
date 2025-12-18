import socket
import threading
import json
import hashlib
import secrets
import jwt
import datetime
from typing import Dict, List, Optional
import os

#Config
HOST = '127.0.0.1'
PORT = 5555
#Windows:
#set JWT_SECRET_KEY=secret_key
#Pycharm
#Edit run config -> add Env var JWT_SECRET_KEY
SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
if SECRET_KEY is None:
    print('No JWT_SECRET_KEY Found!!!')
    exit(1)
DATABASE_FILE = 'bank_database.json'


class BankDatabase:
    def __init__(self):
        self.users: Dict = {}
        self.accounts: Dict = {}
        self.transactions: List = []
        self.lock = threading.Lock()
        self.load_from_file()

    def hash_password(self, password: str, salt: str = None) -> tuple:
        if salt is None:
            salt = secrets.token_hex(16)

        pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
        return pwd_hash.hex(), salt

    def verify_password(self, password: str, pwd_hash: str, salt: str) -> bool:
        new_hash, _ = self.hash_password(password, salt)
        return new_hash == pwd_hash

    def generate_jwt(self, username: str, role: str) -> str:
        payload = {'username': username, 'role': role, 'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=10)}
        token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
        return token

    def verify_jwt(self, token: str) -> Optional[Dict]:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None

    def create_user(self, username: str, password: str, role: str = 'user') -> bool:
        with self.lock:
            if username in self.users:
                return False

            pwd_hash, salt = self.hash_password(password)
            self.users[username] = {'password_hash': pwd_hash, 'salt': salt, 'role': role, 'accounts': []}
            self.save_to_file()
            return True

    def create_account(self, account_number: str, owners: List[str], balance: float = 0.0) -> bool:
        with self.lock:
            if account_number in self.accounts:
                return False

            for owner in owners:
                if owner not in self.users:
                    return False

            self.accounts[account_number] = {'owners': owners, 'balance': balance}

            for owner in owners:
                self.users[owner]['accounts'].append(account_number)

            self.save_to_file()
            return True

    def authenticate(self, username: str, password: str) -> Optional[str]:
        with self.lock:
            if username not in self.users:
                return None

            user = self.users[username]
            if self.verify_password(password, user['password_hash'], user['salt']):
                return self.generate_jwt(username, user['role'])
            return None

    #User
    def get_user_accounts(self, username: str) -> List[Dict]:
        with self.lock:
            if username not in self.users:
                return []

            user_accounts = []
            for account_num in self.users[username]['accounts']:
                if account_num in self.accounts:
                    account_info = self.accounts[account_num].copy()
                    account_info['number'] = account_num
                    user_accounts.append(account_info)

            return user_accounts

    def transfer(self, from_account: str, to_account: str, amount: float, username: str) -> tuple:
        with self.lock:
            if from_account not in self.accounts or to_account not in self.accounts:
                return False, "Invalid account number"

            if username not in self.accounts[from_account]['owners']:
                return False, "Invalid account number"

            if self.accounts[from_account]['balance'] < amount:
                return False, "Insufficient balance"

            if amount <= 0:
                return False, "Amount must be positive"

            self.accounts[from_account]['balance'] -= amount
            self.accounts[to_account]['balance'] += amount

            transaction = {'from': from_account, 'to': to_account, 'amount': amount, 'user': username, 'timestamp': datetime.datetime.now().isoformat()}
            self.transactions.append(transaction)

            self.save_to_file()
            return True, "Transfer send successfully"

    #Admin
    def external_transfer(self, to_account: str, amount: float, username: str) -> tuple:
        with self.lock:
            if to_account not in self.accounts:
                return False, "Invalid account number"

            if amount <= 0:
                return False, "Amount must be positive"

            if self.users[username]['role'] != 'admin':
                return False, "Must be admin to create external transfer"

            self.accounts[to_account]['balance'] += amount

            transaction = {'from': "External", 'to': to_account, 'amount': amount, 'user': username, 'timestamp': datetime.datetime.now().isoformat()}
            self.transactions.append(transaction)

            self.save_to_file()
            return True, "External transfer successfull"

    #Admin
    def get_all_users(self) -> List[Dict]:
        with self.lock:
            users_list = []
            for username, data in self.users.items():
                users_list.append({'username': username, 'role': data['role'], 'accounts_count': len(data['accounts'])})
            return users_list

    def get_user_transactions(self, username: str, limit: int = 20) -> List[Dict]:
        with self.lock:
            user_accounts = [acc for acc in self.users[username]['accounts']]
            user_trans = [
                t for t in self.transactions
                if t['from'] in user_accounts or t['to'] in user_accounts
            ]
            return user_trans[-limit:]

    #Admin
    def get_all_accounts(self) -> List[Dict]:
        with self.lock:
            accounts_list = []
            for account_num, data in self.accounts.items():
                accounts_list.append({'number': account_num, 'owners': data['owners'], 'balance': data['balance']})
            return accounts_list

    def get_all_transactions(self, limit: int = 50) -> List[Dict]:
        with self.lock:
            return self.transactions[-limit:]

    def delete_user(self, username: str) -> bool:
        with self.lock:
            if username not in self.users:
                return False

            for account_num in self.users[username]['accounts']:
                if account_num in self.accounts:
                    self.accounts[account_num]['owners'].remove(username)
                    if not self.accounts[account_num]['owners']:
                        del self.accounts[account_num]
            del self.users[username]
            self.save_to_file()
            return True

    def save_to_file(self):
        data = {'users': self.users, 'accounts': self.accounts, 'transactions': self.transactions}
        with open(DATABASE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_from_file(self):
        if os.path.exists(DATABASE_FILE):
            try:
                with open(DATABASE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.users = data.get('users', {})
                    self.accounts = data.get('accounts', {})
                    self.transactions = data.get('transactions', [])
                print("Database loaded from file")
            except Exception as e:
                print(f"Error loading database: {e} \n Initializing default database...")
                self.initialize_default_data()
        else:
            self.initialize_default_data()

    def initialize_default_data(self):
        print("Initializing default database...")

        self.create_user('admin', 'pass123', 'admin')
        self.create_user('72612034mRN', 'qwerty', 'user')
        self.create_user('66123983CgB', 'qwerty', 'user')
        self.create_user('80141894kPV', 'qwerty@safe', 'user')

        self.create_account('63c2a53d78', ['72612034mRN'], 2000.0)
        self.create_account('3cbc796c4c', ['66123983CgB'], 1000.0)
        self.create_account('36d97cd16e', ['80141894kPV'], 15000.0)
        self.create_account('4be84d8c6c', ['72612034mRN', '66123983CgB'], 5.0)

        print("Default database initialized.")


class ClientHandler(threading.Thread):
    def __init__(self, client_socket, address, database):
        threading.Thread.__init__(self)
        self.client_socket = client_socket
        self.address = address
        self.database = database
        self.authenticated = False
        self.username = None
        self.role = None

    def send_response(self, response: Dict):
        try:
            data = json.dumps(response)
            self.client_socket.send(data.encode('utf-8'))
        except Exception as e:
            print(f"Send error: {e}")

    def run(self):
        print(f"New connection: {self.address}")

        try:
            while True:
                data = self.client_socket.recv(4096).decode('utf-8')
                if not data:
                    break

                try:
                    request = json.loads(data)
                    self.handle_request(request)
                except json.JSONDecodeError:
                    self.send_response({'status': 'error', 'message': 'Invalid JSON format'})

        except Exception as e:
            print(f"Error: {e}")
        finally:
            print(f"Disconected: {self.address}")
            self.client_socket.close()

    def handle_request(self, request: Dict):
        action = request.get('action')

        if action == 'login':
            username = request.get('username')
            password = request.get('password')
            token = self.database.authenticate(username, password)

            if token:
                payload = self.database.verify_jwt(token)
                self.authenticated = True
                self.username = username
                self.role = payload['role']

                self.send_response({'status': 'success', 'message': 'Logged in', 'token': token, 'role': self.role})
            else:
                self.send_response({'status': 'error', 'message': 'Invalid username or password'})
            return

        token = request.get('token')
        if not token:
            self.send_response({'status': 'error', 'message': 'No token found'})
            return

        payload = self.database.verify_jwt(token)
        if not payload:
            self.send_response({'status': 'error', 'message': 'Invalid or expired token'})
            return

        self.username = payload['username']
        self.role = payload['role']

        if action == 'get_accounts':
            accounts = self.database.get_user_accounts(self.username)
            self.send_response({'status': 'success', 'accounts': accounts})

        elif action == 'transfer':
            from_account = request.get('from_account')
            to_account = request.get('to_account')
            amount = request.get('amount')

            success, message = self.database.transfer(from_account, to_account, amount, self.username)

            self.send_response({'status': 'success' if success else 'error', 'message': message})

        elif action == 'get_transactions':
            transactions = self.database.get_user_transactions(20)
            self.send_response({'status': 'success', 'transactions': transactions})

        #Admin only
        elif action == 'admin_get_all_transactions':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'Invalid role'})
                return

            transactions = self.database.get_all_transactions(50)
            self.send_response({'status': 'success', 'transactions': transactions})

        elif action == 'admin_external_transfer':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            to_account = request.get('to_account')
            amount = request.get('amount')

            success, message = self.database.external_transfer(to_account, amount, self.username)

            self.send_response({'status': 'success' if success else 'error', 'message': message})

        elif action == 'admin_get_users':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            users = self.database.get_all_users()
            self.send_response({'status': 'success', 'users': users})

        elif action == 'admin_get_accounts':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            accounts = self.database.get_all_accounts()
            self.send_response({'status': 'success', 'accounts': accounts})

        elif action == 'admin_create_user':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            username = request.get('username')
            password = request.get('password')
            role = request.get('role', 'user')

            if self.database.create_user(username, password, role):
                self.send_response({'status': 'success', 'message': 'User created'})
            else:
                self.send_response({'status': 'error', 'message': 'User already exists'})

        elif action == 'admin_create_account':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            account_number = request.get('account_number')
            owners = request.get('owners', [])
            balance = request.get('balance', 0.0)

            if self.database.create_account(account_number, owners, balance):
                self.send_response({'status': 'success', 'message': 'Account created'})
            else:
                self.send_response({'status': 'error', 'message': 'Error creating account'})

        elif action == 'admin_delete_user':
            if self.role != 'admin':
                self.send_response({'status': 'error', 'message': 'No permission'})
                return

            username = request.get('username')
            if self.database.delete_user(username):
                self.send_response({'status': 'success', 'message': 'User deleted'})
            else:
                self.send_response({'status': 'error', 'message': 'Error deleting user'})

        else:
            self.send_response({'status': 'error', 'message': 'Unknown action'})


def main():
    database = BankDatabase()

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen(5)

    print(f"Banking server running on: {HOST}:{PORT}")
    print("Dummy data:")
    print("  Admin: admin / pass123")
    print("  User: 72612034mRN / qwerty")
    print("  User: 66123983CgB / qwerty")
    print("  User: 80141894kPV / qwerty@safe")

    try:
        while True:
            client_socket, address = server_socket.accept()
            handler = ClientHandler(client_socket, address, database)
            handler.start()

    except KeyboardInterrupt:
        print("\nClosing server...")
    finally:
        server_socket.close()


if __name__ == '__main__':
    main()
