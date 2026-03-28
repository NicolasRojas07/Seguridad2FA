import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import pyotp
from shared.hash_utils import (
    generate_hash, verify_hash,
    generate_message_signature, verify_message_signature,
    generate_secure_token
)
from sistema_principal.models.user import User, UserRepository
from sistema_principal.auth.authentication import AuthService, TwoFactorService
from sistema_secundario.receiver.message_handler import Message, MessageStore
from sistema_secundario.receiver.integrity_service import MessageIntegrityService
import tempfile
import os


class TestHashUtils:
    def test_generate_hash(self):
        message = "Hola Mundo"
        hash1 = generate_hash(message)
        hash2 = generate_hash(message)
        assert hash1 == hash2
        assert len(hash1) == 64

    def test_verify_hash_valid(self):
        message = "Mensaje de prueba"
        hash_value = generate_hash(message)
        assert verify_hash(message, hash_value) is True

    def test_verify_hash_invalid(self):
        message = "Mensaje original"
        hash_value = generate_hash(message)
        assert verify_hash("Mensaje alterado", hash_value) is False

    def test_generate_secure_token(self):
        token1 = generate_secure_token()
        token2 = generate_secure_token()
        assert token1 != token2
        assert len(token1) == 64


class TestUserModel:
    def test_user_creation(self):
        user = User(
            username="testuser",
            password_hash="hash123",
            secret_2fa="JBSWY3DPEHPK3PXP"
        )
        assert user.username == "testuser"
        assert user.verify_2fa("123456") is False

    def test_user_2fa_verification(self):
        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret)
        token = totp.now()
        
        user = User("test", "hash", secret)
        assert user.verify_2fa(token) is True


class TestAuthService:
    def setup_method(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.json')
        self.temp_file.close()
        self.repo = UserRepository(self.temp_file.name)
        self.auth_service = AuthService(self.repo)

    def teardown_method(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_register_user_success(self):
        success, msg, user = self.auth_service.register_user("nuevo", "password123")
        assert success is True
        assert user is not None
        assert user.username == "nuevo"

    def test_register_user_duplicate(self):
        self.auth_service.register_user("existente", "pass")
        success, msg, user = self.auth_service.register_user("existente", "pass")
        assert success is False

    def test_verify_credentials_valid(self):
        self.auth_service.register_user("valido", "password123")
        success, msg, user = self.auth_service.verify_credentials("valido", "password123")
        assert success is True

    def test_verify_credentials_invalid_password(self):
        self.auth_service.register_user("user", "password123")
        success, msg, user = self.auth_service.verify_credentials("user", "wrongpass")
        assert success is False

    def test_verify_credentials_user_not_found(self):
        success, msg, user = self.auth_service.verify_credentials("noexiste", "pass")
        assert success is False


class TestTwoFactorService:
    def setup_method(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.json')
        self.temp_file.close()
        self.repo = UserRepository(self.temp_file.name)
        self.auth_service = AuthService(self.repo)
        self.two_factor_service = TwoFactorService(self.repo)

    def teardown_method(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_verify_2fa_valid_token(self):
        success, _, user = self.auth_service.register_user("test2fa", "password123")
        token = pyotp.TOTP(user.secret_2fa).now()
        
        success, msg = self.two_factor_service.verify_2fa("test2fa", token)
        assert success is True

    def test_verify_2fa_invalid_token(self):
        success, _, user = self.auth_service.register_user("test2fa2", "password123")
        
        success, msg = self.two_factor_service.verify_2fa("test2fa2", "000000")
        assert success is False


class TestMessageIntegrity:
    def setup_method(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.json')
        self.temp_file.close()
        self.store = MessageStore(self.temp_file.name)
        self.service = MessageIntegrityService(self.store)

    def teardown_method(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_verify_valid_message(self):
        content = "Mensaje integro"
        sender = "usuario1"
        hash_value = generate_message_signature(content, sender)
        
        success, msg, message = self.service.verify_and_store_message(content, hash_value, sender)
        assert success is True
        assert message.verified is True

    def test_verify_tampered_message(self):
        original_content = "Mensaje original"
        tampered_content = "Mensaje alterado"
        sender = "usuario1"
        hash_value = generate_message_signature(original_content, sender)
        
        success, msg, message = self.service.verify_and_store_message(tampered_content, hash_value, sender)
        assert success is False
        assert message.verified is False

    def test_get_message_history(self):
        content = "Test"
        hash_val = generate_message_signature(content, "sender")
        self.service.verify_and_store_message(content, hash_val, "sender")
        
        messages = self.service.get_message_history()
        assert len(messages) >= 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
