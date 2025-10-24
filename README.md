# 🧠 Super Jarvis Cyber-Intelligence Network

A distributed AI-driven cyber-intelligence system for autonomous data gathering, analysis, threat detection, and model fine-tuning.

## 🏗️ System Architecture

Super Jarvis operates as a distributed system with multiple specialized nodes, each running in a containerized environment and communicating securely via VPN.

### Node Types

- **🎯 Orchestrator Node**: Central coordinator (REST APIs, storage, telemetry)
- **📊 Data Node**: ETL, data processing, dataset preparation
- **🛡️ Threat Node**: Network monitoring, anomaly detection
- **🌐 OSINT Node**: Open-source intelligence gathering
- **🤖 Trainer Node**: AI model fine-tuning (Mistral-7B)

### Network Architecture

- VPN Mesh (WireGuard)
- Secure inter-node communication
- Redis message bus
- MinIO object storage
- MongoDB for metadata

## 🚀 Getting Started

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- Git
- Linux/Unix system
- Root/sudo access for VPN setup

### Initial Setup (Orchestrator)

1. Clone the repository:
   ```bash
   git clone https://github.com/GeoAziz/jarvis-cyber-daemon.git
   cd jarvis-cyber-daemon
   ```

2. Create environment file:
   ```bash
   cp .env.example .env
   # Edit .env with your configurations
   ```

3. Bootstrap storage:
   ```bash
   sudo ./scripts/bootstrap_storage.sh
   ```

4. Bootstrap network:
   ```bash
   sudo ./scripts/bootstrap_network.sh
   ```

5. Start services:
   ```bash
   ./scripts/setup_orchestrator.sh
   ```

### Joining the Network (Other Nodes)

1. Clone the repository as above

2. Run the network join script:
   ```bash
   sudo ./scripts/join_network.sh
   # Select your node type when prompted
   ```

3. Send your public key to the orchestrator admin

4. Start your node:
   ```bash
   # Replace <type> with data/threat/osint/trainer
   ./scripts/setup_<type>_node.sh
   ```

## 🗄️ Storage Structure

Base path: `/mnt/jarvis_core/`

- `models/` - AI model weights and configurations
- `datasets/` - Training and analysis datasets
- `minio/` - Object storage (PCAPs, logs, etc.)
- `mongodb/` - Database files
- `redis/` - Message queue data
- `prometheus/` - Metrics storage
- `grafana/` - Dashboard configurations
- `logs/` - Centralized logging

## 🔧 Services

| Service     | Port  | Purpose                    |
|-------------|-------|----------------------------|
| Orchestrator| 8000  | Main API & coordination    |
| MinIO       | 9000  | Object storage            |
| MongoDB     | 27017 | Metadata & results        |
| Redis       | 6379  | Message bus               |
| Prometheus  | 9090  | Metrics collection        |
| Grafana     | 3000  | System monitoring         |

## 🔒 Security

- All nodes connect via WireGuard VPN
- Fixed IP assignments (10.42.0.x range)
- Authentication required for all services
- Encrypted storage and communication
- Regular security audits recommended

## 📝 Development Workflow

1. **Data Collection**
   - OSINT Node gathers intelligence
   - Threat Node captures network data
   - Data stored in MinIO

2. **Processing**
   - Data Node processes raw information
   - Creates structured datasets
   - Prepares training data

3. **Model Training**
   - Trainer Node fine-tunes models
   - Updates shared embeddings
   - Validates results

4. **Analysis & Reporting**
   - Orchestrator coordinates analysis
   - Generates reports and alerts
   - Updates dashboards

## 📊 Monitoring

- System metrics: `http://localhost:9090` (Prometheus)
- Dashboards: `http://localhost:3000` (Grafana)
- Storage browser: `http://localhost:9001` (MinIO Console)
- Node status: `http://localhost:8000/nodes` (Orchestrator API)

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## 📜 License

[MIT License](LICENSE)

## 🌟 Credits

Developed by the Super Jarvis Engineering Team
