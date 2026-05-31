# 💰 RangoTePresta

> Sistema de gestión de préstamos personales flexibles — Plataforma fintech moderna

![RangoTePresta](https://img.shields.io/badge/version-1.0.0-blue?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-green?style=flat-square)
![React](https://img.shields.io/badge/React-18-61dafb?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square)

---

## 📋 Descripción

RangoTePresta es una plataforma full-stack para la administración de préstamos personales sin requisitos complejos. Permite a administradores gestionar clientes, crear préstamos, registrar pagos y generar reportes; y a los clientes ver sus préstamos y cuotas.

**Moneda:** Córdobas Nicaragüenses (C$)  
**Tipos de interés:** Mensual y Semanal  
**Exportación:** Excel y PDF  

---

## 🏗️ Stack Tecnológico

| Capa | Tecnología |
|------|-----------|
| Frontend | React 18, Vite, React Router, Axios, Recharts |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Pydantic |
| Base de datos | PostgreSQL 16 |
| Auth | JWT (Access + Refresh tokens), bcrypt |
| Reportes | openpyxl (Excel), reportlab (PDF) |
| DevOps | Docker, Docker Compose |

---

## 🚀 Inicio Rápido con Docker

### Prerrequisitos
- Docker Desktop instalado y corriendo
- Git

### Pasos

```bash
# 1. Clonar / entrar al directorio
cd Prestamito

# 2. Copiar variables de entorno
cp .env.example .env

# 3. Levantar todos los servicios
docker-compose up --build

# 4. Acceder a la aplicación
# Frontend:  http://localhost:5173
# Backend:   http://localhost:8000
# Swagger:   http://localhost:8000/docs
```

---

## 🔑 Credenciales por Defecto

| Rol | Email | Contraseña |
|-----|-------|-----------|
| Admin | admin@rangotepresta.com | Admin123! |
| Cliente | carlos.martinez@email.com | Cliente123! |
| Cliente | maria.gonzalez@email.com | Cliente123! |

---

## 💻 Desarrollo Local (Sin Docker)

### Backend

```bash
cd backend

# Crear entorno virtual
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Linux/Mac

# Instalar dependencias
pip install -r requirements.txt

# Copiar .env
cp .env.example .env
# Editar .env con tu DATABASE_URL local

# Arrancar servidor
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend

# Instalar dependencias
npm install

# Copiar .env
cp .env.example .env

# Arrancar dev server
npm run dev
```

---

## 📁 Estructura del Proyecto

```
Prestamito/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/  # Endpoints REST
│   │   ├── core/              # Config, seguridad, dependencias
│   │   ├── db/                # Sesión, base, init
│   │   ├── models/            # Modelos SQLAlchemy
│   │   ├── schemas/           # Schemas Pydantic
│   │   ├── services/          # Lógica de negocio
│   │   └── main.py            # App FastAPI
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/               # Cliente Axios + endpoints
│   │   ├── components/        # Componentes reutilizables
│   │   ├── context/           # AuthContext
│   │   ├── pages/             # Páginas admin y cliente
│   │   ├── routes/            # React Router config
│   │   └── utils/             # Helpers de formato
│   ├── Dockerfile
│   └── vite.config.js
├── docker-compose.yml
├── init.sql
└── .env.example
```

---

## 🔌 API Endpoints

| Método | Ruta | Descripción | Rol |
|--------|------|-------------|-----|
| POST | `/api/v1/auth/login` | Login | Público |
| POST | `/api/v1/auth/register` | Registro de cliente | Público |
| POST | `/api/v1/auth/refresh` | Renovar token | Auth |
| GET | `/api/v1/auth/me` | Perfil actual | Auth |
| GET | `/api/v1/clientes` | Listar clientes | Admin |
| POST | `/api/v1/clientes` | Crear cliente | Admin |
| POST | `/api/v1/clientes/{id}/aprobar` | Aprobar cliente | Admin |
| GET | `/api/v1/prestamos` | Listar préstamos | Auth |
| POST | `/api/v1/prestamos` | Crear préstamo | Admin |
| POST | `/api/v1/prestamos/calcular` | Calcular préstamo | Auth |
| GET | `/api/v1/cuotas/prestamo/{id}` | Cuotas de préstamo | Auth |
| POST | `/api/v1/pagos` | Registrar pago | Admin |
| GET | `/api/v1/reportes/dashboard` | Dashboard stats | Admin |
| GET | `/api/v1/reportes/morosos` | Clientes morosos | Admin |
| GET | `/api/v1/reportes/exportar/pagos/excel` | Export Excel | Admin |
| GET | `/api/v1/reportes/exportar/morosos/pdf` | Export PDF | Admin |

**Documentación interactiva:** http://localhost:8000/docs

---

## 🔐 Seguridad

- Contraseñas hasheadas con **bcrypt** (passlib)
- **JWT** Access Token (60 min) + Refresh Token (7 días)
- Verificación de rol en cada endpoint protegido
- **CORS** configurado para dominios específicos
- **Rate limiting** básico con slowapi
- Variables sensibles en `.env` (nunca en código)

---

## 📊 Reglas de Negocio

- Al crear un préstamo → cuotas generadas automáticamente
- Fórmula de interés simple: `Total = Monto + (Monto × Tasa × Cuotas)`
- Cuotas con fecha vencida → marcadas como `VENCIDA` automáticamente
- Todas las cuotas pagadas → préstamo cambia a `PAGADO`
- Alguna cuota vencida → préstamo cambia a `ATRASADO`

---

## 📦 Variables de Entorno

Copia `.env.example` → `.env` y configura los valores.

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | URL de PostgreSQL |
| `SECRET_KEY` | Clave JWT (mín. 32 chars en producción) |
| `ADMIN_EMAIL` | Email del admin inicial |
| `ADMIN_PASSWORD` | Contraseña del admin inicial |
| `CURRENCY_SYMBOL` | Símbolo de moneda (C$) |

---

## 🛠️ Comandos Útiles

```bash
# Ver logs de todos los servicios
docker-compose logs -f

# Reiniciar solo el backend
docker-compose restart backend

# Conectar a la BD directamente
docker-compose exec postgres psql -U prestamito_user -d prestamito_db

# Reconstruir imágenes
docker-compose up --build --force-recreate
```

---

## 📄 Licencia

MIT — Uso libre con atribución.
