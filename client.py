#!/usr/bin/env python3
"""
Cliente CLI interactivo para probar el sistema de seguridad.
Permite realizar todas las operaciones sin necesidad de curl.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import pyotp
import getpass
import time

BASE_URL = "http://localhost:5002"
SECONDARY_URL = "http://localhost:5003"


class SecureClient:
    def __init__(self):
        self.session = requests.Session()
        self.authenticated = False
        self.username = None
        self.secret_2fa = None

    def print_header(self, text):
        print("\n" + "=" * 60)
        print(f"  {text}")
        print("=" * 60)

    def print_success(self, text):
    print(f"OK: {text}")

    def print_error(self, text):
    print(f"ERROR: {text}")

    def register(self):
        self.print_header("REGISTRO DE USUARIO")
        username = input("Nombre de usuario: ").strip()
        password = getpass.getpass("Contraseña: ")
        
        response = self.session.post(f"{BASE_URL}/api/register", json={
            "username": username,
            "password": password
        })
        
        data = response.json()
        if data.get('success'):
            self.username = username
            self.print_success("Usuario registrado exitosamente")
            
            qr_uri = data.get('qr_uri', data.get('2fa_setup', ''))
            if 'secret=' in qr_uri:
                self.secret_2fa = qr_uri.split('secret=')[1].split('&')[0]
                print(f"\nSecret 2FA: {self.secret_2fa}")
                print("   Usa Google Authenticator para escanear el código QR")
            return True
        else:
            self.print_error(data.get('message', 'Error desconocido'))
            return False

    def login(self):
        self.print_header("INICIO DE SESIÓN")
        
        username = input("Nombre de usuario: ").strip()
        password = getpass.getpass("Contraseña: ")
        
        # Paso 1: Credenciales
        response = self.session.post(f"{BASE_URL}/api/login/step1", json={
            "username": username,
            "password": password
        })
        
        data = response.json()
        
        if not data.get('success'):
            self.print_error(data.get('message', 'Error'))
            return False
        
        self.print_success("Credenciales verificadas")
        print("   Ahora ingresa el código de tu autenticador (2FA)")
        
        token = input("Código 2FA: ").strip()
        
        # Paso 2: Token 2FA
        response = self.session.post(f"{BASE_URL}/api/login/step2", json={
            "token": token
        })
        
        data = response.json()
        
        if data.get('success'):
            self.username = username
            self.authenticated = True
            self.print_success("Autenticación de dos factores completada")
            return True
        else:
            self.print_error(data.get('message', 'Error'))
            return False

    def send_message(self):
        if not self.authenticated:
            self.print_error("Debes iniciar sesión primero")
            return

        self.print_header("ENVIAR MENSAJE")
        message = input("Mensaje: ").strip()
        
        if not message:
            self.print_error("El mensaje no puede estar vacío")
            return
        
        response = self.session.post(f"{BASE_URL}/api/send-message", json={
            "message": message
        })
        
        data = response.json()
        
        if data.get('success'):
            self.print_success("Mensaje enviado exitosamente")
            print(f"   ID: {data.get('data', {}).get('message_id', 'N/A')}")
        else:
            self.print_error(data.get('message', 'Error al enviar'))

    def check_messages(self):
        self.print_header("MENSAJES EN SISTEMA SECUNDARIO")
        
        try:
            response = self.session.get(f"{SECONDARY_URL}/api/messages")
            data = response.json()
            
            if data.get('success'):
                messages = data.get('messages', [])
                print(f"\nTotal de mensajes: {len(messages)}")
                
                for msg in messages:
                    status = "VERIFICADO" if msg.get('verified') else "RECHAZADO"
                    print(f"\n  [{status}]")
                    print(f"  De: {msg.get('sender')}")
                    print(f"  Mensaje: {msg.get('content')}")
                    print(f"  Hora: {msg.get('timestamp')}")
            else:
                self.print_error("Error al obtener mensajes")
        except requests.exceptions.ConnectionError:
            self.print_error("Sistema secundario no disponible")

    def show_status(self):
        self.print_header("ESTADO DEL SISTEMA")
        
        # Status principal
        response = self.session.get(f"{BASE_URL}/api/status")
        if response.status_code == 200:
            data = response.json()
            auth = "Autenticado" if data.get('authenticated') else "No autenticado"
            print(f"Sistema Principal: {auth}")
            print(f"Usuario: {data.get('user', 'Ninguno')}")
        
        # Status secundario
        try:
            response = self.session.get(f"{SECONDARY_URL}/api/status")
            if response.status_code == 200:
                data = response.json()
                print(f"\nSistema Secundario:")
                print(f"  Mensajes totales: {data.get('total_messages', 0)}")
                print(f"  Verificados: {data.get('verified_messages', 0)}")
                print(f"  Rechazados: {data.get('rejected_messages', 0)}")
        except:
            print("\nSistema Secundario: No disponible")

    def simulate_attack(self):
        self.print_header("SIMULAR INTERCEPTACIÓN")
        print("Esta prueba envía un mensaje alterado al sistema secundario.\n")
        
        original_msg = input("Mensaje original: ").strip()
        tampered_msg = input("Mensaje alterado: ").strip()
        sender = input("Sender: ").strip()
        
        if not all([original_msg, tampered_msg, sender]):
            self.print_error("Todos los campos son requeridos")
            return
        
        # Generar hash del mensaje original
        import hashlib
        import hmac
        hash_val = hmac.new(
            sender.encode(),
            original_msg.encode(),
            hashlib.sha256
        ).hexdigest()
        
        # Enviar mensaje ALTERADO con hash ORIGINAL
        response = self.session.post(f"{SECONDARY_URL}/api/receive-message", json={
            "message": tampered_msg,
            "hash": hash_val,
            "sender": sender
        })
        
        data = response.json()
        
        if not data.get('success'):
            self.print_success("¡Mensaje alterado RECHAZADO correctamente!")
            print(f"   {data.get('message', '')}")
        else:
            self.print_error("¡ERROR! El mensaje alterado fue aceptado")

    def menu(self):
        while True:
            self.print_header("MENÚ PRINCIPAL")
            print("1. Registrar nuevo usuario")
            print("2. Iniciar sesión")
            print("3. Enviar mensaje")
            print("4. Ver mensajes recibidos")
            print("5. Estado del sistema")
            print("6. Simular ataque (mensaje alterado)")
            print("7. Salir")
            
            choice = input("\nSelecciona una opción: ").strip()
            
            if choice == "1":
                self.register()
            elif choice == "2":
                self.login()
            elif choice == "3":
                self.send_message()
            elif choice == "4":
                self.check_messages()
            elif choice == "5":
                self.show_status()
            elif choice == "6":
                self.simulate_attack()
            elif choice == "7":
                print("\n¡Hasta luego!")
                break
            else:
                self.print_error("Opción inválida")


def main():
    print("\n" + "=" * 60)
    print("  CLIENTE CLI - SISTEMA DE SEGURIDAD 2FA")
    print("=" * 60)
    print("\nEste cliente permite interactuar con el sistema de")
    print("autenticación de dos factores y verificación de")
    print("integridad de mensajes.")
    print("\nPrimero ejecuta:")
    print("  Terminal 1: cd sistema_secundario && python app.py")
    print("  Terminal 2: cd sistema_principal && python app.py")
    
    input("\nPresiona Enter para continuar...")
    
    client = SecureClient()
    client.menu()


if __name__ == '__main__':
    main()
