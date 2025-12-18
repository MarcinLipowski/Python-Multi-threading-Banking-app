import secrets
import socket
import json
import os
import time
from typing import Optional
import random
import string

#Config
HOST = '127.0.0.1'
PORT = 5555


class BankClient:
    def __init__(self):
        self.socket = None
        self.token = None
        self.username = None
        self.role = None
        self.connected = False

    def connect(self) -> bool:
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((HOST, PORT))
            self.connected = True
            return True
        except Exception as e:
            print(f"Connection error: {e}")
            return False

    def send_request(self, request: dict) -> Optional[dict]:
        try:
            if self.token and request.get('action') != 'login':
                request['token'] = self.token

            data = json.dumps(request)
            self.socket.send(data.encode('utf-8'))

            response = self.socket.recv(4096).decode('utf-8')
            return json.loads(response)

        except Exception as e:
            print(f"Communication error: {e}")
            self.connected = False
            return None

    def login(self, username: str, password: str) -> bool:
        response = self.send_request({'action': 'login', 'username': username, 'password': password})

        if response and response.get('status') == 'success':
            self.token = response.get('token')
            self.username = username
            self.role = response.get('role')
            return True
        return False

    def get_accounts(self) -> list:
        response = self.send_request({'action': 'get_accounts'})

        if response and response.get('status') == 'success':
            return response.get('accounts', [])
        return []

    def transfer(self, from_account: str, to_account: str, amount: float) -> tuple:
        response = self.send_request({'action': 'transfer', 'from_account': from_account, 'to_account': to_account, 'amount': amount})

        if response:
            return response.get('status') == 'success', response.get('message', '')
        return False, 'Communication error'

    def get_transactions(self) -> list:
        response = self.send_request({'action': 'get_transactions'})

        if response and response.get('status') == 'success':
            return response.get('transactions', [])
        return []

    #Admin only
    def admin_get_all_transactions(self) -> list:
        response = self.send_request({'action': 'admin_get_all_transactions'})

        if response and response.get('status') == 'success':
            return response.get('transactions', [])
        return []

    def admin_external_transfer(self, to_account: str, amount: float) -> tuple:
        response = self.send_request({'action': 'admin_external_transfer', 'to_account': to_account, 'amount': amount})

        if response:
            return response.get('status') == 'success', response.get('message', '')
        return False, "Communication error"

    def admin_get_users(self) -> list:
        response = self.send_request({'action': 'admin_get_users'})

        if response and response.get('status') == 'success':
            return response.get('users', [])
        return []

    def admin_get_accounts(self) -> list:
        response = self.send_request({'action': 'admin_get_accounts'})

        if response and response.get('status') == 'success':
            return response.get('accounts', [])
        return []

    def admin_create_user(self, username: str, password: str, role: str = 'user') -> bool:
        response = self.send_request({'action': 'admin_create_user', 'username': username, 'password': password, 'role': role})

        return response and response.get('status') == 'success'

    def admin_create_account(self, account_number: str, owners: list, balance: float = 0.0) -> bool:
        response = self.send_request({'action': 'admin_create_account', 'account_number': account_number, 'owners': owners, 'balance': balance})

        return response and response.get('status') == 'success'

    def admin_delete_user(self, username: str) -> bool:
        response = self.send_request({'action': 'admin_delete_user', 'username': username})

        return response and response.get('status') == 'success'

    def disconnect(self):
        if self.socket:
            self.socket.close()
        self.connected = False


def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')


def print_header(title: str):
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def user_menu(client: BankClient):
    while client.connected:
        clear_screen()
        print_header(f"BANK - User panel: {client.username}")
        print("\n1. My accounts")
        print("2. Transfer")
        print("3. Transaction history")
        print("4. Refresh")
        print("0. Log out")

        choice = input("\nChoose option: ").strip()

        if choice == '1':
            clear_screen()
            print_header("MY ACCOUNTS")
            accounts = client.get_accounts()

            if accounts:
                for acc in accounts:
                    owners_str = ', '.join(acc['owners'])
                    print(f"\nAccount number: {acc['number']}")
                    print(f"Owners: {owners_str}")
                    print(f"Balance: {acc['balance']:.2f} PLN")
                    if len(acc['owners']) > 1:
                        print("  [Shared account]")
            else:
                print("\nNo accounts found")

            input("\nPress Enter...")

        elif choice == '2':
            clear_screen()
            print_header("TRANSFER")

            accounts = client.get_accounts()
            if not accounts:
                print("\nNo accounts found to make transfer")
                input("\nPress Enter...")
                continue

            print("\nYour accounts:")
            for i, acc in enumerate(accounts, 1):
                print(f"{i}. {acc['number']} - Balance: {acc['balance']:.2f} PLN")

            try:
                from_idx = int(input("\nChoose account to make transfer from (numer): ")) - 1
                if from_idx < 0 or from_idx >= len(accounts):
                    print("Invalid account")
                    input("\nPress Enter...")
                    continue

                from_account = accounts[from_idx]['number']
                to_account = input("Destination account number: ").strip()
                amount = float(input("Balance to transfer: "))

                success, message = client.transfer(from_account, to_account, amount)

                print(f"\n{message}")
                if success:
                    print("Transfer successful")
                else:
                    print("Transfer failed")

            except (ValueError, IndexError):
                print("\nInvalid data")

            input("\nPress Enter...")

        elif choice == '3':
            clear_screen()
            print_header("TRANSACTION HISTORY")

            transactions = client.get_transactions()
            if transactions:
                for trans in transactions:
                    print(f"\n{trans['timestamp']}")
                    print(f"  From account: {trans['from']}")
                    print(f"  To account: {trans['to']}")
                    print(f"  Balance: {trans['amount']:.2f} PLN")
                    print(f"  User: {trans['user']}")
            else:
                print("\nNo transactions to show found")

            input("\nPress Enter...")

        elif choice == '4':
            print("\nRefreshing...")
            time.sleep(0.5)

        elif choice == '0':
            print("\nLoging out...")
            client.disconnect()
            break


def admin_menu(client: BankClient):
    while client.connected:
        clear_screen()
        print_header(f"BANK - Admin panel: {client.username}")
        print("\n=== MANAGEMENT ===")
        print("1. List all users")
        print("2. List all accounts")
        print("3. Create new user")
        print("4. Create new account")
        print("5. Delete user")
        print("6. External transfer")
        print("\n=== LOOKUP ===")
        print("7. All transactions history")
        print("8. My accounts (user mode)")
        print("9. Transfer (user mode)")
        print("\n0. Log out")

        choice = input("\nChoose option: ").strip()

        if choice == '1':
            clear_screen()
            print_header("ALL USERS")

            users = client.admin_get_users()
            if users:
                print(f"\n{'Username':<20} {'Role':<10} {'Account number':<15}")
                print("-" * 45)
                for user in users:
                    print(f"{user['username']:<20} {user['role']:<10} {user['accounts_count']:<15}")
            else:
                print("\nNo users found")

            input("\nPress Enter...")

        elif choice == '2':
            clear_screen()
            print_header("ALL ACCOUNTS")

            accounts = client.admin_get_accounts()
            if accounts:
                for acc in accounts:
                    owners_str = ', '.join(acc['owners'])
                    print(f"\nNumber: {acc['number']}")
                    print(f"Owners: {owners_str}")
                    print(f"Balance: {acc['balance']:.2f} PLN")
                    if len(acc['owners']) > 1:
                        print("  [Shared account]")
            else:
                print("\nNo accounts to show found")

            input("\nPress Enter...")

        elif choice == '3':
            clear_screen()
            print_header("CREATE USERS")

            while True:
                num = ''.join(random.choices(string.digits, k=8))
                letters = ''.join(random.choices(string.ascii_letters, k=3))
                username = num + letters
                existing_users = [u['username'] for u in client.admin_get_users()]
                if username not in existing_users:
                    break

            print(f"\nusername: {username}")
            password = input("Password: ").strip()
            #Default = user
            role = input("Role (user/admin) [user]: ").strip() or 'user'

            if client.admin_create_user(username, password, role):
                print("\nUser created successfully")
            else:
                print("\nError creating user")

            input("\nPress Enter...")

        elif choice == '4':
            clear_screen()
            print_header("CREATE ACCOUNT")

            while True:
                account_number = secrets.token_hex(5)
                existing_accounts = [acc['number'] for acc in client.admin_get_accounts()]
                if account_number not in existing_accounts:
                    break

            print(f"\nAccount number: {account_number}")

            all_users = client.admin_get_users()
            print("\nAvailable users:")
            for user in all_users:
                print(f"{user['username']}")

            owners_input = input("Owners (separate by comma): ").strip()
            owners = [o.strip() for o in owners_input.split(',')]

            existing_usernames = [u['username'] for u in all_users]
            invalid_owners = [o for o in owners if o not in existing_usernames]

            if invalid_owners:
                print(f"\nInvalid users as owners: {', '.join(invalid_owners)}")
                input("\nPress Enter...")
                continue

            try:
                balance = float(input("Starting balance [0]: ") or "0")
            except ValueError:
                balance = 0.0

            if client.admin_create_account(account_number, owners, balance):
                print("\nAccount created successfully")
            else:
                print("\nError creating account")

            input("\nPress Enter...")

        elif choice == '5':
            clear_screen()
            print_header("DELETE USER")

            username = input("Username to delete: ").strip()
            confirm = input(f"Confirm '{username}'? (yes/no): ").strip().lower()

            if confirm == 'yes':
                if client.admin_delete_user(username):
                    print("\nUser deleted successfully")
                else:
                    print("\nError deleting user")
            else:
                print("\nAction cancelled")

            input("\nPress Enter...")

        elif choice == '6':
            clear_screen()
            print_header("EXTERNAL TRANSFER")

            accounts = client.admin_get_accounts()
            account_numbers = [acc['number'] for acc in accounts]
            target_acc = input("Enter target account number: ").strip()

            if target_acc not in account_numbers:
                print("\nInvalid account number")
                input("\nPress Enter...")
                continue

            amount = float(input("Enter amount to transfer: "))
            if amount <= 0:
                print("Value must be positive")
                input("\nPress Enter...")
                continue

            try:
                success, message = client.admin_external_transfer(target_acc, amount)

                print(f"\n{message}")
                if success:
                    print("Transfer successful")
                else:
                    print("Transfer failed")

            except (ValueError, IndexError):
                print("\nInvalid data")

            input("\nPress Enter...")

        elif choice == '7':
            clear_screen()
            print_header("ALL TRANSACTIONS")

            transactions = client.admin_get_all_transactions()
            if transactions:
                for trans in transactions:
                    print(f"\n{trans['timestamp']}")
                    print(f"  From: {trans['from']} → Do: {trans['to']}")
                    print(f"  Amount: {trans['amount']:.2f} PLN")
                    print(f"  User: {trans['user']}")
            else:
                print("\nNo transactions to show found")

            input("\nPress Enter...")

        elif choice == '8':
            clear_screen()
            print_header("MY ACCOUNTS")

            accounts = client.get_accounts()
            if accounts:
                for acc in accounts:
                    owners_str = ', '.join(acc['owners'])
                    print(f"\nNumber: {acc['number']}")
                    print(f"Owners: {owners_str}")
                    print(f"Balance: {acc['balance']:.2f} PLN")
            else:
                print("\nNo accounts to show found")

            input("\nPress Enter...")

        elif choice == '9':
            clear_screen()
            print_header("TRANSFER (user mode)")

            accounts = client.get_accounts()
            if not accounts:
                print("\nNo accounts found")
                input("\nPress Enter...")
                continue

            print("\nYour accounts:")
            for i, acc in enumerate(accounts, 1):
                print(f"{i}. {acc['number']} - Balance: {acc['balance']:.2f} PLN")

            try:
                from_idx = int(input("\nChoose account to make transfer form: ")) - 1
                if from_idx < 0 or from_idx >= len(accounts):
                    print("Invalid account")
                    input("\nPress Enter...")
                    continue

                from_account = accounts[from_idx]['number']
                to_account = input("Destination account number: ").strip()
                amount = float(input("Amount: "))

                success, message = client.transfer(from_account, to_account, amount)
                print(f"\n{message}")

            except (ValueError, IndexError):
                print("\nInvalid data")

            input("\nPress Enter...")

        elif choice == '0':
            print("\nLogging out...")
            client.disconnect()
            break


def main():
    clear_screen()
    print_header("BANKING SYSTEM - CLIENT")

    client = BankClient()

    if not client.connect():
        print("\nError connecting to server")
        return

    print("\nConnected to server")
    print("\nDummy data:")
    print("  Admin: admin / pass123")
    print("  User: 72612034mRN / qwerty")
    print("  User: 66123983CgB / qwerty")
    print("  User: 80141894kPV / qwerty@safe")

    while True:
        print("\n" + "=" * 60)
        username = input("Username: ").strip()
        password = input("Password: ").strip()

        if client.login(username, password):
            print(f"\n✓ Logged in as: {username} ({client.role})")
            time.sleep(1)

            if client.role == 'admin':
                admin_menu(client)
            else:
                user_menu(client)

            break
        else:
            print("\nInvalid username or password")
            retry = input("Try again? (y/n): ").strip().lower()
            if retry != 'y':
                break

    client.disconnect()
    print("\nLogged out")

if __name__ == '__main__':
    main()
