import json
import os
from datetime import datetime
from typing import Optional, Dict
from werkzeug.security import generate_password_hash, check_password_hash
import pyotp


class User:
    def __init__(
        self,
        username: str,
        password_hash: str,
        secret_2fa: str,
        created_at: Optional[str] = None,
        last_login: Optional[str] = None
    ):
        self.username = username
        self.password_hash = password_hash
        self.secret_2fa = secret_2fa
        self.created_at = created_at or datetime.now().isoformat()
        self.last_login = last_login

    def verify_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def verify_2fa(self, token: str) -> bool:
        totp = pyotp.TOTP(self.secret_2fa)
        return totp.verify(token, valid_window=0)

    def generate_2fa_qr(self) -> str:
        totp = pyotp.TOTP(self.secret_2fa)
        return totp.provisioning_uri(name=self.username, issuer_name="SistemaSeguridad")

    def to_dict(self) -> Dict:
        return {
            "username": self.username,
            "password_hash": self.password_hash,
            "secret_2fa": self.secret_2fa,
            "created_at": self.created_at,
            "last_login": self.last_login
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'User':
        return cls(
            username=data["username"],
            password_hash=data["password_hash"],
            secret_2fa=data["secret_2fa"],
            created_at=data.get("created_at"),
            last_login=data.get("last_login")
        )


class UserRepository:
    def __init__(self, storage_path: str = "users.json"):
        self.storage_path = storage_path
        self._users: Dict[str, User] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.storage_path):
            with open(self.storage_path, 'r') as f:
                content = f.read().strip()
                if content:
                    data = json.loads(content)
                    for username, user_data in data.items():
                        self._users[username] = User.from_dict(user_data)

    def _save(self):
        data = {username: user.to_dict() for username, user in self._users.items()}
        with open(self.storage_path, 'w') as f:
            json.dump(data, f, indent=2)

    def create_user(self, username: str, password: str) -> Optional[User]:
        if username in self._users:
            return None
        secret_2fa = pyotp.random_base32()
        password_hash = generate_password_hash(password)
        user = User(username, password_hash, secret_2fa)
        self._users[username] = user
        self._save()
        return user

    def get_user(self, username: str) -> Optional[User]:
        return self._users.get(username)

    def update_last_login(self, username: str):
        if username in self._users:
            self._users[username].last_login = datetime.now().isoformat()
            self._save()

    def user_exists(self, username: str) -> bool:
        return username in self._users
