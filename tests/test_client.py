#!/usr/bin/env python3
"""
Cliente de prueba para verificar el sistema de seguridad 2FA.
El sistema secundario ahora funciona como autenticador virtual.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import time
import hashlib
import hmac

BASE_URL = "http://localhost:5002"
SECONDARY_URL = "http://localhost:5003"


def print_test(name, passed, details=""):
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"{status} | {name}")
    if details:
        print(f"       {details}")


def run_tests():
    print("\n" + "=" * 70)
    print("PRUEBAS DE INTEGRACIÓN - SISTEMA 2FA CON AUTENTICADOR VIRTUAL")
    print("=" * 70)

    session = requests.Session()
    username = f"testuser_{int(time.time())}"
    password = "password123"

    print("\n" + "-" * 70)
    print("ESCENARIO 1: Registro de usuario en Sistema Principal")
    print("-" * 70)
    
    resp = session.post(f"{BASE_URL}/api/register", json={
        "username": username,
        "password": password
    })
    data = resp.json()
    print_test("Registro exitoso", data.get('success'), f"Usuario: {username}")
    
    if data.get('success'):
        secret_2fa = data.get('data', {}).get('secret_2fa')
        print(f"       Secret 2FA: {secret_2fa}")

        print("\n" + "-" * 70)
        print("ESCENARIO 2: Registro en Autenticador de Respaldo (Sistema Secundario)")
        print("-" * 70)
        
        resp = session.post(f"{SECONDARY_URL}/api/authenticator/register", json={
            "username": username,
            "secret": secret_2fa
        })
        data = resp.json()
        print_test("Registro en autenticador de respaldo", data.get('success'))
        
        if data.get('success'):
            auth_code = data.get('data', {}).get('current_code')
            print(f"       Código actual: {auth_code}")

    print("\n" + "-" * 70)
    print("ESCENARIO 3: Login con credenciales correctas")
    print("-" * 70)
    
    resp = session.post(f"{BASE_URL}/api/login/step1", json={
        "username": username,
        "password": password
    })
    data = resp.json()
    print_test("Credenciales aceptadas", data.get('success'))

    print("\n" + "-" * 70)
    print("ESCENARIO 4: Login con credenciales incorrectas")
    print("-" * 70)
    
    resp = session.post(f"{BASE_URL}/api/login/step1", json={
        "username": username,
        "password": "wrongpassword"
    })
    data = resp.json()
    print_test("Credenciales rechazadas", not data.get('success'), data.get('message'))

    print("\n" + "-" * 70)
    print("ESCENARIO 5: Login con 2FA incorrecto")
    print("-" * 70)
    
    session2 = requests.Session()
    resp = session2.post(f"{BASE_URL}/api/login/step1", json={
        "username": username,
        "password": password
    })
    
    if resp.json().get('success'):
        resp = session2.post(f"{BASE_URL}/api/login/step2", json={
            "token": "000000"
        })
        data = resp.json()
        print_test("Token 2FA inválido rechazado", not data.get('success'), data.get('message'))

    print("\n" + "-" * 70)
    print("ESCENARIO 6: Login completo exitoso con código del autenticador")
    print("-" * 70)
    
    session3 = requests.Session()
    
    resp = session3.post(f"{BASE_URL}/api/login/step1", json={
        "username": username,
        "password": password
    })
    
    if resp.json().get('success'):
        time.sleep(1)
        resp = session3.get(f"{SECONDARY_URL}/api/authenticator/code/{username}")
        if resp.status_code == 200:
            auth_data = resp.json()
            valid_token = auth_data.get('code')
            
            resp = session3.post(f"{BASE_URL}/api/login/step2", json={
                "token": valid_token
            })
            data = resp.json()
            print_test("Login 2FA exitoso", data.get('success'), f"Token: {valid_token}")

            print("\n" + "-" * 70)
            print("ESCENARIO 7: Envío de mensaje íntegro")
            print("-" * 70)
            
            resp = session3.post(f"{BASE_URL}/api/send-message", json={
                "message": "Mensaje de prueba seguro"
            })
            data = resp.json()
            print_test("Mensaje íntegro aceptado", data.get('success'))

    print("\n" + "-" * 70)
    print("ESCENARIO 8: Mensaje alterado rechazado")
    print("-" * 70)
    
    original_msg = "Mensaje original"
    tampered_msg = "Mensaje ALTERADO por atacante"
    sender = username
    
    hash_val = hmac.new(
        sender.encode(),
        original_msg.encode(),
        hashlib.sha256
    ).hexdigest()
    
    resp = session.post(f"{SECONDARY_URL}/api/receive-message", json={
        "message": tampered_msg,
        "hash": hash_val,
        "sender": sender
    })
    data = resp.json()
    print_test("Mensaje alterado rechazado", not data.get('success'), data.get('message', '')[:50])

    print("\n" + "=" * 70)
    print("RESUMEN")
    print("=" * 70)
    
    resp = session.get(f"{SECONDARY_URL}/api/status")
    if resp.status_code == 200:
        data = resp.json()
        print(f"\nSistema Secundario:")
        print(f"  Modo: {data.get('mode')}")
        print(f"  Usuarios autenticador: {data.get('authenticator', {}).get('registered_users')}")
        print(f"  Mensajes verificados: {data.get('messages', {}).get('verified')}")
        print(f"  Mensajes rechazados: {data.get('messages', {}).get('rejected')}")

    print("\n" + "=" * 70)
    print("PRUEBAS COMPLETADAS")
    print("=" * 70 + "\n")


if __name__ == '__main__':
    run_tests()
