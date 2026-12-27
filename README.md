<div align="center">

# BranchIQ

### Manage Every Branch. Think Smarter. Grow Faster.

**An Agentic AI-Powered Franchise Management & Business Intelligence Platform**

A centralized platform designed to simplify multi-branch operations, monitor business performance, and turn operational data into actionable insights through specialized AI agents.

<br/>

[**🚀 Live Demo**](https://agentic-ai-franchise-management.vercel.app/) &nbsp; · &nbsp; [**🐛 Report an Issue**](https://github.com/AnkitSharma1103/BranchIQ-Agentic-AI-Franchise-Management-System/issues)

<br/>

![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Vercel](https://img.shields.io/badge/Deployed%20on-Vercel-black?style=for-the-badge&logo=vercel)

<br/>

**Multi-Tenant Architecture · Role-Based Access Control · AI Agents · Business Intelligence**

</div>

> The backend runs on a free tier, so the first request after idle time can take 50 seconds or more.

---

## 📌 Table of Contents

- [Overview](#-overview)
- [The Problem](#-the-problem)
- [Key Features](#-key-features)
- [Role-Based Access Control](#-role-based-access-control)
- [Agentic AI System](#-agentic-ai-system)
- [System Architecture](#-system-architecture)
- [Technology Stack](#-technology-stack)
- [Database Design](#-database-design)
- [Security Architecture](#-security-architecture)
- [Screenshots](#-screenshots)
- [Testing](#-testing)
- [Current Limitations](#-current-limitations)
- [Future Roadmap](#-future-roadmap)
- [Team & Contributions](#-team--contributions)
- [Acknowledgements](#-acknowledgements)

---

## 🚀 Overview

**BranchIQ** is an AI-powered franchise management platform built to help businesses manage multiple branches through a unified digital ecosystem.

As businesses expand, owners need visibility into financial performance, franchise operators need operational control, managers need tools to coordinate their branches, and staff need access to everyday operations. BranchIQ brings these workflows together in one place.

It combines:

- **Franchise Management:** Centralized control over businesses, franchises and branches.
- **Business Operations:** Sales, customers, inventory, employees, attendance and appointments.
- **Business Intelligence:** Performance dashboards, reports and predictive views.
- **Agentic AI Assistance:** Six specialized rule-based agents that answer business questions using authorized data.
- **Access Control:** Multi-tenant data isolation and hierarchical role-based permissions.

> Give business owners complete visibility, franchise operators better control, and employees the tools they need to work efficiently.

---

## 🎯 The Problem

| Business Challenge | BranchIQ's Approach |
|---|---|
| Fragmented operational data | Centralized management workspace |
| Limited branch visibility | Branch-wise dashboards and reporting |
| Inconsistent employee management | Employee and attendance management |
| Inventory tracking difficulties | Centralized inventory management |
| Lack of actionable insights | Business analytics and predictive views |
| Complex information retrieval | Specialized AI business agents |
| Unauthorized data access | Multi-tenant architecture and RBAC |

---

## ✨ Key Features

### 1. Business & Franchise Management

- Business registration with a unique Business ID.
- Email OTP verification during onboarding.
- Multi-branch management.
- Franchise owner and manager assignment.
- Hierarchical access management.

### 2. Business Operations

- Branch, product and inventory management.
- Sales and customer tracking.
- Employee management and attendance.
- Appointment management.

### 3. Business Intelligence & Analytics

- Business and branch performance dashboards.
- Sales analytics and reporting.
- Customer activity insights.
- Sales forecasting.
- Customer churn risk indicators.
- Appointment demand estimation.
- CSV report export.

### 4. AI-Powered Business Assistance

- Natural-language business queries.
- Keyword-based agent routing.
- Permission-aware data retrieval.
- Optional Google Gemini integration with offline fallback.
- Business recommendations and operational insights.

### 5. Notifications

- Alerts for stock, appointments, customers, sales and pending invitations, based on the user's permissions.

---

## 🔐 Role-Based Access Control

| Role | Access Scope | Responsibilities |
|---|---|---|
| Owner | Entire business | Full business control, financial visibility, franchise and team management |
| Franchise Owner | Assigned outlets | Manage assigned outlets, their managers and staff |
| Manager | Assigned branches | Manage branch operations as permitted |
| Staff | Assigned branches | Appointments, customers, inventory, and the Mia and Leo agents |

Authorization is enforced on the backend, not only by hiding controls in the frontend.

---

## 🤖 Agentic AI System

A supervisor routes each question to one of six specialized agents.

| Agent | Specialization | Purpose |
|---|---|---|
| 🟦 Sam | Sales Intelligence | Sales performance and branch comparison |
| 🟩 Max | Customer Intelligence | Customer segments, retention and churn risk |
| 🟨 Mia | Inventory Intelligence | Low stock and reorder suggestions |
| 🟪 Ben | Workforce Intelligence | Staff performance and attendance |
| 🟧 Lily | Business Intelligence | Business scorecard and recommendations |
| 🟥 Leo | Demand Intelligence | Appointment and service demand |

### How It Works

1. A user asks a business question.
2. The supervisor matches keywords and selects an agent.
3. The system checks whether the user is allowed to access the information.
4. The agent reads the relevant authorized data.
5. Google Gemini can optionally write a natural-language answer.
6. If Gemini is unavailable, the offline engine answers.

```mermaid
flowchart TD
    U["User Query"] --> S["AI Supervisor"]
    S --> A["Agent Selection<br/>Sam · Max · Mia · Ben · Lily · Leo"]
    A --> R{"Permission Check"}
    R -->|Unauthorized| X["Access Restricted"]
    R -->|Authorized| D["Authorized Business Data"]
    D --> G{"Gemini Available?"}
    G -->|Yes| AI["Gemini Response"]
    G -->|No| OFF["Offline Response"]
    AI --> OUT["Response to User"]
    OFF --> OUT
```

### AI Safety & Control

The agents are read-only. They explain metrics and suggest actions, but cannot modify inventory, prices, financial records or transactions.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    U["Users"]

    subgraph FRONTEND["Frontend Layer"]
        F["React 18 + Vite"]
        UI["Dashboards and Business Modules"]
    end

    subgraph BACKEND["Backend Layer"]
        API["FastAPI REST API"]
        AUTH["Authentication & Authorization"]
        CORE["Business Logic"]
        ANALYTICS["Analytics & Predictive Views"]
        AGENT["AI Supervisor & Six Agents"]
    end

    subgraph DATA["Data Layer"]
        DB[("PostgreSQL - Neon")]
    end

    subgraph EXTERNAL["External Services"]
        GEMINI["Google Gemini API"]
        EMAIL["Brevo Email Service"]
    end

    U --> F
    F --> UI
    UI -->|"REST API + JWT"| API
    API --> AUTH
    AUTH --> CORE
    AUTH --> ANALYTICS
    AUTH --> AGENT
    CORE --> DB
    ANALYTICS --> DB
    AGENT --> DB
    AGENT -.-> GEMINI
    API --> EMAIL
```

| Component | Platform |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Database | Neon PostgreSQL |
| AI Integration | Google Gemini API |
| Email Service | Brevo |

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Zustand, Recharts |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Pydantic, PyJWT, Argon2id |
| Database | PostgreSQL (Neon), Alembic migrations |
| Services | Google Gemini (optional), Brevo |
| Deployment & Testing | Vercel, Render, Git & GitHub, Pytest |

---

## 🗄️ Database Design

- Relational modeling with **16 application tables**.
- Business-level data isolation and branch-level relationships.
- Composite foreign keys for referential integrity.
- Version-controlled schema migrations with Alembic.

---

## 🛡️ Security Architecture

| Security Mechanism | Implementation |
|---|---|
| Password Security | Argon2id hashing |
| Authentication | Expiring JWT tokens |
| Email Verification | Hashed, time-limited OTPs |
| Login Protection | Throttling after repeated failures |
| Authorization | Server-side role-based access control |
| Tenant Isolation | Business-level data separation |
| Branch Isolation | Branch-level permission checks |
| Database Integrity | Composite foreign-key constraints |

---

## 📸 Screenshots

| Landing Page | Products & Inventory |
|---|---|
| ![Landing Page](docs/screenshots/landing.png) | ![Products](docs/screenshots/products.png) |

| AI Agent Interface | Notifications |
|---|---|
| ![AI Agents](docs/screenshots/agents.png) | ![Notifications](docs/screenshots/notifications.png) |

| Owner Dashboard |
|---|
| ![Owner Dashboard](docs/screenshots/dashboard.png) |

---

## 🧪 Testing

```bash
cd backend
pytest
```

25 backend tests passed in a local test run (December 2026).

---

## ⚠️ Current Limitations

- Analytics use statistical and rule-based methods. No trained machine learning model is deployed.
- Sales forecasts are not yet reliable enough for business decisions.
- Churn risk scores have not been validated.
- The supervisor uses keyword-based routing.
- Recording a sale does not deduct inventory.
- There are no automated frontend, OTP delivery or password recovery tests.
- Tokens cannot yet be revoked on the server.

BranchIQ is an internship project and is not a production-hardened enterprise platform.

---

## 🗺️ Future Roadmap

| Area | Planned Enhancement |
|---|---|
| Machine Learning | Trained models for forecasting and churn |
| AI Agents | Smarter intent recognition and routing |
| Business Intelligence | Advanced cross-branch analytics |
| Inventory | Automatic stock deduction after sales |
| Security | Token revocation and enhanced session controls |
| Testing | Frontend and integration tests |
| Scalability | Performance and production readiness |

---

## 👥 Team & Contributions

### Team A, Batch 5

**Infosys Springboard Virtual Internship 7.0** (8 weeks)

Project: *Agentic AI for Franchise Management System with Performance Monitoring Assistance*

| Team Member | Primary Contributions |
|---|---|
| **Arul M** | UI/UX Design, Frontend Development, Testing & Presentation |
| **Arnav Tomar** | Database Management, Data Science, Predictive Analytics & Documentation |
| **Ankit Sharma** | Backend Development, AI Agent Development, Deployment & DevOps |
| **Chinmayee** | Business & Branch Management, AI Agents & Machine Learning |
| **Jeevan Kumaran B** | Authentication, Security, Reporting & Integrations |

**Project Mentor:** Mahalakshmi Venkatachalam

---

## 🙏 Acknowledgements

We thank **Infosys Springboard** for the opportunity to work on this project, and our mentor and everyone who contributed to BranchIQ.

---

<div align="center">

### BranchIQ

**One Platform. Every Branch. Smarter Decisions.**

Built with React, FastAPI, PostgreSQL and AI.

[🚀 Explore the Live Demo](https://agentic-ai-franchise-management.vercel.app/)

</div>
