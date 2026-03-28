from typing import Tuple
from shared.hash_utils import verify_message_signature
from sistema_secundario.receiver.message_handler import Message, MessageStore
import secrets


class MessageIntegrityService:
    def __init__(self, message_store: MessageStore):
        self.message_store = message_store

    def verify_and_store_message(
        self,
        content: str,
        hash_value: str,
        sender: str
    ) -> Tuple[bool, str, Message]:
        is_valid = verify_message_signature(content, hash_value, sender)
        
        message_id = secrets.token_hex(16)
        
        if is_valid:
            message = Message(
                message_id=message_id,
                content=content,
                sender=sender,
                hash_value=hash_value,
                verified=True
            )
            self.message_store.add_message(message)
            return True, "Mensaje verificado y almacenado correctamente", message
        else:
            message = Message(
                message_id=message_id,
                content=content,
                sender=sender,
                hash_value=hash_value,
                verified=False
            )
            self.message_store.add_message(message)
            return False, "ERROR: La integridad del mensaje ha sido comprometida. Mensaje rechazado.", message

    def get_message_history(self, verified_only: bool = False) -> list:
        if verified_only:
            return self.message_store.get_verified_messages()
        return self.message_store.get_all_messages()
