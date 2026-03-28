"""
Sistema Principal - Servidor de Autenticación con 2FA

Este sistema maneja:
1. Registro y autenticación de usuarios
2. Verificación del segundo factor (TOTP)
3. Envío de mensajes firmados al sistema secundario
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify, session, render_template
from flask_cors import CORS
from sistema_principal.models.user import UserRepository
from sistema_principal.auth.authentication import AuthService, TwoFactorService
from shared.hash_utils import generate_message_signature
import requests
import base64
from io import BytesIO
import qrcode

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.environ.get('PRIMARY_SECRET_KEY', os.urandom(24))
CORS(app, supports_credentials=True)

user_repo = UserRepository()
auth_service = AuthService(user_repo)
two_factor_service = TwoFactorService(user_repo)

SECONDARY_SYSTEM_URL = os.environ.get('SECONDARY_SYSTEM_URL', 'http://localhost:5003')


def _qr_png_base64(data: str) -> str:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    try:
        # Intenta usar PIL si está disponible
        img.save(buf, format="PNG")
    except (TypeError, AttributeError):
        # Si PyPNG, usa save sin format
        try:
            img.save(buf)
        except TypeError:
            # Último intento: busca método .png()
            if hasattr(img, 'png'):
                img.png(buf)
            else:
                raise
    buf.seek(0)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/register', methods=['POST'])
def register():
    """
    Registra un nuevo usuario.
    Genera el secreto 2FA y devuelve el QR para escanear.
    """
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    success, message, user = auth_service.register_user(username, password)

    if not success:
        return jsonify({
            'success': False,
            'message': message
        }), 400

    qr_uri = user.generate_2fa_qr()

    return jsonify({
        'success': True,
        'message': message,
        'user': user.username,
        'data': {
            'secret_2fa': user.secret_2fa,
            'qr_uri': qr_uri,
            'qr_png_base64': _qr_png_base64(qr_uri),
            'instructions': 'Escanea el QR con Google Authenticator'
        }
    }), 201


@app.route('/api/login/step1', methods=['POST'])
def login_step1():
    """
    Paso 1: Verificar username + password.
    """
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    success, message, user = auth_service.verify_credentials(username, password)

    if success:
        session['pending_user'] = username
        return jsonify({
            'success': True,
            'message': 'Credenciales verificadas. Ingrese el código 2FA',
            'require_2fa': True,
            'username': username
        })
    else:
        return jsonify({
            'success': False,
            'message': message,
            'require_2fa': False
        }), 401


@app.route('/api/login/step2', methods=['POST'])
def login_step2():
    """
    Paso 2: Verificar código TOTP.
    """
    if 'pending_user' not in session:
        return jsonify({
            'success': False,
            'message': 'Sesión inválida. Complete el paso 1 primero'
        }), 400

    data = request.get_json()
    token = data.get('token', '').strip()
    username = session['pending_user']

    success, message = two_factor_service.verify_2fa(username, token)

    if success:
        session['authenticated_user'] = username
        session.pop('pending_user', None)
        return jsonify({
            'success': True,
            'message': 'Autenticación 2FA completada exitosamente',
            'user': username
        })
    else:
        return jsonify({
            'success': False,
            'message': message,
            'require_2fa': True
        }), 401


@app.route('/api/2fa/setup/<username>', methods=['GET'])
def get_2fa_setup(username):
    """
    Obtiene la configuración 2FA (QR y clave secreta).
    """
    user = user_repo.get_user(username)
    
    if not user:
        return jsonify({
            'success': False,
            'message': 'Usuario no encontrado'
        }), 404

    qr_uri = user.generate_2fa_qr()

    return jsonify({
        'success': True,
        'username': username,
        'secret_2fa': user.secret_2fa,
        'qr_uri': qr_uri,
        'qr_png_base64': _qr_png_base64(qr_uri)
    })


@app.route('/api/2fa/verify', methods=['POST'])
def verify_2fa():
    """
    Verifica un código 2FA (para testing).
    """
    data = request.get_json()
    username = data.get('username', '').strip()
    token = data.get('token', '').strip()

    success, message = two_factor_service.verify_2fa(username, token)
    return jsonify({'success': success, 'message': message})


@app.route('/api/send-message', methods=['POST'])
def send_message():
    """
    Envía mensaje al sistema secundario con verificación de integridad.
    """
    if 'authenticated_user' not in session:
        return jsonify({
            'success': False,
            'message': 'Debe iniciar sesión primero'
        }), 401

    data = request.get_json()
    message = data.get('message', '')
    skip_verification = data.get('skip_verification', False)

    if not message:
        return jsonify({
            'success': False,
            'message': 'Mensaje requerido'
        }), 400

    sender = session['authenticated_user']
    
    # Si skip_verification es True, enviar sin hash (será rechazado automáticamente)
    if skip_verification:
        message_hash = None
    else:
        message_hash = generate_message_signature(message, sender)

    payload = {
        'message': message,
        'hash': message_hash,
        'sender': sender
    }

    try:
        response = requests.post(
            f"{SECONDARY_SYSTEM_URL}/api/receive-message",
            json=payload,
            timeout=10
        )
        return jsonify(response.json()), response.status_code
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'message': 'Sistema secundario no disponible'
        }), 503


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({
        'success': True,
        'message': 'Sesión cerrada'
    })


@app.route('/api/status', methods=['GET'])
def status():
    return jsonify({
        'authenticated': 'authenticated_user' in session,
        'user': session.get('authenticated_user')
    })


@app.route('/api/secondary/status', methods=['GET'])
def secondary_status():
    try:
        response = requests.get(
            f"{SECONDARY_SYSTEM_URL}/api/status",
            timeout=5
        )
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({
            'success': False,
            'message': 'Sistema secundario no disponible'
        }), 503


if __name__ == '__main__':
    print("=" * 60)
    print("SISTEMA PRINCIPAL - Servidor de Autenticación 2FA")
    print("=" * 60)
    print("Puerto: 5002")
    print()
    print("Flujo de login:")
    print("  1. POST /api/login/step1  (username + password)")
    print("  2. POST /api/login/step2  (token 2FA)")
    print("=" * 60)
    app.run(port=5002, debug=True)
