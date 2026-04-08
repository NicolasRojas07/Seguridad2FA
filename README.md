# Sistema de Seguridad con Autenticación de Dos Factores (2FA) y Verificación de Integridad

## Descripción

Este proyecto implementa un sistema de seguridad completo con autenticación de dos pasos y verificación de integridad de mensajes, desarrollado como parte del curso de Ingeniería de Software II.

## Arquitectura

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         ARQUITECTURA DEL SISTEMA                        │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────────────┐              ┌──────────────────────┐         │
│  │   SISTEMA PRINCIPAL  │              │  SISTEMA SECUNDARIO  │         │
│  │   Puerto: 5002       │              │   Puerto: 5003       │         │
│  │                      │              │                      │         │
│  │  ┌────────────────┐  │              │  ┌────────────────┐  │         │
│  │  │ Auth Service   │  │              │  │Backup Auth     │  │         │
│  │  │ - Registro     │  │              │  │ - Muestra COD  │  │         │
│  │  │ - Login Step1  │  │              │  │ - QR backup    │  │         │
│  │  └────────────────┘  │              │  └────────────────┘  │         │
│  │         │            │              │          │           │         │
│  │  ┌────────────────┐  │              │  ┌────────────────┐  │         │
│  │  │ 2FA Service    │  │              │  │Integrity Svc   │  │         │
│  │  │ - Verificar    │  │──────────────│  │ - Verificar    │  │         │
│  │  │   TOTP         │  │  Mensajes    │  │   HMAC-SHA256  │  │         │
│  │  └────────────────┘  │  firmados    │  └────────────────┘  │         │
│  │                      │              │                      │         │
│  │  ┌────────────────┐  │              │  ┌────────────────┐  │         │
│  │  │ User Repository│  │              │  │ Message Store  │  │         │
│  │  │ (JSON)         │  │              │  │ (JSON)         │  │         │
│  │  └────────────────┘  │              │  └────────────────┘  │         │
│  └──────────────────────┘              └──────────────────────┘         │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Flujo del Sistema 2FA

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    FLUJO: AUTENTICACIÓN DE DOS PASOS                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  1. Registro en Sistema Principal                                       │
│     POST /api/register → {username, password}                           │
│     → Genera secret_2fa (TOTP)                                          │
│     → Devuelve QR para Google Authenticator                             │
│                                                                         │
│  2. Registro en Sistema Secundario (Opcional - Respaldo)                │
│     POST /api/authenticator/register → {username, secret_2fa}           │
│     → Permite ver códigos TOTP sin smartphone                           │
│                                                                         │
│  3. Login Paso 1: Credenciales                                          │
│     POST /api/login/step1 → {username, password}                        │
│     → Verifica password                                                 │
│     → Pide código 2FA                                                   │
│                                                                         │
│  4. Login Paso 2: Segundo Factor                                        │
│     POST /api/login/step2 → {token}                                     │ 
│     → Verifica código TOTP                                              │
│     → Acceso concedido                                                  │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

## Requisitos

- Python 3.8+
- Flask 3.0.0
- PyOTP 2.9.0
- QRCode 7.4.2
- Werkzeug 3.0.1
- Requests 2.31.0
- Pytest 7.4.3

## Instalación

```bash
pip install -r requirements.txt
```

## Ejecución

### Terminal 1 - Sistema Secundario
```bash
cd sistema_secundario
python app.py
```

### Terminal 2 - Sistema Principal
```bash
cd sistema_principal
python app.py
```

### Ejecutar Pruebas
```bash
pytest tests/test_security.py -v
python tests/test_client.py
```

## Endpoints API

### Sistema Principal (Puerto 5002)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/register` | Registrar usuario + generar 2FA |
| POST | `/api/login/step1` | Verificar credenciales |
| POST | `/api/login/step2` | Verificar token 2FA |
| GET | `/api/2fa/setup/<username>` | Obtener QR 2FA |
| POST | `/api/send-message` | Enviar mensaje firmado |
| GET | `/api/status` | Estado de sesión |

### Sistema Secundario (Puerto 5003)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/authenticator/register` | Registrar cuenta de respaldo |
| GET | `/api/authenticator/code/<user>` | Ver código TOTP actual |
| GET | `/api/authenticator/codes` | Todos los códigos |
| POST | `/api/receive-message` | Recibir mensaje (verifica HMAC) |
| GET | `/api/messages` | Ver mensajes |
| GET | `/api/status` | Estado del sistema |

## Features Principales

### 1. Autenticación 2FA con QR Modal

- **Registro**: Genera automáticamente un secret TOTP
- **QR en Modal**: Código QR en modal fullscreen (position: fixed)
- **Escaneo**: Compatible con Google Authenticator, Authy, Microsoft Authenticator
- **Persistencia**: Modal persiste al hacer scroll (z-index: 2000)
- **Cierre**: Click en overlay oscuro o botón "Cerrar"

### 2. Envío de Mensajes

**Con Verificación (por defecto)**
- El mensaje se firma automáticamente con HMAC-SHA256
- El sistema secundario verifica la firma
- Si es válida → Almacenado como "Verificado"

**Sin Verificación (demo/prueba)**
- El usuario puede marcar el checkbox "Enviar sin verificación"
- El mensaje se envía sin firma HMAC
- El sistema secundario lo rechaza automáticamente → "Rechazado"
- Útil para demostrar el mecanismo de integridad

### 3. Monitor del Sistema

El panel inferior muestra en tiempo real:
- **Conexión**: Estado de conectividad con el sistema secundario (✓ Ok / ✗ Error)
- **Última actualización**: Timestamp del último refresco (auto-actualiza cada 5s)
- **Total**: Cantidad total de mensajes recibidos
- **Verificados**: Mensajes con integridad HMAC confirmada
- **Rechazados**: Mensajes con integridad comprometida o sin firma
- **Integridad**: Porcentaje de mensajes verificados exitosamente
- **Tasa de verificación**: Barra visual del porcentaje (verde progresivo)

Los datos se obtienen directamente del endpoint `/api/messages` del sistema secundario.

### Monitor del Sistema

El panel inferior muestra en tiempo real:
- **Conexión**: Estado de conectividad con el sistema secundario
- **Última actualización**: Timestamp del último refresco (cada 5 segundos)
- **Total**: Cantidad total de mensajes
- **Verificados**: Mensajes con integridad confirmada
- **Rechazados**: Mensajes con integridad comprometida
- **Integridad**: Porcentaje de mensajes verificados
- **Tasa de verificación**: Barra visual del porcentaje

## Escenarios de Prueba

### Escenario 1: Registro Completo
```bash
# Registro en Sistema Principal
curl -X POST http://localhost:5002/api/register \
  -H "Content-Type: application/json" \
  -d '{"username": "usuario1", "password": "password123"}'

# Registro en Sistema Secundario (autenticador de respaldo)
curl -X POST http://localhost:5003/api/authenticator/register \
  -H "Content-Type: application/json" \
  -d '{"username": "usuario1", "secret": "SECRET_DEL_PRINCIPAL"}'
```

### Escenario 2: Login con 2FA (Google Authenticator)
```bash
# Paso 1: Credenciales
curl -X POST http://localhost:5002/api/login/step1 \
  -H "Content-Type: application/json" \
  -d '{"username": "usuario1", "password": "password123"}'

# Paso 2: Token del Authenticator
curl -X POST http://localhost:5002/api/login/step2 \
  -H "Content-Type: application/json" \
  -d '{"token": "123456"}'
```

### Escenario 3: Login con 2FA (Sistema Secundario como respaldo)
```bash
# Obtener código del Sistema Secundario
curl http://localhost:5003/api/authenticator/code/usuario1

# Usar ese código en el login
curl -X POST http://localhost:5002/api/login/step2 \
  -H "Content-Type: application/json" \
  -d '{"token": "CODIGO_DEL_SECUNDARIO"}'
```

### Escenario 4: Credenciales Incorrectas
```bash
curl -X POST http://localhost:5002/api/login/step1 \
  -H "Content-Type: application/json" \
  -d '{"username": "usuario1", "password": "malacontra"}'
# {"success": false, "message": "Contraseña incorrecta"}
```

### Escenario 5: Token 2FA Inválido
```bash
curl -X POST http://localhost:5002/api/login/step2 \
  -H "Content-Type: application/json" \
  -d '{"token": "000000"}'
# {"success": false, "message": "Token 2FA inválido"}
```

### Escenario 6: Mensaje Íntegro
```bash
# Solo usuarios autenticados pueden enviar
curl -X POST http://localhost:5002/api/send-message \
  -H "Content-Type: application/json" \
  -d '{"message": "Mensaje seguro"}'
# {"success": true, "verified": true}
```

### Escenario 7: Mensaje Alterado (Rechazado)
```bash
curl -X POST http://localhost:5003/api/receive-message \
  -H "Content-Type: application/json" \
  -d '{"message": "ALTERADO", "hash": "hash_original", "sender": "user"}'
# {"success": false, "verified": false}
```

## Decisiones Arquitectónicas

### 1. Sistema Secundario como Autenticador de Respaldo

El sistema secundario tiene dos funciones:

**a) Autenticador de respaldo:**
- El usuario registra su `secret_2fa` del Sistema Principal
- Puede ver el código TOTP actual sin necesidad de smartphone
- Alternativa para usuarios sin acceso a Google Authenticator

**b) Verificador de integridad:**
- Recibe mensajes firmados con HMAC-SHA256
- Verifica que los mensajes no fueron alterados
- Almacena todos los mensajes (verificados y rechazados)

### 2. Separación de Responsabilidades

| Módulo | Responsabilidad |
|--------|----------------|
| AuthService | Validación de credenciales |
| TwoFactorService | Verificación TOTP exclusivamente |
| BackupAuthenticator | Mostrar códigos TOTP |
| IntegrityService | Verificación HMAC |

### 3. Seguridad

- **Contraseñas**: PBKDF2 (Werkzeug)
- **2FA**: TOTP (RFC 6238), compatible con Google Authenticator
- **Integridad**: HMAC-SHA256
- **Sesiones**: Tokens seguros en memoria

## Trade-offs

| Decisión | Ventaja | Desventaja |
|----------|---------|------------|
| JSON vs DB | Simple, portable | Limitado para producción |
| TOTP vs SMS | Más seguro, sin costo | Requiere smartphone |
| HMAC vs Hash | Resistente a ataques | Más procesamiento |
| Autenticador de respaldo | Accesible para todos | Requiere registro adicional |

## Autores

Proyecto desarrollado para el curso de Ingeniería de Software II
Modalidad: Grupos de 3 estudiantes
