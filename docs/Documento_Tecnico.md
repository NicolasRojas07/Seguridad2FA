# DOCUMENTO TÉCNICO
## Sistema de Seguridad con Autenticación de Dos Factores (2FA) y Verificación de Integridad de Mensajes

---

## 1. INTRODUCCIÓN

### 1.1 Contexto del Proyecto

En el panorama actual de seguridad informática, las organizaciones enfrentan amenazas cada vez más sofisticadas que comprometen la confidencialidad e integridad de sus sistemas. Este proyecto surge como respuesta a dos riesgos críticos identificados:

1. **Acceso indebido**: Autenticación tradicional con solo usuario y contraseña es vulnerable a ataques de fuerza bruta, phishing y filtración de credenciales.---

## 8. MONITOR DEL SISTEMA

### 8.1 Descripción

El Monitor del Sistema proporciona visualización en tiempo real del estado de integridad de mensajes y conectividad entre sistemas. Se actualiza automáticamente cada 5 segundos consumiendo el endpoint `/api/messages` del sistema secundario.

### 8.2 Componentes del Monitor

```
┌─────────────────────────────────────────────────────────┐
│              MONITOR DEL SISTEMA                        │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Origen de datos: Sistema secundario                   │
│  Conexión: ✓ Ok                                        │
│  Última actualización: 2026-03-27 14:32:15             │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │ Métricas:                                       │   │
│  │ • Total: 42          • Verificados: 35         │   │
│  │ • Rechazados: 7      • Integridad: 83.33%      │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  Tasa de verificación: ███████░░░ 83.33%               │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 8.3 Flujo de Actualización

```
Frontend (app.js)
    │
    ├─> setInterval(refreshStatus, 5000)
    │
    ├─> fetch(/api/messages) del Sistema Secundario
    │
    ├─> Procesar datos:
    │   • total = cantidad de mensajes
    │   • verified = suma de verified: true
    │   • rejected = suma de verified: false
    │   • verifiedRate = (verified / total) * 100
    │
    └─> updateMonitorUI({
            ok: true/false,
            total: int,
            verified: int,
            rejected: int,
            verifiedRate: float
        })
```

### 8.4 Implementación en Frontend

**Función: `refreshStatus()` (app.js)**

```javascript
async function refreshStatus() {
    try {
        const response = await fetch('http://localhost:5003/api/messages');
        const data = await response.json();
        
        if (!data.success) {
            updateMonitorUI({ ok: false });
            return;
        }
        
        // Calcular métricas
        const total = data.messages.length;
        const verified = data.messages.filter(m => m.verified).length;
        const rejected = total - verified;
        const verifiedRate = total > 0 ? (verified / total) * 100 : 0;
        
        updateMonitorUI({
            ok: true,
            total: total,
            verified: verified,
            rejected: rejected,
            verifiedRate: verifiedRate.toFixed(2)
        });
    } catch (error) {
        console.error('Error actualizando monitor:', error);
        updateMonitorUI({ ok: false });
    }
}
```

**Función: `updateMonitorUI()` (app.js)**

```javascript
function updateMonitorUI(data) {
    const timestamp = new Date().toLocaleString('es-ES');
    
    document.getElementById('monitorConnection').textContent = 
        data.ok ? '✓ Conectado' : '✗ Desconectado';
    
    document.getElementById('monitorLastUpdate').textContent = timestamp;
    document.getElementById('metricTotal').textContent = data.total || '-';
    document.getElementById('metricVerified').textContent = data.verified || '-';
    document.getElementById('metricRejected').textContent = data.rejected || '-';
    document.getElementById('metricIntegrity').textContent = 
        data.ok ? `${data.verifiedRate}%` : '-';
    
    document.getElementById('metricVerifiedRate').textContent = 
        data.ok ? `${data.verifiedRate}%` : '-';
    
    document.getElementById('verifiedRateBar').style.width = 
        data.ok ? `${data.verifiedRate}%` : '0%';
}
```

### 8.5 Casos de Uso

| Escenario | Resultado esperado |
|-----------|-------------------|
| Sistema secundario caído | Conexión: ✗ Desconectado, todas métricas: - |
| 5 mensajes, todos verificados | Integridad: 100%, barra 100% verde |
| 10 mensajes, 7 verificados | Integridad: 70%, barra 70% verde |
| 1 mensaje sin verificación | Verificados: n, Rechazados: 1 |
| Auto-actualización cada 5s | Timestamp cambia automáticamente |

---

## 9. LIMITACIONES Y CONSIDERACIONES

### 9.1 Limitaciones Actuales

1. **Almacenamiento**: JSON no es adecuado para producción
2. **Sesiones**: En memoria, no escala horizontalmente
3. **Tokens**: Sin mecanismo de refresh
4. **Rate limiting**: Sin protección contra fuerza brutaración de mensajes**: La comunicación entre sistemas puede ser interceptada y modificada por atacantes (ataques man-in-the-middle).

### 1.2 Objetivos

- Implementar un sistema de autenticación de dos factores (2FA) robusto
- Desarrollar un mecanismo de verificación de integridad de mensajes
- Demostrar decisiones arquitectónicas y análisis de trade-offs
- Proporcionar evidencia funcional de los mecanismos de seguridad

---

## 2. ARQUITECTURA DEL SISTEMA

### 2.1 Vista General

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         ARQUITECTURA DEL SISTEMA                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│    ┌───────────────────────┐              ┌───────────────────────┐    │
│    │   SISTEMA PRINCIPAL   │              │   SISTEMA SECUNDARIO   │    │
│    │       (Puerto 5002)   │              │      (Puerto 5003)      │    │
│    │                       │              │                         │    │
│    │  ┌─────────────────┐  │   HTTP/JSON  │  ┌─────────────────┐   │    │
│    │  │  Auth Module    │  │──────────────│  │  Receiver Module │   │    │
│    │  │  ┌───────────┐  │  │              │  │  ┌───────────┐   │   │    │
│    │  │  │ Auth Svc  │  │  │              │  │  │ Integrity│   │   │    │
│    │  │  └───────────┘  │  │              │  │  │ Service  │   │   │    │
│    │  │  ┌───────────┐  │  │              │  │  └───────────┘   │   │    │
│    │  │  │  2FA Svc  │  │  │              │  │  ┌───────────┐   │   │    │
│    │  │  └───────────┘  │  │              │  │  │  Message  │   │   │    │
│    │  └─────────────────┘  │              │  │  │  Store   │   │   │    │
│    │          │            │              │  │  └───────────┘   │   │    │
│    │  ┌─────────────────┐  │              │  └─────────────────┘   │    │
│    │  │    User Model   │  │              │           │            │    │
│    │  │    Repository   │  │              │  ┌─────────────────┐   │    │
│    │  └─────────────────┘  │              │  │   Message Model │   │    │
│    └───────────────────────┘              │  └─────────────────┘   │    │
│                                           └───────────────────────┘    │
│                                                                          │
│    ┌──────────────────────────────────────────────────────────────────┐  │
│    │                    SHARED UTILITIES                              │  │
│    │  ┌──────────────────────────────────────────────────────────┐   │  │
│    │  │                    hash_utils.py                          │   │  │
│    │  │  • SHA-256: Generación de huellas de mensaje             │   │  │
│    │  │  • HMAC-SHA256: Firmas digitales con clave compartida     │   │  │
│    │  │  • secrets.token_hex: Generación de tokens seguros        │   │  │
│    │  └──────────────────────────────────────────────────────────┘   │  │
│    └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Diagrama de Flujo de Autenticación

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    FLUJO DE AUTENTICACIÓN 2FA                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   USUARIO              SISTEMA PRINCIPAL         SISTEMA SECUNDARIO      │
│      │                        │                        │                │
│      │  1. POST /register     │                        │                │
│      │───────────────────────>│                        │                │
│      │                        │  Crear usuario         │                │
│      │                        │  Generar secret_2fa   │                │
│      │  Respuesta + QR URI    │                        │                │
│      │<───────────────────────│                        │                │
│      │                        │                        │                │
│      │  2. POST /login/step1  │                        │                │
│      │  (username, password)  │                        │                │
│      │───────────────────────>│                        │                │
│      │                        │  Verificar password    │                │
│      │  {require_2fa: true}   │  Guardar en sesión      │                │
│      │<───────────────────────│                        │                │
│      │                        │                        │                │
│      │  3. POST /login/step2  │                        │                │
│      │  (token TOTP)          │                        │                │
│      │───────────────────────>│                        │                │
│      │                        │  Verificar TOTP        │                │
│      │  {success: true}       │  Marcar autenticado    │                │
│      │<───────────────────────│                        │                │
│      │                        │                        │                │
│      │           ACCESO PERMITIDO                      │                │
│      │                        │                        │                │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.3 Diagrama de Flujo de Mensajería con Integridad

```
┌─────────────────────────────────────────────────────────────────────────┐
│              FLUJO DE MENSAJERÍA CON VERIFICACIÓN DE INTEGRIDAD         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   SISTEMA PRINCIPAL              SISTEMA SECUNDARIO                      │
│          │                              │                                │
│          │  1. Crear mensaje            │                                │
│          │  "Hola mundo"                │                                │
│          │                              │                                │
│          │  2. Generar firma            │                                │
│          │  HMAC-SHA256(                │                                │
│          │    "Hola mundo",             │                                │
│          │    username)                 │                                │
│          │  = a7b3c9d2...               │                                │
│          │                              │                                │
│          │  3. POST /receive-message    │                                │
│          │  {                           │                                │
│          │    message: "Hola mundo",    │                                │
│          │    hash: "a7b3c9d2...",      │                                │
│          │    sender: username         │                                │
│          │  }                           │                                │
│          │─────────────────────────────>│                                │
│          │                              │                                │
│          │                              │  4. Recalcular firma           │
│          │                              │  HMAC-SHA256(                  │
│          │                              │    "Hola mundo",               │
│          │                              │    username)                   │
│          │                              │                                │
│          │                              │  5. Comparar firmas            │
│          │                              │  (tiempo constante)           │
│          │                              │                                │
│          │                              │  6. Almacenar mensaje          │
│          │                              │  verified: true/false          │
│          │                              │                                │
│          │  {success: true/false}       │                                │
│          │<─────────────────────────────│                                │
│          │                              │                                │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. IMPLEMENTACIÓN

### 3.1 Módulo de Autenticación

#### Clase User (`sistema_principal/models/user.py`)

```python
class User:
    - username: str
    - password_hash: str (PBKDF2-SHA256)
    - secret_2fa: str (Base32)
    - created_at: datetime
    - last_login: datetime
```

**Métodos**:
- `verify_password(password)`: Verifica contraseña contra hash almacenado
- `verify_2fa(token)`: Verifica token TOTP con ventana de tolerancia
- `generate_2fa_qr()`: Genera URI para código QR

#### Clase AuthService (`sistema_principal/auth/authentication.py`)

Responsable de:
- Registro de usuarios
- Verificación de credenciales (primer factor)

#### Clase TwoFactorService (`sistema_principal/auth/authentication.py`)

Responsable de:
- Verificación de tokens TOTP (segundo factor)
- Generación de códigos de respaldo

### 3.2 Módulo de Comunicación

#### Clase MessageIntegrityService (`sistema_secundario/receiver/integrity_service.py`)

```python
def verify_and_store_message(content, hash_value, sender):
    # 1. Verificar firma usando HMAC
    is_valid = verify_message_signature(content, hash_value, sender)
    
    # 2. Crear mensaje con estado de verificación
    message = Message(verified=is_valid)
    
    # 3. Almacenar independientemente del resultado
    store.add_message(message)
    
    return is_valid, message
```

### 3.3 Utilidades de Seguridad (`shared/hash_utils.py`)

```python
def generate_hash(message: str) -> str:
    """Genera SHA-256 del mensaje"""
    return hashlib.sha256(message.encode()).hexdigest()

def generate_message_signature(message: str, secret_key: str) -> str:
    """Genera HMAC-SHA256 con clave secreta"""
    return hmac.new(
        secret_key.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()

def verify_message_signature(message: str, signature: str, secret_key: str) -> bool:
    """Verifica firma en tiempo constante"""
    return hmac.compare_digest(expected, signature)
```

---

## 4. DECISIONES ARQUITECTÓNICAS

### 4.1 Selección de TOTP vs SMS para 2FA

| Criterio | TOTP | SMS |
|----------|------|-----|
| Seguridad | Alta (RFC 6238) | Media (vulnerable a SIM swap) |
| Costo | Bajo (solo app) | Alto (SMS por mensaje) |
|离线支持| Sí | No (requiere señal) |
| Experiencia de usuario | Requiere app | Familiar |

**Decisión**: TOTP (Google Authenticator compatible)

**Justificación**: 
- Estándar abierto (RFC 6238)
- No зависимость de red celular
- Más seguro contra ataques de interceptación
- Amplia compatibilidad (Google, Microsoft, Authy)

### 4.2 HMAC vs Hash Simple para Integridad

| Criterio | HMAC | Hash Simple (SHA-256) |
|----------|------|------------------------|
| Resistencia a preimagen | Alta | Alta |
| Resistencia a colisiones | Alta | Alta |
| Clave secreta requerida | Sí | No |
| Protección contra modificación | Sí | No |

**Decisión**: HMAC-SHA256

**Justificación**:
- Un hash simple permitiría a un atacante:
  1. Interceptar mensaje
  2. Calcular hash del mensaje modificado
  3. Enviar mensaje + hash falso
- HMAC requiere conocer la clave secreta, imposible sin acceso al sistema

### 4.3 Almacenamiento: JSON vs Base de Datos

| Criterio | JSON | SQLite | PostgreSQL |
|----------|------|--------|------------|
| Complejidad | Mínima | Baja | Alta |
| Portabilidad | Alta | Media | Baja |
| Concurrencia | Mala | Buena | Excelente |
| Escalabilidad | < 10K registros | < 100K | Ilimitado |

**Decisión**: JSON para desarrollo/pruebas

**Justificación**:
- Proyecto académico con alcance limitado
- Fácil de inspectar y depurar
- Sin configuración adicional
- Trade-off: No recomendado para producción

### 4.4 Separación de Módulos

```
┌─────────────────────────────────────────────────────────────┐
│                 PRINCIPIO DE RESPONSABILIDAD ÚNICA          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Módulo              Responsabilidad                        │
│  ───────────────────────────────────────────────────────── │
│  AuthService         - Validación de credenciales           │
│  TwoFactorService    - Verificación TOTP exclusivamente     │
│  MessageIntegrity    - Verificación de integridad           │
│  MessageHandler      - Almacenamiento de mensajes           │
│                                                              │
│  BENEFICIOS:                                                   │
│  • Testing unitario más sencillo                            │
│  • Mantenimiento independiente                              │
│  • Reutilización en otros contextos                         │
│  •清晰划分de responsabilidades                              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 5. ANÁLISIS DE TRADE-OFFS

### 5.1 Seguridad vs Usabilidad

| Mecanismo | Seguridad | Usabilidad | Trade-off |
|-----------|-----------|------------|-----------|
| Solo contraseña | Baja | Alta | No |
| 2FA obligatorio | Alta | Media | Aceptable |
| 3FA | Muy Alta | Baja | Excesivo |

**Conclusión**: 2FA proporciona equilibrio óptimo para la mayoría de aplicaciones.

### 5.2 Performance vs Seguridad

```
Operación                    Tiempo de procesamiento
───────────────────────────────────────────────────
SHA-256 hash                 ~0.001 ms
HMAC-SHA256                  ~0.002 ms
TOTP verify                  ~0.05 ms
Password hash (PBKDF2)       ~50 ms
```

**Trade-off**: 
- PBKDF2 es lento intencionalmente (resistencia a fuerza bruta)
- HMAC es rápido pero seguro
- Aceptable para sistemas con bajo volumen de transacciones

### 5.3 Complejidad vs Mantenibilidad

| Enfoque | Complejidad | Mantenibilidad |
|---------|-------------|----------------|
| Monolito | Baja | Baja (con el tiempo) |
| Modular (nuestro) | Media | Alta |

---

## 6. ESCENARIOS DE PRUEBA

### 6.1 Escenario: Registro Exitoso

```
Input:
  username: "usuario1"
  password: "password123"

Proceso:
  1. Validar que username no existe
  2. Generar secret_2fa aleatorio (Base32)
  3. Hashear password con PBKDF2
  4. Crear usuario en repositorio

Output esperado:
  {
    "success": true,
    "message": "Usuario registrado exitosamente",
    "2fa_setup": "otpauth://totp/..."
  }
```

### 6.2 Escenario: Login con 2FA Correcto

```
Input:
  username: "usuario1"
  password: "password123"
  token: "123456" (generado por Google Authenticator)

Proceso:
  Step 1:
    1. Buscar usuario
    2. Verificar password
    3. Si válido, guardar en sesión y responder {require_2fa: true}
  
  Step 2:
    1. Obtener usuario de sesión
    2. Verificar token contra secret_2fa (TOTP con ventana=1)
    3. Si válido, marcar como autenticado

Output esperado:
  {
    "success": true,
    "message": "Autenticación de dos factores completada exitosamente"
  }
```

### 6.3 Escenario: Credenciales Incorrectas

```
Input:
  username: "usuario1"
  password: "wrongpassword"

Proceso:
  1. Buscar usuario → encontrado
  2. Verificar password → fallido
  3. No se solicita 2FA

Output esperado:
  {
    "success": false,
    "message": "Contraseña incorrecta",
    "require_2fa": false
  }
```

### 6.4 Escenario: Token 2FA Inválido

```
Input:
  token: "000000"

Proceso:
  1. Obtener usuario de sesión
  2. Verificar token TOTP
  3. Token no coincide con secret_2fa

Output esperado:
  {
    "success": false,
    "message": "Token 2FA inválido"
  }
```

### 6.5 Escenario: Mensaje Íntegro

```
Input:
  message: "Transferencia: $1000 a cuenta 1234"
  hash: HMAC-SHA256(message, sender)

Proceso:
  1. Sistema secundario recibe mensaje
  2. Recalcula HMAC con clave del sender
  3. Compara en tiempo constante
  4. Verificación exitosa

Output esperado:
  {
    "success": true,
    "message": "Mensaje verificado y almacenado correctamente",
    "data": {
      "verified": true,
      ...
    }
  }
```

### 6.6 Escenario: Mensaje Alterado

```
Input:
  message: "Transferencia: $9999 a cuenta HACKED"  (alterado)
  hash: HMAC-SHA256("Transferencia: $1000...", sender)  (hash original)

Proceso:
  1. Sistema secundario recibe mensaje
  2. Recalcula HMAC → resultado diferente
  3. Compara → no coincide
  4. Mensaje RECHAZADO

Output esperado:
  {
    "success": false,
    "message": "ERROR: La integridad del mensaje ha sido comprometida",
    "data": {
      "verified": false,
      ...
    }
  }
```

### 6.7 Escenario: Mensaje Sin Verificación (Demo)

```
Input:
  message: "Prueba sin verificación"
  skip_verification: true  (checkbox marcado en frontend)
  hash: null

Proceso:
  1. Frontend marca checkbox "Enviar sin verificación"
  2. Backend salta la generación de HMAC
  3. Sistema secundario recibe hash=null
  4. Verifica HMAC → falla (null no es válido)
  5. Mensaje almacenado como RECHAZADO

Output esperado:
  {
    "success": true,
    "message": "Mensaje almacenado (sin verificación)",
    "data": {
      "verified": false,  // Marcado como rechazado
      "content": "Prueba sin verificación",
      "hash": null
    }
  }

Utilidad: Permite demostrar el mecanismo de verificación de integridad sin necesidad de interceptar y modificar mensajes en tránsito.
```

---

## 7. EVIDENCIAS DE FUNCIONAMIENTO

### 7.1 Registro de Usuario

```json
POST /api/register
{
  "username": "testuser",
  "password": "password123"
}

Response (201):
{
  "success": true,
  "message": "Usuario registrado exitosamente",
  "user": "testuser",
  "2fa_setup": "otpauth://totp/SistemaSeguridad:testuser?secret=JBSWY3DPEHPK3PXP&issuer=SistemaSeguridad"
}
```

### 7.2 Login Paso 1 (Credenciales)

```json
POST /api/login/step1
{
  "username": "testuser",
  "password": "password123"
}

Response (200):
{
  "success": true,
  "message": "Credenciales verificadas. Ingrese el código 2FA",
  "require_2fa": true
}
```

### 7.3 Login Paso 2 (2FA)

```json
POST /api/login/step2
{
  "token": "384521"
}

Response (200):
{
  "success": true,
  "message": "Autenticación de dos factores completada exitosamente",
  "user": "testuser"
}
```

### 7.4 Mensaje Íntegro

```json
POST /api/receive-message (Sistema Secundario)
{
  "message": "Datos sensibles",
  "hash": "a1b2c3d4...",
  "sender": "testuser"
}

Response (200):
{
  "success": true,
  "message": "Mensaje verificado y almacenado correctamente",
  "data": {
    "verified": true
  }
}
```

### 7.5 Mensaje Rechazado

```json
POST /api/receive-message
{
  "message": "Datos alterados por atacante",
  "hash": "hash_invalido",
  "sender": "testuser"
}

Response (400):
{
  "success": false,
  "message": "ERROR: La integridad del mensaje ha sido comprometida. Mensaje rechazado.",
  "data": {
    "verified": false
  }
}
```

---

## 8. LIMITACIONES Y TRABAJO FUTURO

### 8.1 Limitaciones Actuales

1. **Almacenamiento**: JSON no es adecuado para producción
2. **Sesiones**: En memoria, no escala horizontalmente
3. **Tokens**: Sin mecanismo de refresh
4. **Rate limiting**: Sin protección contra fuerza bruta

### 9.2 Recomendaciones para Producción

1. **Base de datos**: PostgreSQL con conexión SSL
2. **Sesiones**: Redis para distributed sessions
3. **2FA backup**: Códigos de recuperación encriptados
4. **Rate limiting**: Implementar con Redis o similar
5. **Logging**: Registro de intentos de autenticación
6. **HTTPS**: Obligatorio en producción

---

## 10. CONCLUSIONES

Este proyecto demuestra la implementación efectiva de:

1. **Autenticación de dos factores (2FA)**: Utilizando TOTP (RFC 6238) con Google Authenticator
2. **Verificación de integridad**: HMAC-SHA256 para garantizar que los mensajes no han sido alterados
3. **Monitoreo en tiempo real**: Panel interactivo que muestra métricas de integridad
4. **Arquitectura modular**: Separación clara de responsabilidades
5. **Trade-offs documentados**: Decisiones fundamentadas con análisis de pros/contras

Los escenarios obligatorios fueron implementados y verificados:
- Credenciales y 2FA correctos -> acceso permitido
- Credenciales incorrectas -> acceso denegado
- 2FA incorrecto -> acceso denegado
- Mensaje íntegro -> aceptado y mostrado en monitor
- Mensaje alterado -> rechazado y contabilizado en monitor
- Mensaje sin verificación -> rechazado como demostración

---

## 11. REFERENCIAS

1. RFC 6238 - TOTP: Time-Based One-Time Password Algorithm
2. RFC 2104 - HMAC: Keyed-Hashing for Message Authentication
3. OWASP Authentication Cheat Sheet
4. Flask Security Best Practices
5. PyOTP Library Documentation
