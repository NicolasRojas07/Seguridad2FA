from typing import Optional, Tuple
from sistema_principal.models.user import User, UserRepository
import pyotp


class AuthService:
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository

    def register_user(self, username: str, password: str) -> Tuple[bool, str, Optional[User]]:
        if not username or not password:
            return False, "Usuario y contraseña son requeridos", None
        
        if len(password) < 6:
            return False, "La contraseña debe tener al menos 6 caracteres", None
        
        user = self.user_repository.create_user(username, password)
        if user is None:
            return False, "El usuario ya existe", None
        
        return True, "Usuario registrado exitosamente", user

    def verify_credentials(self, username: str, password: str) -> Tuple[bool, str, Optional[User]]:
        user = self.user_repository.get_user(username)
        
        if user is None:
            return False, "Usuario no encontrado", None
        
        if not user.verify_password(password):
            return False, "Contraseña incorrecta", None
        
        return True, "Credenciales verificadas", user


class TwoFactorService:
    def __init__(self, user_repository: UserRepository):
        self.user_repository = user_repository

    def verify_2fa(self, username: str, token: str) -> Tuple[bool, str]:
        user = self.user_repository.get_user(username)
        
        if user is None:
            return False, "Usuario no encontrado"
        
        if not token:
            return False, "Token requerido"
        
        if user.verify_2fa(token):
            self.user_repository.update_last_login(username)
            return True, "Segundo factor verificado exitosamente"
        
        return False, "Token 2FA inválido"

    def get_2fa_setup(self, username: str) -> Tuple[bool, str, Optional[str]]:
        user = self.user_repository.get_user(username)
        
        if user is None:
            return False, "Usuario no encontrado", None
        
        qr_uri = user.generate_2fa_qr()
        return True, "Configuración 2FA disponible", qr_uri

    def generate_backup_codes(self) -> list:
        codes = []
        for _ in range(10):
            code = pyotp.random_base32()[:8].upper()
            codes.append(code)
        return codes
