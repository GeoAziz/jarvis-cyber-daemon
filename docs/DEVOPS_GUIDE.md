# 🛠 DevOps Engineer Guide

## Role Overview
As a DevOps engineer in the Super Jarvis project, you are responsible for:
- System infrastructure setup and maintenance
- Network configuration and security
- Container orchestration
- Monitoring and logging
- Storage system management

## Quick Start

### 1. Initial System Setup
```bash
# 1. Clone the repository
git clone https://github.com/GeoAziz/jarvis-cyber-daemon.git
cd jarvis-cyber-daemon

# 2. Configure environment
cp .env.example .env
# Edit .env with your configurations
```

### 2. Scripts You'll Use

#### Bootstrap Scripts (`/scripts/bootstrap/`)
1. **Complete System Bootstrap**
   ```bash
   ./scripts/bootstrap/bootstrap_all.sh
   ```
   - Initializes entire infrastructure
   - Sets up Docker networks
   - Starts all core services
   - Configures storage systems

2. **Storage Bootstrap**
   ```bash
   ./scripts/bootstrap/bootstrap_storage.sh
   ```
   - Initializes MinIO
   - Sets up MongoDB
   - Configures Redis
   - Creates required volumes

3. **Network Bootstrap**
   ```bash
   ./scripts/bootstrap/bootstrap_network.sh
   ```
   - Configures WireGuard VPN
   - Sets up Docker networks
   - Configures network security

#### Orchestrator Setup
```bash
./scripts/setup/setup_orchestrator.sh
```
- Deploys central orchestration node
- Configures API endpoints
- Sets up monitoring

#### Maintenance Scripts
```bash
./scripts/reorganize_codebase.sh  # Maintain project structure
```

## Infrastructure Components

### 1. Storage Systems
- **MinIO** (Object Storage)
  - Port: 9000 (API), 9001 (Console)
  - Path: `/mnt/jarvis_core/minio`
  - Used for: Model storage, datasets, PCAPs

- **MongoDB** (Metadata Storage)
  - Port: 27017
  - Path: `/mnt/jarvis_core/mongodb`
  - Used for: Node metadata, analysis results

- **Redis** (Message Bus)
  - Port: 6379
  - Path: `/mnt/jarvis_core/redis`
  - Used for: Inter-node communication

### 2. Monitoring Stack
- **Prometheus**
  - Port: 9090
  - Path: `/mnt/jarvis_core/prometheus`
  - Metrics collection and storage

- **Grafana**
  - Port: 3000
  - Path: `/mnt/jarvis_core/grafana`
  - Dashboards and visualization

### 3. Network Configuration
- VPN Network: 10.42.0.0/24
- Node IP Assignments:
  - Orchestrator: 10.42.0.1
  - Data Node: 10.42.0.2
  - Threat Node: 10.42.0.3
  - OSINT Node: 10.42.0.4
  - Trainer Node: 10.42.0.5

## Common Tasks

### Adding a New Node
1. Generate WireGuard keys:
   ```bash
   wg genkey | tee private.key | wg pubkey > public.key
   ```

2. Add to WireGuard config:
   ```bash
   sudo ./scripts/join_network.sh
   # Follow the prompts
   ```

### Monitoring System Health
1. Check node status:
   ```bash
   curl http://localhost:8000/health
   ```

2. View logs:
   ```bash
   docker-compose logs -f [service_name]
   ```

3. Check metrics:
   - Prometheus: http://localhost:9090
   - Grafana: http://localhost:3000

### Storage Management
1. MinIO maintenance:
   ```bash
   mc admin info minio
   mc admin heal minio
   ```

2. MongoDB backup:
   ```bash
   mongodump --uri="mongodb://jarvis:password@localhost:27017"
   ```

## Troubleshooting Guide

### Network Issues
1. Check VPN status:
   ```bash
   sudo wg show
   ```

2. Verify Docker networks:
   ```bash
   docker network ls
   docker network inspect jarvis_net
   ```

### Storage Issues
1. MinIO issues:
   ```bash
   mc admin console minio  # Check console logs
   mc admin trace minio    # Trace API calls
   ```

2. MongoDB issues:
   ```bash
   mongosh --eval "db.adminCommand('serverStatus')"
   ```

### Container Issues
1. Check container status:
   ```bash
   docker-compose ps
   docker-compose logs -f [service_name]
   ```

2. Restart services:
   ```bash
   docker-compose restart [service_name]
   ```

## Security Best Practices

### 1. Access Control
- Use strong passwords in `.env`
- Regularly rotate credentials
- Implement least privilege access

### 2. Network Security
- Keep WireGuard updated
- Monitor VPN connections
- Regular security audits

### 3. Container Security
- Regular image updates
- Scan for vulnerabilities
- Monitor container logs

## Maintenance Schedule

### Daily
- Monitor system health
- Check service logs
- Verify backups

### Weekly
- Security updates
- Performance analysis
- Storage cleanup

### Monthly
- Full system audit
- Credential rotation
- Backup verification

## Metrics & Alerts

### Key Metrics to Monitor
1. Node Health
   - CPU/Memory usage
   - Disk space
   - Network traffic

2. Service Health
   - API response times
   - Queue lengths
   - Error rates

3. Storage Metrics
   - Disk usage
   - I/O performance
   - Backup status

### Alert Configuration
1. Set up Grafana alerts for:
   - High resource usage
   - Service downtime
   - Storage capacity
   - Security events

2. Configure notification channels:
   - Email
   - Slack
   - PagerDuty

## Backup Strategy

### 1. Data Backups
- MinIO: Daily snapshots
- MongoDB: Daily dumps
- Configuration: Version controlled

### 2. System State
- Container configurations
- Network settings
- Security certificates

### 3. Recovery Procedures
- Document recovery steps
- Regular recovery testing
- Maintain recovery time objectives