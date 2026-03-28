#!/bin/bash

# Script para ejecutar ambos sistemas

echo "============================================"
echo "  Sistema de Seguridad - 2FA e Integridad"
echo "============================================"
echo ""

# Colores
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Variables de integración (para el flujo "dispositivo/correo" del sistema secundario)
export PRIMARY_SYSTEM_URL="${PRIMARY_SYSTEM_URL:-http://localhost:5002}"
export INTERNAL_API_KEY="${INTERNAL_API_KEY:-dev-internal-key}"

# Verificar Python
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 no está instalado"
    exit 1
fi

# Matar procesos antiguos
echo "Limpiando procesos antiguos..."
for PORT in 5002 5003; do
    PID_LIST=$(lsof -ti tcp:$PORT 2>/dev/null)
    if [ -n "$PID_LIST" ]; then
        echo "Liberando puerto $PORT (PID(s): $PID_LIST)"
        kill -9 $PID_LIST 2>/dev/null || true
    fi
done
sleep 1

# Instalar dependencias si es necesario
if [ ! -f "venv/bin/activate" ]; then
    echo "Creando entorno virtual..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
else
    source venv/bin/activate
    pip install -q -r requirements.txt
fi

# Función para limpiar procesos al salir
cleanup() {
    echo ""
    echo "Deteniendo servidores..."
    kill $SERVER1_PID $SERVER2_PID 2>/dev/null
    exit 0
}

trap cleanup SIGINT SIGTERM

# Iniciar Sistema Secundario
echo -e "${BLUE}[1/2]${NC} Iniciando Sistema Secundario (Puerto 5003)..."
cd sistema_secundario
python app.py &
SERVER2_PID=$!
cd ..
sleep 2

# Iniciar Sistema Principal
echo -e "${GREEN}[2/2]${NC} Iniciando Sistema Principal (Puerto 5002)..."
cd sistema_principal
python app.py &
SERVER1_PID=$!
cd ..
sleep 2

echo ""
echo "============================================"
echo "  Ambos servidores están activos"
echo "============================================"
echo ""
echo "Sistema Principal:   http://localhost:5002"
echo "Sistema Secundario: http://localhost:5003"
echo ""
echo "============================================"

# Mantener script corriendo
wait
