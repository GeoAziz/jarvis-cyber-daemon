"""
Specialized threat intelligence collectors for ransomware, supply chain, and cloud security.
"""
import logging
from typing import Dict, List, Optional
import requests
from datetime import datetime, timedelta
import json
from pathlib import Path
import asyncio
from aiohttp import ClientSession

class SpecializedIntelCollector:
    def __init__(self, api_keys: Dict[str, str], cache_dir: Path):
        self.api_keys = api_keys
        self.cache_dir = cache_dir
        self.logger = logging.getLogger(__name__)

    async def collect_ransomware_intel(self) -> Dict[str, List[Dict]]:
        """Collect ransomware intelligence from multiple sources."""
        try:
            intel_data = {
                'ransomware_live': await self._collect_ransomware_live(),
                'id_ransomware': await self._collect_id_ransomware(),
                'ransomwatch': await self._collect_ransomwatch()
            }
            
            total_entries = sum(len(data) for data in intel_data.values())
            self.logger.info(f"Collected {total_entries} ransomware intelligence entries")
            return intel_data
            
        except Exception as e:
            self.logger.error(f"Error collecting ransomware intel: {str(e)}")
            return {'ransomware_live': [], 'id_ransomware': [], 'ransomwatch': []}

    async def collect_supply_chain_data(self) -> Dict[str, List[Dict]]:
        """Collect supply chain security data."""
        try:
            supply_chain_data = {
                'osv': await self._collect_osv_vulnerabilities(),
                'deps_dev': await self._collect_deps_dev_data(),
                'github_advisories': await self._collect_github_advisories()
            }
            
            total_entries = sum(len(data) for data in supply_chain_data.values())
            self.logger.info(f"Collected {total_entries} supply chain security entries")
            return supply_chain_data
            
        except Exception as e:
            self.logger.error(f"Error collecting supply chain data: {str(e)}")
            return {'osv': [], 'deps_dev': [], 'github_advisories': []}

    async def collect_cloud_security_data(self) -> Dict[str, List[Dict]]:
        """Collect cloud security findings and alerts."""
        try:
            cloud_data = {
                'aws_security_hub': await self._collect_aws_security_hub(),
                'azure_security_center': await self._collect_azure_security(),
                'gcp_security': await self._collect_gcp_security()
            }
            
            total_entries = sum(len(data) for data in cloud_data.values())
            self.logger.info(f"Collected {total_entries} cloud security entries")
            return cloud_data
            
        except Exception as e:
            self.logger.error(f"Error collecting cloud security data: {str(e)}")
            return {'aws_security_hub': [], 'azure_security_center': [], 'gcp_security': []}

    async def _collect_ransomware_live(self) -> List[Dict]:
        """Collect data from Ransomware.live."""
        try:
            url = "https://raw.githubusercontent.com/joshhighet/ransomwatch/main/docs/posts.json"
            async with ClientSession() as session:
                async with session.get(url) as response:
                    data = await response.json()
                    
            processed_data = []
            for entry in data:
                processed_data.append({
                    'group_name': entry.get('group'),
                    'title': entry.get('post_title'),
                    'timestamp': entry.get('discovered'),
                    'description': entry.get('description', ''),
                    'urls': entry.get('urls', [])
                })
                
            return processed_data
            
        except Exception as e:
            self.logger.error(f"Error collecting Ransomware.live data: {str(e)}")
            return []

    async def _collect_id_ransomware(self) -> List[Dict]:
        """Collect data from ID Ransomware API."""
        if 'id_ransomware' not in self.api_keys:
            return []
            
        try:
            url = "https://api.idransomware.org/families"
            headers = {'Authorization': f"Bearer {self.api_keys['id_ransomware']}"}
            
            async with ClientSession() as session:
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    
            processed_data = []
            for family in data:
                processed_data.append({
                    'name': family.get('name'),
                    'extensions': family.get('extensions', []),
                    'ransom_notes': family.get('notes', []),
                    'detection_methods': family.get('detection', {}),
                    'first_seen': family.get('first_seen')
                })
                
            return processed_data
            
        except Exception as e:
            self.logger.error(f"Error collecting ID Ransomware data: {str(e)}")
            return []

    async def _collect_osv_vulnerabilities(self) -> List[Dict]:
        """Collect vulnerability data from OSV (Open Source Vulnerabilities)."""
        try:
            # Get last 30 days of vulnerabilities
            since = (datetime.now() - timedelta(days=30)).isoformat()
            url = f"https://api.osv.dev/v1/vulns?since={since}"
            
            async with ClientSession() as session:
                async with session.get(url) as response:
                    data = await response.json()
                    
            vulnerabilities = []
            for vuln in data.get('vulns', []):
                vulnerabilities.append({
                    'id': vuln.get('id'),
                    'package': vuln.get('package', {}),
                    'summary': vuln.get('summary'),
                    'details': vuln.get('details'),
                    'affected': vuln.get('affected', []),
                    'references': vuln.get('references', [])
                })
                
            return vulnerabilities
            
        except Exception as e:
            self.logger.error(f"Error collecting OSV data: {str(e)}")
            return []

    async def _collect_aws_security_hub(self) -> List[Dict]:
        """Collect AWS Security Hub findings."""
        if 'aws' not in self.api_keys:
            return []
            
        import boto3
        
        try:
            session = boto3.Session(
                aws_access_key_id=self.api_keys['aws_access_key'],
                aws_secret_access_key=self.api_keys['aws_secret_key']
            )
            
            security_hub = session.client('securityhub')
            
            # Get findings from the last 30 days
            response = security_hub.get_findings(
                Filters={
                    'UpdatedAt': [{
                        'Start': (datetime.now() - timedelta(days=30)).isoformat(),
                        'End': datetime.now().isoformat()
                    }]
                }
            )
            
            findings = []
            for finding in response['Findings']:
                findings.append({
                    'id': finding.get('Id'),
                    'title': finding.get('Title'),
                    'description': finding.get('Description'),
                    'severity': finding.get('Severity', {}).get('Label'),
                    'resource': finding.get('Resources', [{}])[0].get('Type'),
                    'remediation': finding.get('Remediation', {}).get('Recommendation', {})
                })
                
            return findings
            
        except Exception as e:
            self.logger.error(f"Error collecting AWS Security Hub data: {str(e)}")
            return []

    async def _collect_azure_security(self) -> List[Dict]:
        """Collect Azure Security Center alerts."""
        if 'azure' not in self.api_keys:
            return []
            
        from azure.mgmt.security import SecurityCenter
        from azure.identity import ClientSecretCredential
        
        try:
            credentials = ClientSecretCredential(
                tenant_id=self.api_keys['azure_tenant_id'],
                client_id=self.api_keys['azure_client_id'],
                client_secret=self.api_keys['azure_client_secret']
            )
            
            client = SecurityCenter(credentials)
            
            alerts = []
            for alert in client.alerts.list():
                alerts.append({
                    'id': alert.id,
                    'name': alert.name,
                    'alert_type': alert.alert_type,
                    'severity': alert.severity,
                    'status': alert.status,
                    'resources': [r.id for r in alert.compromised_resources],
                    'remediation': alert.remediation_steps
                })
                
            return alerts
            
        except Exception as e:
            self.logger.error(f"Error collecting Azure Security Center data: {str(e)}")
            return []

    async def _collect_gcp_security(self) -> List[Dict]:
        """Collect Google Cloud Security Command Center findings."""
        if 'gcp' not in self.api_keys:
            return []
            
        from google.cloud import securitycenter_v1
        
        try:
            client = securitycenter_v1.SecurityCenterClient()
            
            organization = f"organizations/{self.api_keys['gcp_org_id']}"
            request = securitycenter_v1.ListFindingsRequest(
                parent=organization,
                filter="state = \"ACTIVE\""
            )
            
            findings = []
            for finding in client.list_findings(request):
                findings.append({
                    'name': finding.name,
                    'category': finding.category,
                    'severity': finding.severity,
                    'state': finding.state,
                    'resource_name': finding.resource_name,
                    'security_marks': dict(finding.security_marks.marks)
                })
                
            return findings
            
        except Exception as e:
            self.logger.error(f"Error collecting GCP Security Command Center data: {str(e)}")
            return []