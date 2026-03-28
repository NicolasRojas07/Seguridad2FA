from typing import Tuple, Optional, Dict
from datetime import datetime
import json
import os


class Message:
    def __init__(
        self,
        message_id: str,
        content: str,
        sender: str,
        hash_value: str,
        timestamp: Optional[str] = None,
        verified: bool = False
    ):
        self.message_id = message_id
        self.content = content
        self.sender = sender
        self.hash_value = hash_value
        self.timestamp = timestamp or datetime.now().isoformat()
        self.verified = verified

    def to_dict(self) -> Dict:
        return {
            "message_id": self.message_id,
            "content": self.content,
            "sender": self.sender,
            "hash": self.hash_value,
            "timestamp": self.timestamp,
            "verified": self.verified
        }


class MessageStore:
    def __init__(self, storage_path: str = "messages.json"):
        self.storage_path = storage_path
        self._messages: Dict[str, Message] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.storage_path):
            with open(self.storage_path, 'r') as f:
                content = f.read().strip()
                if content:
                    data = json.loads(content)
                    for msg_id, msg_data in data.items():
                        self._messages[msg_id] = Message(
                            message_id=msg_data["message_id"],
                            content=msg_data["content"],
                            sender=msg_data["sender"],
                            hash_value=msg_data["hash"],
                            timestamp=msg_data.get("timestamp"),
                            verified=msg_data.get("verified", False)
                        )

    def _save(self):
        data = {msg_id: msg.to_dict() for msg_id, msg in self._messages.items()}
        with open(self.storage_path, 'w') as f:
            json.dump(data, f, indent=2)

    def add_message(self, message: Message) -> bool:
        self._messages[message.message_id] = message
        self._save()
        return True

    def get_message(self, message_id: str) -> Optional[Message]:
        return self._messages.get(message_id)

    def get_all_messages(self) -> list:
        return [msg.to_dict() for msg in self._messages.values()]

    def get_verified_messages(self) -> list:
        return [msg.to_dict() for msg in self._messages.values() if msg.verified]

    def get_rejected_messages(self) -> list:
        return [msg.to_dict() for msg in self._messages.values() if not msg.verified]
