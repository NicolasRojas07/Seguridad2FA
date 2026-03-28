"""
Sistema Secundario - Autenticador de Respaldo + Verificador de Integridad

Este sistema tiene dos funciones:
1. MOSTRAR CÓDIGOS TOTP: Funciona como autenticador de respaldo
   - El usuario proporciona su secret_2fa del Sistema Principal
   - Puede ver el código TOTP actual (para quienes no tienen smartphone)
   
2. VERIFICAR INTEGRIDAD: Rechaza mensajes alterados
   - Verifica HMAC-SHA256 de mensajes recibidos

Flujo:
┌─────────────────────────────────────────────────────────────┐
│ CÓMO USAR EL SISTEMA COMO AUTENTICADOR DE RESPALDO        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. El usuario se registra en el Sistema Principal          │
│     → Recibe secret_2fa y QR para Google Authenticator     │
│                                                              │
│  2. El usuario también registra en Sistema Secundario       │
│     → Ingresa el mismo secret_2fa del Sistema Principal     │
│     → Puede ver el código TOTP actual sin smartphone        │
│                                                              │
│  3. Login en Sistema Principal                             │
│     → Usa Google Authenticator O el código del Secundario   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
"""

import sys
import os
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify
from flask_cors import CORS
import pyotp
import qrcode
import io
import base64
import time

app = Flask(__name__)
app.secret_key = os.environ.get('SECONDARY_SECRET_KEY', os.urandom(24))
CORS(app)

AUTHENTICATOR_ISSUER = "SistemaSeguridad"


class BackupAuthenticatorStore:
    def __init__(self, storage_path: str = "backup_authenticator.json"):
        self.storage_path = storage_path
        self._accounts = {}
        self._load()

    def _load(self):
        if os.path.exists(self.storage_path):
            with open(self.storage_path, 'r') as f:
                content = f.read().strip()
                if content:
                    self._accounts = json.loads(content)

    def _save(self):
        with open(self.storage_path, 'w') as f:
            json.dump(self._accounts, f, indent=2)

    def register_account(self, username: str, secret: str) -> dict:
        if username in self._accounts:
            self._accounts[username]['secret'] = secret
            self._accounts[username]['updated_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        else:
            self._accounts[username] = {
                'username': username,
                'secret': secret,
                'created_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                'updated_at': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        self._save()
        return self._accounts[username]

    def get_account(self, username: str) -> dict:
        return self._accounts.get(username)

    def get_current_code(self, username: str) -> tuple:
        account = self.get_account(username)
        if not account:
            return None, None, None
        
        totp = pyotp.TOTP(account['secret'])
        code = totp.now()
        remaining = int(totp.interval - (time.time() % totp.interval))
        return code, remaining, account

    def list_accounts(self) -> list:
        return [
            {'username': username, 'created_at': acc['created_at']}
            for username, acc in self._accounts.items()
        ]


auth_store = BackupAuthenticatorStore()


def generate_qr_code(uri: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return base64.b64encode(buffer.getvalue()).decode()


@app.route('/api/authenticator/register', methods=['POST'])
def register_account():
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    secret = (data.get('secret') or '').strip().upper()

    if not username or not secret:
        return jsonify({
            'success': False,
            'message': 'Username y secret son requeridos'
        }), 400

    try:
        totp = pyotp.TOTP(secret)
        totp.now()
    except:
        return jsonify({
            'success': False,
            'message': 'Secret TOTP inválido'
        }), 400

    account = auth_store.register_account(username, secret)
    uri = pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=AUTHENTICATOR_ISSUER)
    qr_base64 = generate_qr_code(uri)
    code, remaining, _ = auth_store.get_current_code(username)

    return jsonify({
        'success': True,
        'message': 'Cuenta de respaldo registrada',
        'data': {
            'username': username,
            'secret': secret,
            'qr_code': f"data:image/png;base64,{qr_base64}",
            'current_code': code,
            'seconds_remaining': remaining
        }
    }), 201


@app.route('/api/authenticator/code/<username>', methods=['GET'])
def get_code(username: str):
    code, remaining, account = auth_store.get_current_code(username)
    
    if not code:
        return jsonify({
            'success': False,
            'message': 'Usuario no registrado'
        }), 404

    return jsonify({
        'success': True,
        'username': username,
        'code': code,
        'seconds_remaining': remaining,
        'secret': account['secret']
    })


@app.route('/api/authenticator/codes', methods=['GET'])
def get_all_codes():
    accounts = auth_store.list_accounts()
    result = []
    for acc in accounts:
        username = acc['username']
        code, remaining, _ = auth_store.get_current_code(username)
        result.append({
            'username': username,
            'code': code,
            'seconds_remaining': remaining
        })
    return jsonify({'success': True, 'count': len(result), 'accounts': result})


@app.route('/api/authenticator/verify', methods=['POST'])
def verify_code():
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    code = data.get('code', '').strip()

    if not username or not code:
        return jsonify({'success': False, 'message': 'Username y code son requeridos'}), 400

    account = auth_store.get_account(username)
    if not account:
        return jsonify({'success': False, 'message': 'Usuario no registrado'}), 404

    totp = pyotp.TOTP(account['secret'])
    is_valid = totp.verify(code, valid_window=0)
    return jsonify({'success': True, 'username': username, 'valid': is_valid})


# INTEGRIDAD DE MENSAJES
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sistema_secundario.receiver.message_handler import MessageStore
from sistema_secundario.receiver.integrity_service import MessageIntegrityService

message_store = MessageStore()
integrity_service = MessageIntegrityService(message_store)


@app.route('/api/receive-message', methods=['POST'])
def receive_message():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'Datos requeridos'}), 400

    message = data.get('message', '')
    message_hash = data.get('hash')  # Puede ser None si se envía sin verificación
    sender = data.get('sender', '')
    
    if not message or not sender:
        return jsonify({'success': False, 'message': 'Datos incompletos'}), 400
    
    # Si hash es None o empty, será tratado como "sin verificación" (rechazado)
    success, response_message, msg_obj = integrity_service.verify_and_store_message(
        content=message, hash_value=message_hash or '', sender=sender
    )
    
    return jsonify({
        'success': success,
        'message': response_message,
        'data': {
            'message_id': msg_obj.message_id,
            'content': msg_obj.content,
            'sender': msg_obj.sender,
            'timestamp': msg_obj.timestamp,
            'verified': msg_obj.verified
        }
    }), 200 if success else 400


@app.route('/api/messages', methods=['GET'])
def get_messages():
    verified_only = request.args.get('verified_only', 'false').lower() == 'true'
    messages = integrity_service.get_message_history(verified_only)
    return jsonify({'success': True, 'count': len(messages), 'messages': messages})


@app.route('/api/status', methods=['GET'])
def status():
    all_msgs = message_store.get_all_messages()
    verified = message_store.get_verified_messages()
    accounts = auth_store.list_accounts()
    return jsonify({
        'success': True,
        'service': 'sistema_secundario',
        'mode': 'autenticador_respaldo',
        'port': 5003,
        'authenticator': {'registered_users': len(accounts)},
        'messages': {
            'total': len(all_msgs),
            'verified': len(verified),
            'rejected': len(all_msgs) - len(verified)
        }
    })


if __name__ == '__main__':
    print("=" * 70)
    print("  SISTEMA SECUNDARIO - Autenticador de Respaldo + Integridad")
    print("=" * 70)
    print("  Puerto: 5003")
    print()
    print("  Para usar como autenticador de respaldo:")
    print("  1. Regístrate en Sistema Principal → obtén secret_2fa")
    print("  2. POST /api/authenticator/register con tu secret_2fa")
    print("  3. GET /api/authenticator/code/<user> → ve el código actual")
    print("=" * 70)
    app.run(port=5003, debug=True)
