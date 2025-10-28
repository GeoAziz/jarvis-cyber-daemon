"""
Comprehensive security data collection and preprocessing pipeline.
Supports multiple data sources across different security domains:
1. Threat Detection & Prevention
2. Security Auditing & Compliance
3. Digital Forensics & Incident Response (DFIR)
4. Network Security
5. Identity & Access Management (IAM)
"""
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Union, Optional
import logging
from datetime import datetime
import requests
import json
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import yaml

class SecurityDataCollector:
    """Comprehensive security data collection and preprocessing."""
    
    SUPPORTED_DATASETS = {
        # Threat Detection & Prevention
        'cicids2017': 'Network intrusion detection dataset',
        'unsw-nb15': 'UNSW-NB15 network flows',
        'cert-insider': 'CERT Insider Threat dataset',
        'mitre-attack': 'MITRE ATT&CK framework data',
        'cowrie-logs': 'Cowrie honeypot logs',
        'dionaea-logs': 'Dionaea honeypot logs',
        'phishtank': 'PhishTank phishing URLs',
        'urlhaus': 'URLhaus malicious URLs',
        
        # Additional Threat Intel Sources
        'emerging-threats': 'Emerging Threats IDS/IPS rules',
        'et-open': 'ET Open ruleset',
        'abuse-ssl-bl': 'Abuse.ch SSL Blacklist',
        'feodo-tracker': 'Abuse.ch Feodo Tracker C2 servers',
        'otx-pulses': 'AlienVault OTX Pulses',
        'otx-iocs': 'AlienVault OTX IOCs',
        'cisa-kev': 'CISA Known Exploited Vulnerabilities',
        'msrc-threats': 'Microsoft Security Response Center data',
        'virustotal': 'VirusTotal Reports',
        
        # STIX/TAXII Sources
        'stix-taxii': 'STIX/TAXII threat intel feeds',
        'mandiant-apt': 'Mandiant APT reports',
        'crowdstrike-reports': 'CrowdStrike Threat Reports',
        
        # Security Auditing & Compliance
        'nist-800-53': 'NIST 800-53 controls',
        'iso-27001': 'ISO 27001 controls',
        'pci-dss': 'PCI-DSS requirements',
        'cis-benchmarks': 'CIS Benchmarks',
        'opencontrol': 'OpenControl compliance data',
        
        # DFIR
        'dfir-report': 'DFIR Report articles',
        'cve-feed': 'CVE descriptions',
        'capec': 'CAPEC attack patterns',
        'threat-reports': 'Vendor threat reports',
        
        # Network Security
        'cicflowmeter': 'CICFlowMeter traffic data',
        'zeek-logs': 'Zeek IDS logs',
        'suricata-logs': 'Suricata IDS logs',
        'malware-domains': 'Known malware domains',
        
        # IAM
        'aws-iam': 'AWS IAM policy samples',
        'azure-ad': 'Azure AD configurations',
        'okta-config': 'Okta configuration samples',
        'valid-accounts': 'MITRE T1078 samples'
    }
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.logger = logging.getLogger(__name__)
        self._setup_logging()
        
    def _setup_logging(self):
        """Configure logging for data collection process."""
        log_path = self.base_path / 'logs'
        log_path.mkdir(exist_ok=True)
        
        file_handler = logging.FileHandler(log_path / 'data_collection.log')
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        self.logger.setLevel(logging.INFO)
    
    def collect_data(self, dataset_name: str, **kwargs) -> Union[pd.DataFrame, List[Dict]]:
        """Main method to collect data from any supported source."""
        if dataset_name not in self.SUPPORTED_DATASETS:
            raise ValueError(f"Unsupported dataset: {dataset_name}. Available datasets: {list(self.SUPPORTED_DATASETS.keys())}")
        
        self.logger.info(f"Starting collection for dataset: {dataset_name}")
        
        # Threat Detection & Prevention
        if dataset_name in ['cicids2017', 'unsw-nb15', 'cert-insider']:
            return self._collect_network_data(dataset_name)
        elif dataset_name in ['mitre-attack', 'phishtank', 'urlhaus']:
            return self._collect_threat_intel(dataset_name)
        elif dataset_name in ['cowrie-logs', 'dionaea-logs']:
            return self._collect_honeypot_data(dataset_name)
            
        # Security Auditing & Compliance
        elif dataset_name in ['nist-800-53', 'iso-27001', 'pci-dss', 'cis-benchmarks']:
            return self._collect_compliance_data(dataset_name)
        elif dataset_name == 'opencontrol':
            return self._collect_opencontrol_data()
            
        # DFIR
        elif dataset_name in ['dfir-report', 'threat-reports']:
            return self._collect_incident_reports(dataset_name)
        elif dataset_name in ['cve-feed', 'capec']:
            return self._collect_vulnerability_data(dataset_name)
            
        # Network Security
        elif dataset_name in ['cicflowmeter', 'zeek-logs', 'suricata-logs']:
            return self._collect_ids_data(dataset_name)
        elif dataset_name == 'malware-domains':
            return self._collect_malware_data()
            
        # IAM
        elif dataset_name in ['aws-iam', 'azure-ad', 'okta-config']:
            return self._collect_iam_data(dataset_name)
            
        self.logger.error(f"Dataset {dataset_name} is supported but no collection method implemented")
        raise NotImplementedError(f"Collection method for {dataset_name} not implemented yet")
    
    def _collect_network_data(self, dataset_name: str) -> pd.DataFrame:
        """Process CICIDS2017 dataset."""
        cicids_path = self.base_path / "raw" / "cicids2017"
        dfs = []
        
        for file in cicids_path.glob("*.csv"):
            df = pd.read_csv(file)
            # Convert network flow data to natural language
            df["text"] = df.apply(self._convert_flow_to_text, axis=1)
            dfs.append(df)
            
        return pd.concat(dfs)
    
    def _convert_flow_to_text(self, row: pd.Series) -> str:
        """Convert network flow data to natural language text."""
        template = (
            f"Network flow from {row['Source IP']} to {row['Destination IP']} "
            f"with duration {row['Duration']}s. "
            f"Protocol: {row['Protocol']}. "
            f"Bytes transferred: {row['Total Fwd Packets']} packets forward, "
            f"{row['Total Backward Packets']} packets backward. "
            f"Classification: {row['Label']}"
        )
        return template
    
    def collect_audit_data(self, framework: str) -> List[Dict]:
        """Collect and preprocess security audit data."""
        frameworks = {
            "nist": self._process_nist,
            "cis": self._process_cis
        }
        
        if framework not in frameworks:
            raise ValueError(f"Unknown framework: {framework}")
            
        return frameworks[framework]()
    
    def _process_nist(self) -> List[Dict]:
        """Process NIST 800-53 controls."""
        nist_path = self.base_path / "raw" / "nist"
        controls = []
        
        # Process NIST controls into training format
        for file in nist_path.glob("*.txt"):
            with open(file) as f:
                content = f.read()
                controls.extend(self._parse_nist_controls(content))
                
        return controls
    
    def _parse_nist_controls(self, content: str) -> List[Dict]:
        """Parse NIST controls into structured format."""
        controls = []
        # Implementation will depend on the format of your NIST files
        # This is a placeholder for the actual parsing logic
        return controls
    
    def save_processed_data(self, data: Union[pd.DataFrame, List[Dict]], 
                          dataset_name: str) -> None:
        """Save processed data to disk."""
        output_path = self.base_path / "processed" / dataset_name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if isinstance(data, pd.DataFrame):
            data.to_parquet(output_path / f"{dataset_name}_{timestamp}.parquet")
        else:
            import json
            with open(output_path / f"{dataset_name}_{timestamp}.json", 'w') as f:
                json.dump(data, f)
        
        self.logger.info(f"Saved processed data: {dataset_name}_{timestamp}")

if __name__ == "__main__":
    # Example usage
    collector = SecurityDataCollector("/path/to/data")
    
    # Collect network security data
    cicids_data = collector.collect_network_data("cicids2017")
    collector.save_processed_data(cicids_data, "cicids2017")
    
    # Collect audit data
    nist_controls = collector.collect_audit_data("nist")
    collector.save_processed_data(nist_controls, "nist_controls")