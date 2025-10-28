"""
Vendor-specific threat intelligence collectors (MSRC, VirusTotal, Mandiant, CrowdStrike).
"""
import logging
from typing import Dict, List, Optional
import requests
from datetime import datetime, timedelta
import json
from pathlib import Path
import asyncio
from aiohttp import ClientSession

class VendorIntelCollector:
    def __init__(self, api_keys: Dict[str, str], cache_dir: Path):
        self.api_keys = api_keys
        self.cache_dir = cache_dir
        self.logger = logging.getLogger(__name__)

    async def collect_msrc_data(self) -> List[Dict]:
        """Collect Microsoft Security Response Center (MSRC) data."""
        if 'msrc' not in self.api_keys:
            self.logger.error("No MSRC API key provided")
            return []

        try:
            headers = {
                'api-key': self.api_keys['msrc'],
                'Accept': 'application/json'
            }
            
            # Get last 3 months of security updates
            from_date = (datetime.now() - timedelta(days=90)).strftime('%Y-%m')
            url = f"https://api.msrc.microsoft.com/cvrf/{from_date}"
            
            async with ClientSession() as session:
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    
            vulnerabilities = []
            for update in data.get('value', []):
                vuln_details = await self._get_msrc_vuln_details(update['id'], headers)
                vulnerabilities.extend(vuln_details)
                
            self.logger.info(f"Collected {len(vulnerabilities)} MSRC vulnerabilities")
            return vulnerabilities
            
        except Exception as e:
            self.logger.error(f"Error collecting MSRC data: {str(e)}")
            return []

    async def collect_virustotal_data(self) -> List[Dict]:
        """Collect VirusTotal intelligence reports and analysis."""
        if 'virustotal' not in self.api_keys:
            self.logger.error("No VirusTotal API key provided")
            return []

        from vt import Client
        
        try:
            threat_data = []
            with Client(self.api_keys['virustotal']) as client:
                # Collect latest hunting rules
                rules = client.iterator('/intelligence/hunting_rulesets')
                async for rule in rules:
                    rule_details = {
                        'name': rule.get('name'),
                        'rules': rule.get('rules'),
                        'category': rule.get('category'),
                        'modified_date': rule.get('modified_date')
                    }
                    threat_data.append(rule_details)

                # Collect recent suspicious patterns
                patterns = client.iterator('/intelligence/patterns')
                async for pattern in patterns:
                    pattern_details = {
                        'id': pattern.get('id'),
                        'type': pattern.get('type'),
                        'pattern': pattern.get('pattern'),
                        'description': pattern.get('description')
                    }
                    threat_data.append(pattern_details)

            self.logger.info(f"Collected {len(threat_data)} VirusTotal entries")
            return threat_data
            
        except Exception as e:
            self.logger.error(f"Error collecting VirusTotal data: {str(e)}")
            return []

    async def collect_mandiant_reports(self) -> List[Dict]:
        """Collect Mandiant APT reports and threat intelligence."""
        if 'mandiant' not in self.api_keys:
            self.logger.error("No Mandiant API key provided")
            return []

        try:
            headers = {
                'X-App-Name': 'JARVIS-CYBER-DAEMON',
                'Authorization': f'Bearer {self.api_keys["mandiant"]}'
            }
            
            # Collect APT reports
            url = "https://api.intelligence.mandiant.com/v4/reports"
            
            async with ClientSession() as session:
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    
            reports = []
            for report in data.get('reports', []):
                report_details = {
                    'id': report.get('id'),
                    'title': report.get('title'),
                    'publication_date': report.get('publication_date'),
                    'threat_actors': report.get('threat_actors', []),
                    'malware_families': report.get('malware_families', []),
                    'indicators': await self._get_mandiant_indicators(report['id'], headers)
                }
                reports.append(report_details)
                
            self.logger.info(f"Collected {len(reports)} Mandiant reports")
            return reports
            
        except Exception as e:
            self.logger.error(f"Error collecting Mandiant data: {str(e)}")
            return []

    async def collect_crowdstrike_reports(self) -> List[Dict]:
        """Collect CrowdStrike threat reports and indicators."""
        if 'crowdstrike' not in self.api_keys:
            self.logger.error("No CrowdStrike API key provided")
            return []

        from falconpy import Intel
        
        try:
            falcon = Intel(
                client_id=self.api_keys['crowdstrike_id'],
                client_secret=self.api_keys['crowdstrike_secret']
            )
            
            # Query recent reports
            response = falcon.query_intel_reports_v1(
                limit=500,
                from_date=(datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
            )
            
            reports = []
            if response['status_code'] == 200:
                for report_id in response.get('body', {}).get('resources', []):
                    report_details = await self._get_crowdstrike_report_details(falcon, report_id)
                    if report_details:
                        reports.append(report_details)
                        
            self.logger.info(f"Collected {len(reports)} CrowdStrike reports")
            return reports
            
        except Exception as e:
            self.logger.error(f"Error collecting CrowdStrike data: {str(e)}")
            return []

    async def _get_msrc_vuln_details(self, update_id: str, headers: Dict) -> List[Dict]:
        """Get detailed vulnerability information from MSRC."""
        url = f"https://api.msrc.microsoft.com/cvrf/{update_id}/vulnerabilities"
        
        async with ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                data = await response.json()
                
        return data.get('vulnerabilities', [])

    async def _get_mandiant_indicators(self, report_id: str, headers: Dict) -> List[Dict]:
        """Get indicators associated with a Mandiant report."""
        url = f"https://api.intelligence.mandiant.com/v4/reports/{report_id}/indicators"
        
        async with ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                data = await response.json()
                
        return data.get('indicators', [])

    async def _get_crowdstrike_report_details(self, falcon, report_id: str) -> Optional[Dict]:
        """Get detailed information for a CrowdStrike report."""
        response = falcon.get_intel_report_v1(report_id)
        
        if response['status_code'] == 200:
            report = response.get('body', {}).get('resources', [{}])[0]
            return {
                'id': report.get('id'),
                'title': report.get('name'),
                'description': report.get('description'),
                'published_date': report.get('created_date'),
                'targets': report.get('targets', []),
                'threat_types': report.get('threat_types', []),
                'motivations': report.get('motivations', [])
            }
        return None