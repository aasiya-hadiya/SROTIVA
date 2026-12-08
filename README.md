# 🏥 SROTIVA
### AI-Powered Healthcare Supply Intelligence Platform

**Keeping Essential Medicines in Motion.**

<p align="center">
  <b>Predict shortages. Prevent wastage. Redistribute smarter. Strengthen healthcare supply chains.</b>
</p>

<p align="center">
  <a href="https://srotiva.onrender.com/">🚀 Live Application</a> 
  <a href="https://github.com/aasiya-hadiya/SROTIVA">📂 GitHub Repository</a>
</p>

---

## 🌍 The Problem

A medicine stockout is more than an inventory issue. It can become a serious healthcare challenge.

Healthcare facilities face difficulties identifying medicines that may run out, managing medicines approaching expiry, and efficiently redistributing available stock across facilities.

Traditional inventory management often reacts to shortages after they occur.

**But what if healthcare facilities could anticipate supply risks before they become critical?**

That is the problem SROTIVA is designed to address.

## 💡 Introducing SROTIVA

SROTIVA is an AI-powered healthcare supply-chain intelligence and decision-support platform built around one important goal:

**Prevent essential medicine stockouts before they happen.**

It brings inventory intelligence, stockout risk analysis, medicine expiry monitoring, resource redistribution, procurement planning, and AI-assisted decision support together in one unified platform.

Instead of treating inventory, procurement, and redistribution as separate activities, SROTIVA connects them into a coordinated supply intelligence workflow.

---

## 🚀 Explore the Live Platform

<p align="center">
  <a href="https://srotiva.onrender.com/">
    <b>🌐 OPEN SROTIVA LIVE APPLICATION</b>
  </a>
</p>

Experience the platform's healthcare supply intelligence dashboard and explore its integrated decision-support capabilities.

---

## 🖥️ Platform Preview

### 01. Intelligent Healthcare Supply Dashboard

The central dashboard provides an overview of medicine availability, inventory health, stockout exposure, expiry trends, and supply-chain indicators.

![SROTIVA Main Dashboard]                                                                                                                                                                                             (<img width="1917" height="1017" alt="Screenshot 2026-12-08 222343" src="https://github.com/user-attachments/assets/67b1815e-bcd6-42be-b92a-2848bb238055" />)

### 02. Supply Intelligence in Action

Explore how SROTIVA identifies inventory risks, highlights redistribution opportunities, and supports smarter healthcare supply decisions.

![SROTIVA Platform Features]                                                                                                                                                                                         (<img width="1917" height="1017" alt="Screenshot 2026-12-08 222402" src="https://github.com/user-attachments/assets/6ebfb94e-e738-45bd-8287-e2b33a757b9d" />)

---

## ⚡ Core Capabilities

### 1. Predictive Stockout Intelligence

Identify medicines at risk of running out before inventory reaches critical levels.

- Average Daily Consumption (ADC) calculations.
- Demand trend detection.
- Days-of-stock remaining.
- Estimated stockout dates.
- Lead-time-aware risk classification.

### 2. Medicine Expiry Intelligence

Reduce avoidable medicine wastage through batch-level expiry monitoring.

- Batch-wise expiry tracking.
- First-Expired-First-Out (FEFO) consumption simulation.
- Projected expiry quantities and wastage values.
- Expiry risk identification.
- Suggested mitigation actions.

### 3. Smart Resource Redistribution

Identify opportunities to redistribute surplus medicines to facilities experiencing shortages.

The redistribution engine considers:

- Donor facility safety-stock requirements.
- Recipient facility demand.
- Remaining medicine shelf life.
- Cold-chain compatibility.
- Transit-time constraints.

It follows a controlled multi-stage workflow:

`PROPOSED → APPROVED → DISPATCHED → RECEIVED`

Approved transfers reserve inventory, and the workflow maintains audit records for operational traceability.

### 4. Intelligent Procurement Planning

Support better procurement decisions using inventory requirements and supply timelines.

- Reorder Point (ROP) calculations.
- Statistical safety-stock calculations.
- Recommended order quantities.
- Pending purchase-order consideration.
- Approved inbound-transfer consideration.
- Supplier lead-time timelines.

### 5. AI Decision Intelligence

An integrated AI assistant powered by the **Google Gemini API**.

It helps users understand platform-generated supply-chain insights and operational calculations.

- Context-grounded explanations.
- Support for understanding inventory risks.
- AI-assisted decision interpretation.
- Deterministic fallback when Gemini is unavailable.

The AI assistant is designed to explain verified platform calculations rather than inventing inventory figures.

### 6. Audit & Reports

Improve operational visibility and traceability.

- Transfer workflow audit logs.
- Procurement records.
- Inventory activity tracking.
- CSV and JSON data exports.

---

## 🧠 Intelligence Behind SROTIVA

SROTIVA combines deterministic forecasting, statistical inventory planning, operational constraints, and generative AI.

| Algorithm / Method | Purpose |
|---|---|
| Average Daily Consumption (ADC) | Estimates medicine consumption rates |
| Moving Average Baseline Forecasting | Establishes a baseline for future demand |
| Demand Trend Detection | Identifies changes in consumption patterns |
| Days-of-Stock Calculation | Estimates remaining inventory coverage |
| Lead-Time-Aware Risk Classification | Identifies stockout exposure |
| Statistical Safety Stock | Accounts for demand variability |
| Reorder Point (ROP) | Identifies when procurement should be initiated |
| FEFO Logic | Prioritizes medicines with earlier expiry dates |
| Constraint-Based Redistribution | Matches surplus inventory with shortages |
| Google Gemini API | Explains verified platform insights |

**Technical transparency:** The current implementation uses deterministic and statistical forecasting methods rather than a trained predictive machine-learning model. A simulated historical dataset is available for experimentation. Google Gemini provides generative AI explanations; it is not the underlying stockout forecasting model.

This approach keeps the platform's calculations explainable and its outputs grounded in application data.

---

## 🏗️ Technology Stack

SROTIVA is built using a modern full-stack architecture combining frontend technologies, backend services, database persistence, analytics, AI integration, and cloud deployment.

### Frontend

| Technology | Usage |
|---|---|
| React | Component-based user interface |
| TypeScript | Type-safe frontend development |
| Tailwind CSS | Responsive styling and UI design |
| Vite | Frontend development and build tooling |
| Recharts | Interactive data visualization |

### Backend

| Technology | Usage |
|---|---|
| Python | Core backend programming |
| FastAPI | REST API development |
| SQLAlchemy 2.0 | Database ORM and persistence |
| Pandas | Data processing |
| NumPy | Numerical and statistical computations |
| Pydantic | Data validation and API schemas |

### Artificial Intelligence & Analytics

| Technology | Usage |
|---|---|
| Google Gemini API | AI-powered decision explanations |
| Deterministic Forecasting | Baseline demand forecasting |
| Moving Average | Consumption baseline calculations |
| Statistical Inventory Algorithms | Safety stock and reorder planning |
| Constraint-Based Logic | Resource redistribution decisions |
| FEFO Algorithm | Medicine expiry management |

### Database & Persistence

| Technology | Usage |
|---|---|
| SQLite | Local development and testing |
| PostgreSQL | Production database |
| Neon | Managed PostgreSQL hosting |
| SQLAlchemy | Database-independent persistence layer |

### Development & Deployment

| Technology | Usage |
|---|---|
| Google Antigravity | AI-powered development environment |
| Git & GitHub | Version control and source-code hosting |
| Render | Application deployment and hosting |
| Docker | Containerization and deployment configuration |
| Pytest | Backend testing |
| Frontend Test Framework | Frontend testing |

---

## 🛠️ Built with Google Antigravity

SROTIVA was developed using **Google Antigravity throughout the development process**, following the hackathon's requirement to use Antigravity.

Antigravity served as the AI-powered development environment throughout the project lifecycle, supporting:

- Frontend development and dashboard implementation.
- Backend API development and integration.
- Database and application architecture implementation.
- Analytics and intelligence workflows.
- Testing, debugging, and iterative improvements.
- Full-stack integration and deployment preparation.

The focus was to build a functional, full-stack healthcare supply intelligence platform rather than just a conceptual prototype.

**Development Environment: Google Antigravity**

---

## 🔄 System Architecture

SROTIVA follows a modular frontend-backend architecture.

```text
                   USER
                    |
                    v
          REACT + TYPESCRIPT
             DASHBOARD
                    |
                    v
             FASTAPI BACKEND
                    |
          +---------+---------+
          |                   |
          v                   v
   INTELLIGENCE ENGINE    AI ASSISTANT
          |               GEMINI API
          |
          v
    SQLALCHEMY DATA LAYER
          |
          v
       POSTGRESQL
        (NEON)
```

### Architecture Highlights

- Modular frontend and backend separation.
- REST API-based communication.
- Database-independent SQLAlchemy repository layer.
- Persistent PostgreSQL storage for production.
- Backend-only AI and database credentials.
- Deterministic fallback when the Gemini service is unavailable.

---

## ☁️ Deployment & Infrastructure

SROTIVA uses cloud infrastructure to make the application accessible beyond the local development environment.

| Service | Purpose |
|---|---|
| Render | Hosting and deployment of the application backend |
| Neon PostgreSQL | Managed production database |
| GitHub | Public source-code repository |
| Google Gemini API | AI decision intelligence |
| Docker | Containerized application deployment |

**Live application:** [Access SROTIVA](https://srotiva.onrender.com/)

Production database persistence uses PostgreSQL rather than relying on temporary local application storage.

---

## 🔐 Security Considerations

- Database credentials are maintained through backend environment variables.
- Gemini API credentials remain on the backend.
- No API keys or database passwords are embedded in frontend code.
- Production persistence uses an external PostgreSQL database.
- The public repository excludes environment files and sensitive credentials.

---

## 📊 Demo Data & Simulation

**Important: This is a simulated demonstration environment.**

All facilities, medicine batches, consumption histories, transfers, and procurement orders are simulated (`is_simulated = true`).

- No real patient information is used.
- No actual hospital inventory is represented.
- No physical medicine transfers take place.
- All cost calculations use INR.

The simulated environment demonstrates how SROTIVA's intelligence and workflow engines can support healthcare supply-chain decisions.

---

## 🧪 Testing & Validation

The project includes backend and frontend testing to validate application functionality.

| Component | Validation |
|---|---|
| Backend | 39 tests passed |
| Frontend | 4 tests passed |
| Frontend Production Build | Successful |
| API Integration | Validated |
| Database & Workflow Logic | Tested |

These are the results from the development validation runs; they should not be interpreted as a guarantee of production uptime.

---

## 🌟 What Makes SROTIVA Different?

SROTIVA focuses on connecting multiple healthcare supply-chain decisions instead of solving only one isolated inventory problem.

### Key Differentiators

**1. Proactive rather than reactive**

Identifies potential stockout risks before they become critical.

**2. Inventory and expiry intelligence together**

Considers both medicine shortages and potential wastage.

**3. Constraint-aware redistribution**

Considers safety stock, shelf life, cold-chain compatibility, and transit time before proposing transfers.

**4. Coordinated procurement planning**

Accounts for pending procurement and approved incoming transfers when calculating order requirements.

**5. Explainable decision support**

Combines deterministic calculations with AI-assisted explanations.

**6. Traceable workflows**

Includes multi-stage transfer management, inventory reservation, and audit logging.

The goal is to help healthcare supply networks move from fragmented inventory monitoring towards coordinated, data-driven supply intelligence.

---

## 🔮 Future Scope

Potential future enhancements include:

- Integration with real hospital inventory management systems.
- Live facility-level inventory synchronization.
- Trained machine-learning demand forecasting models.
- Advanced seasonal and outbreak-driven demand prediction.
- Real-time supplier and logistics integrations.
- Geographical supply-chain visualization.
- IoT-enabled cold-chain monitoring.
- Multi-facility deployment and role-based access controls.

---

## 💻 Local Development Setup

### Prerequisites

- Python
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/aasiya-hadiya/SROTIVA.git
cd SROTIVA
```

### 2. Backend Setup

```bash
cd backend

python -m venv .venv
```

Activate the environment:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
uvicorn app.main:app --reload --port 8000
```

Backend health endpoints:

- `http://localhost:8000/api/v1/health`
- `http://localhost:8000/api/v1/health/db`

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend

npm install
npm run dev
```

### 4. Run Tests

Backend:

```bash
cd backend
pytest
```

Frontend:

```bash
cd frontend
npm test
npm run build
```

---

## 🏆 Hackathon Project

**Challenge:** The Last-Mile Healthcare Crisis: Preventing Essential Medicine Stockouts Before They Happen.

**Project Name:** SROTIVA

**Project Category:** AI-Powered Healthcare Supply Intelligence

**Development Environment:** Google Antigravity

SROTIVA was developed to demonstrate how data-driven forecasting, inventory intelligence, operational workflows, and AI-assisted decision support can contribute to more resilient healthcare supply chains.

The platform brings together multiple stages of healthcare supply management into one unified decision-support system, with the goal of anticipating shortages, reducing avoidable wastage, and improving resource utilization.

---

## 🔗 Project Links

| Resource | Link |
|---|---|
| Live Application | [Explore SROTIVA](https://srotiva.onrender.com/) |
| GitHub Repository | [View Source Code](https://github.com/aasiya-hadiya/SROTIVA) |


---

<p align="center">
  <h2>SROTIVA</h2>
  <b>Keeping Essential Medicines in Motion.</b>
  <br/><br/>
  Anticipate shortages. Reduce wastage. Strengthen healthcare supply chains.
  <br/><br/>
  <i>Built with Google Antigravity.</i>
</p>
