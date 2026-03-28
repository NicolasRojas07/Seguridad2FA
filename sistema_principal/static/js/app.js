// API URLs
const API_BASE = 'http://localhost:5002';
const SECONDARY_API = 'http://localhost:5003';

// Estado de la aplicación
let appState = {
    authenticated: false,
    user: null,
    pendingUser: null,
    requiresTwoFactor: false
};

// ============ UTILIDADES ============

function showAlert(elementId, message, type = 'info', { allowHtml = false, persist = false } = {}) {
    const alertEl = document.getElementById(elementId);
    if (!alertEl) return;

    const alertClass = `alert alert-${type}`;
    const content = allowHtml ? message : escapeHtml(String(message));
    alertEl.innerHTML = `<div class="${alertClass}">${content}</div>`;
    
    // Auto-hide después de 5 segundos si es success Y no tiene persist=true
    if (type === 'success' && !persist) {
        setTimeout(() => {
            alertEl.innerHTML = '';
        }, 5000);
    }
}

function clearAlerts() {
    ['loginAlert', 'registerAlert', 'twoFactorAlert', 'sendMessageAlert', 'messagesAlert'].forEach(id => {
        document.getElementById(id).innerHTML = '';
    });
}

function switchTab(tabName, button) {
    // Ocultar todos los tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    // Desactivar todos los botones
    document.querySelectorAll('.tab-button').forEach(btn => {
        btn.classList.remove('active');
    });

    // Mostrar tab seleccionado
    const tabEl = document.getElementById(tabName + 'Tab');
    if (tabEl) {
        tabEl.classList.add('active');
    }

    // Activar botón
    button.classList.add('active');
}

function setLoading(buttonId, isLoading) {
    const btn = document.getElementById(buttonId);
    if (!btn) return;

    if (isLoading) {
        btn.disabled = true;
        btn.innerHTML = '<div class="spinner" style="display: inline-block;"></div> Procesando...';
    } else {
        btn.disabled = false;
        btn.innerHTML = btn.dataset.originalText || 'Enviar';
    }
}

// ============ AUTENTICACIÓN ============

async function register() {
    clearAlerts();
    const username = document.getElementById('registerUsername').value.trim();
    const password = document.getElementById('registerPassword').value;

    if (!username || !password) {
        showAlert('registerAlert', 'Por favor completa todos los campos', 'error');
        return;
    }

    if (password.length < 8) {
        showAlert('registerAlert', 'La contraseña debe tener al menos 8 caracteres', 'error');
        return;
    }

    setLoading('registerBtn', true);

    try {
        const response = await fetch(`${API_BASE}/api/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });

        const data = await response.json();

        if (data.success) {
            const qrData = data.data || data;
            
            // Mostrar QR en modal
            if (qrData.qr_png_base64) {
                const qrImg = `<img alt="QR 2FA" src="data:image/png;base64,${qrData.qr_png_base64}" style="max-width: 100%; width: 300px; height: 300px;">`;
                document.getElementById('qrModalBody').innerHTML = qrImg;
                document.getElementById('qrModal').style.display = 'flex';
            }
            
            showAlert('registerAlert', `¡Cuenta creada! ${data.message}`, 'success', { persist: false });
            document.getElementById('registerUsername').value = '';
            document.getElementById('registerPassword').value = '';
            
            setTimeout(() => {
                document.querySelector('[onclick="switchTab(\'login\', this)"]').click();
            }, 3000);
        } else {
            showAlert('registerAlert', data.message || 'Error al registrar', 'error');
        }
    } catch (error) {
        showAlert('registerAlert', `Error: ${error.message}`, 'error');
    } finally {
        setLoading('registerBtn', false);
    }
}

function closeQrModal() {
    document.getElementById('qrModal').style.display = 'none';
}

async function loginStep1() {
    clearAlerts();
    const username = document.getElementById('loginUsername').value.trim();
    const password = document.getElementById('loginPassword').value;

    if (!username || !password) {
        showAlert('loginAlert', 'Por favor completa usuario y contraseña', 'error');
        return;
    }

    setLoading('loginBtn', true);

    try {
        const response = await fetch(`${API_BASE}/api/login/step1`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password }),
            credentials: 'include'
        });

        const data = await response.json();

        if (data.success) {
            appState.pendingUser = username;
            appState.requiresTwoFactor = true;
            
            // Mostrar 2FA
            document.getElementById('twoFactorCard').style.display = 'block';
            document.getElementById('twoFactorCode').focus();
            
            showAlert('twoFactorAlert', 'Ingresa el código de tu aplicación autenticadora', 'info');
        } else {
            showAlert('loginAlert', data.message || 'Error en credenciales', 'error');
        }
    } catch (error) {
        showAlert('loginAlert', `Error: ${error.message}`, 'error');
    } finally {
        setLoading('loginBtn', false);
    }
}

async function loginStep2() {
    clearAlerts();
    const token = document.getElementById('twoFactorCode').value.trim();

    if (!token || token.length !== 6 || isNaN(token)) {
        showAlert('twoFactorAlert', 'Ingresa un código válido de 6 dígitos', 'error');
        return;
    }

    setLoading('twoFactorBtn', true);

    try {
        const response = await fetch(`${API_BASE}/api/login/step2`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token }),
            credentials: 'include'
        });

        const data = await response.json();

        if (data.success) {
            appState.authenticated = true;
            appState.user = data.user;
            
            showAlert('twoFactorAlert', '¡Autenticación exitosa!', 'success');
            
            setTimeout(() => {
                showAuthenticatedUI();
                refreshStatus();
                loadMessages();
            }, 1500);
        } else {
            showAlert('twoFactorAlert', data.message || 'Código inválido', 'error');
        }
    } catch (error) {
        showAlert('twoFactorAlert', `Error: ${error.message}`, 'error');
    } finally {
        setLoading('twoFactorBtn', false);
    }
}

async function logout() {
    try {
        await fetch(`${API_BASE}/api/logout`, {
            method: 'POST',
            credentials: 'include'
        });
    } catch (error) {
        console.error('Error al cerrar sesión:', error);
    }

    appState.authenticated = false;
    appState.user = null;
    showAuthenticationUI();
    clearAlerts();
}

// ============ INTERFACE LOGIC ============

function showAuthenticationUI() {
    document.getElementById('authSection').style.display = 'block';
    document.getElementById('mainSection').style.display = 'none';
    document.getElementById('userInfo').style.display = 'none';
    document.getElementById('noUserInfo').style.display = 'flex';
    
    // Reset forms
    document.getElementById('loginUsername').value = '';
    document.getElementById('loginPassword').value = '';
    document.getElementById('registerUsername').value = '';
    document.getElementById('registerPassword').value = '';
    document.getElementById('twoFactorCode').value = '';
    document.getElementById('twoFactorCard').style.display = 'none';
}

function showAuthenticatedUI() {
    document.getElementById('authSection').style.display = 'none';
    document.getElementById('mainSection').style.display = 'block';
    document.getElementById('userInfo').style.display = 'flex';
    document.getElementById('noUserInfo').style.display = 'none';
    document.getElementById('userName').textContent = appState.user || 'Usuario';
}

// ============ MENSAJES ============

async function sendMessage() {
    clearAlerts();
    const message = document.getElementById('messageContent').value.trim();
    const skipVerification = document.getElementById('skipVerificationCheckbox').checked;

    if (!message) {
        showAlert('sendMessageAlert', 'El mensaje no puede estar vacío', 'error');
        return;
    }

    setLoading('sendBtn', true);

    try {
        const payload = { 
            message,
            skip_verification: skipVerification
        };

        const response = await fetch(`${API_BASE}/api/send-message`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            credentials: 'include'
        });

        const data = await response.json();

        if (data.success) {
            const msg = skipVerification 
                ? 'Mensaje enviado sin verificación (será rechazado)' 
                : 'Mensaje enviado exitosamente';
            showAlert('sendMessageAlert', msg, 'success');
            document.getElementById('messageContent').value = '';
            document.getElementById('skipVerificationCheckbox').checked = false;
            
            setTimeout(() => {
                loadMessages();
                refreshStatus();
            }, 1000);
        } else {
            showAlert('sendMessageAlert', data.message || 'Error al enviar', 'error');
        }
    } catch (error) {
        showAlert('sendMessageAlert', `Error: ${error.message}`, 'error');
    } finally {
        setLoading('sendBtn', false);
    }
}

async function loadMessages() {
    try {
        const response = await fetch(`${SECONDARY_API}/api/messages`, {
            method: 'GET'
        });

        const data = await response.json();

        if (data.success && data.messages) {
            displayMessages(data.messages, false);
            displayMessages(data.messages.filter(m => m.verified), true);
        }
    } catch (error) {
        console.error('Error cargando mensajes:', error);
    }
}

function displayMessages(messages, verifiedOnly) {
    const containerId = verifiedOnly ? 'verifiedList' : 'messagesList';
    const container = document.getElementById(containerId);

    if (!messages || messages.length === 0) {
        container.innerHTML = '<p style="color: var(--text-secondary); text-align: center;">Sin mensajes</p>';
        return;
    }

    let html = '';
    messages.forEach(msg => {
        const timestamp = msg.timestamp ? new Date(msg.timestamp).toLocaleString('es-ES') : '';

        if (verifiedOnly) {
            // Solo verificados, pero mostrando el hash
            html += `
                <div class="message-item">
                    <div class="message-header">
                        <span class="message-sender">${escapeHtml(msg.sender || '')}</span>
                        <span class="message-time">${timestamp}</span>
                    </div>
                    <div class="message-content">${escapeHtml(msg.content || '')}</div>
                    <div class="message-hash">Hash: ${escapeHtml(msg.hash || '')}</div>
                </div>
            `;
            return;
        }

        // Todos: quien envió, mensaje, estado y fecha
        const statusText = msg.verified ? 'Verificado' : 'Rechazado';
        const badge = msg.verified ?
            `<span class="badge badge-success">${statusText}</span>` :
            `<span class="badge badge-error">${statusText}</span>`;

        html += `
            <div class="message-item">
                <div class="message-header">
                    <span class="message-sender">${escapeHtml(msg.sender || '')}</span>
                    <span style="display: flex; gap: 10px; align-items: center;">
                        ${badge}
                        <span class="message-time">${timestamp}</span>
                    </span>
                </div>
                <div class="message-content">${escapeHtml(msg.content || '')}</div>
            </div>
        `;
    });

    container.innerHTML = html;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ============ ESTADO DEL SISTEMA ============

async function refreshStatus() {
    try {
        // Obtener mensajes del secundario
        const response = await fetch(`${SECONDARY_API}/api/messages`);
        const data = await response.json();

        if (!data || !data.success || !Array.isArray(data.messages)) {
            updateMonitorUI({ ok: false });
            return;
        }

        const messages = data.messages;
        const total = messages.length;
        const verified = messages.filter(m => m.verified).length;
        const rejected = total - verified;
        const rate = total > 0 ? (verified / total) : 0;

        updateMonitorUI({
            ok: true,
            total,
            verified,
            rejected,
            verifiedRate: rate
        });
    } catch (error) {
        console.error('Error cargando estado:', error);
        updateMonitorUI({ ok: false });
    }
}

function updateTextIfExists(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function updateMonitorUI({ ok, total = 0, verified = 0, rejected = 0, verifiedRate = 0 }) {
    const nowText = new Date().toLocaleString('es-ES');

    // Nuevo panel
    updateTextIfExists('monitorConnection', ok ? 'Conectado' : 'Sin conexión');
    updateTextIfExists('monitorLastUpdate', nowText);

    updateTextIfExists('metricTotal', ok ? String(total) : '-');
    updateTextIfExists('metricVerified', ok ? String(verified) : '-');
    updateTextIfExists('metricRejected', ok ? String(rejected) : '-');

    const integrityText = ok
        ? (total === 0 ? 'Sin datos' : `${Math.round(verifiedRate * 100)}%`)
        : '-';
    updateTextIfExists('metricIntegrity', integrityText);

    const rateText = ok
        ? (total === 0 ? '0%' : `${Math.round(verifiedRate * 100)}%`)
        : '-';
    updateTextIfExists('metricVerifiedRate', rateText);

    const bar = document.getElementById('verifiedRateBar');
    if (bar) {
        bar.style.width = ok ? `${Math.max(0, Math.min(100, verifiedRate * 100))}%` : '0%';
    }

    // Compatibilidad: si quedaron IDs antiguos, actualizarlos también
    updateTextIfExists('totalMessages', ok ? String(total) : '-');
    updateTextIfExists('verifiedCount', ok ? String(verified) : '-');
    updateTextIfExists('rejectedCount', ok ? String(rejected) : '-');
}

function showAbout() {
    alert('Sistema de Seguridad - 2FA e Integridad\n\n' +
          'Sistema demostrativo de autenticación con dos factores y verificación de integridad de mensajes.\n\n' +
          'Características:\n' +
          '- Autenticación de dos factores (2FA)\n' +
          '- Verificación de integridad mediante HMAC\n' +
          '- Sistema secundario de recepción\n' +
          '- Interfaz moderna y responsive\n\n' +
          '© 2026 - Todos los derechos reservados');
}

// ============ INICIALIZACIÓN ============

document.addEventListener('DOMContentLoaded', () => {
    // Verificar si el usuario ya está autenticado
    checkAuthStatus();

    // Actualizar mensajes y estado cada 5 segundos cuando está autenticado
    setInterval(() => {
        if (appState.authenticated) {
            loadMessages();
            refreshStatus(); // Llamada a refreshStatus para actualizar el panel de estado
        }
    }, 5000);
});

async function checkAuthStatus() {
    try {
        const response = await fetch(`${API_BASE}/api/status`, {
            credentials: 'include'
        });

        const data = await response.json();

        if (data.authenticated) {
            appState.authenticated = true;
            appState.user = data.user;
            showAuthenticatedUI();
            refreshStatus();
            loadMessages();
        } else {
            showAuthenticationUI();
        }
    } catch (error) {
        console.error('Error verificando estado:', error);
        showAuthenticationUI();
    }
}

// ============ SHORTCUTS Y EVENTOS ============

document.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        const activeTab = document.querySelector('.tab-content.active');
        
        // Si estamos en login
        if (activeTab?.id === 'loginTab') {
            loginStep1();
        }
        // Si estamos en 2FA
        else if (activeTab?.id === undefined && document.getElementById('twoFactorCard').style.display !== 'none') {
            loginStep2();
        }
        // Si estamos en registro
        else if (activeTab?.id === 'registerTab') {
            register();
        }
    }
});
