"""
Threat Intelligence data collectors for various sources.
"""
from typing import Dict, List, Optional
import logging
import requests
from datetime import datetime, timedelta
import json
from pathlib import Path

class ThreatIntelCollector:
    def __init__(self, api_keys: Dict[str, str], cache_dir: Path):
        self.api_keys = api_keys
        self.cache_dir = cache_dir
        self.logger = logging.getLogger(__name__)
        
    async def collect_emerging_threats(self) -> List[Dict]:
        """Collect Emerging Threats ruleset and convert to training data."""
        self.logger.info("Collecting Emerging Threats rules")
        rules_data = []
        
        try:
            # ET Open API endpoint
            et_url = "https://rules.emergingthreats.net/open/suricata-5.0/rules/"
            response = requests.get(et_url)
            raw_rules = response.text.split('\n')
            
            for rule in raw_rules:
                if rule and not rule.startswith('#'):
                    parsed = self._parse_suricata_rule(rule)
                    if parsed:
                        rules_data.append(parsed)
                        
            self.logger.info(f"Collected {len(rules_data)} Emerging Threats rules")
            return rules_data
            
        except Exception as e:
            self.logger.error(f"Error collecting Emerging Threats data: {str(e)}")
            return []

    async def collect_abuse_ch(self) -> Dict[str, List[Dict]]:
        """Collect data from various Abuse.ch feeds."""
        feeds = {
            'ssl-blacklist': 'https://sslbl.abuse.ch/blacklist/sslblacklist.csv',
            'urlhaus': 'https://urlhaus.abuse.ch/downloads/csv_recent/',
            'feodo': 'https://feodotracker.abuse.ch/downloads/ipblocklist.csv'
        }
        
        results = {}
        for feed_name, url in feeds.items():
            try:
                response = requests.get(url)
                data = self._parse_abuse_ch_feed(feed_name, response.text)
                results[feed_name] = data
                self.logger.info(f"Collected {len(data)} entries from {feed_name}")
            except Exception as e:
                self.logger.error(f"Error collecting {feed_name}: {str(e)}")
                results[feed_name] = []
                
        return results

    async def collect_otx_data(self) -> List[Dict]:
        """Collect threat data from AlienVault OTX."""
        if 'otx' not in self.api_keys:
            self.logger.error("No OTX API key provided")
            return []
            
        from OTXv2 import OTXv2
        otx = OTXv2(self.api_keys['otx'])
        
        try:
            # Get recent pulses
            pulses = otx.getall(modified_since=datetime.now() - timedelta(days=30))
            processed_data = []
            
            for pulse in pulses:
                processed_data.append({
                    'name': pulse['name'],
                    'description': pulse['description'],
                    'tags': pulse['tags'],
                    'indicators': [
                        {
                            'type': ind['type'],
                            'indicator': ind['indicator']
                        }
                        for ind in pulse['indicators']
                    ],
                    'created': pulse['created']
                })
                
            self.logger.info(f"Collected {len(processed_data)} OTX pulses")
            return processed_data
            
        except Exception as e:
            self.logger.error(f"Error collecting OTX data: {str(e)}")
            return []

    async def collect_cisa_kev(self) -> List[Dict]:
        """Collect CISA Known Exploited Vulnerabilities catalog."""
        try:
            kev_url = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
            response = requests.get(kev_url)
            data = response.json()
            
            vulnerabilities = []
            for vuln in data.get('vulnerabilities', []):
                vulnerabilities.append({
                    'cve_id': vuln.get('cveID'),
                    'product': vuln.get('product'),
                    'vulnerability_name': vuln.get('vulnerabilityName'),
                    'description': vuln.get('shortDescription'),
                    'remediation': vuln.get('requiredAction'),
                    'due_date': vuln.get('dueDate')
                })
                
            self.logger.info(f"Collected {len(vulnerabilities)} CISA KEV entries")
            return vulnerabilities
            
        except Exception as e:
            self.logger.error(f"Error collecting CISA KEV data: {str(e)}")
            return []

    async def collect_stix_data(self) -> List[Dict]:
        """Collect STIX/TAXII threat intel feeds."""
        from taxii2client.v20 import Server
        
        try:
            # Example with MITRE TAXII server
            server = Server("https://cti-taxii.mitre.org/taxii/")
            api_root = server.api_roots[0]
            
            collections = api_root.collections
            stix_data = []
            
            for collection in collections:
                objects = collection.get_objects()
                for obj in objects:
                    stix_data.append({
                        'type': obj.get('type'),
                        'id': obj.get('id'),
                        'created': obj.get('created'),
                        'modified': obj.get('modified'),
                        'data': obj
                    })
                    
            self.logger.info(f"Collected {len(stix_data)} STIX objects")
            return stix_data
            
        except Exception as e:
            self.logger.error(f"Error collecting STIX data: {str(e)}")
            return []

    def _parse_suricata_rule(self, rule: str) -> Optional[Dict]:
        """Parse a Suricata rule into structured data."""
        try:
            parts = rule.split(' ')
            return {
                'action': parts[0],
                'protocol': parts[1],
                'source': parts[2],
                'source_port': parts[3],
                'direction': parts[4],
                'destination': parts[5],
                'destination_port': parts[6],
                'rule_content': ' '.join(parts[7:])
            }
        except Exception:
            return None

    def _parse_abuse_ch_feed(self, feed_name: str, content: str) -> List[Dict]:
        """Parse Abuse.ch feed data into structured format."""
        lines = content.split('\n')
        data = []
        
        for line in lines:
            if line and not line.startswith('#'):
                if feed_name == 'ssl-blacklist':
                    fields = line.split(',')
                    if len(fields) >= 3:
                        data.append({
                            'timestamp': fields[0],
                            'hash': fields[1],
                            'subject': fields[2]
                        })
                elif feed_name == 'urlhaus':
                    fields = line.split(',')
                    if len(fields) >= 4:
                        data.append({
                            'url': fields[0],
                            'status': fields[1],
                            'threat': fields[2],
                            'tags': fields[3]
                        })
                elif feed_name == 'feodo':
                    fields = line.split(',')
                    if len(fields) >= 2:
                        data.append({
                            'ip': fields[0],
                            'port': fields[1]
                        })
                        
        return data