"""
Main orchestrator for all threat intelligence collectors.
"""
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional
import yaml
from datetime import datetime

from .threat_intel import ThreatIntelCollector
from .vendor_intel import VendorIntelCollector
from .specialized_intel import SpecializedIntelCollector

class ThreatIntelOrchestrator:
    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.base_path = Path(self.config['base_path'])
        self.cache_dir = self.base_path / 'cache'
        self.output_dir = self.base_path / 'processed'
        self.logger = logging.getLogger(__name__)
        
        # Create necessary directories
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize collectors
        self.threat_collector = ThreatIntelCollector(
            self.config['api_keys'],
            self.cache_dir
        )
        self.vendor_collector = VendorIntelCollector(
            self.config['api_keys'],
            self.cache_dir
        )
        self.specialized_collector = SpecializedIntelCollector(
            self.config['api_keys'],
            self.cache_dir
        )

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML file."""
        with open(config_path) as f:
            return yaml.safe_load(f)

    async def collect_all(self) -> Dict:
        """Collect data from all available sources."""
        tasks = []
        
        # Core threat intel tasks
        tasks.extend([
            self.threat_collector.collect_emerging_threats(),
            self.threat_collector.collect_abuse_ch(),
            self.threat_collector.collect_otx_data(),
            self.threat_collector.collect_cisa_kev(),
            self.threat_collector.collect_stix_data()
        ])
        
        # Vendor intel tasks
        tasks.extend([
            self.vendor_collector.collect_msrc_data(),
            self.vendor_collector.collect_virustotal_data(),
            self.vendor_collector.collect_mandiant_reports(),
            self.vendor_collector.collect_crowdstrike_reports()
        ])
        
        # Specialized intel tasks
        tasks.extend([
            self.specialized_collector.collect_ransomware_intel(),
            self.specialized_collector.collect_supply_chain_data(),
            self.specialized_collector.collect_cloud_security_data()
        ])
        
        # Run all collectors concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        processed_data = {}
        for result in results:
            if isinstance(result, Exception):
                self.logger.error(f"Collection error: {str(result)}")
            else:
                if isinstance(result, dict):
                    processed_data.update(result)
                elif isinstance(result, list):
                    source_name = self._infer_source_name(result)
                    processed_data[source_name] = result
                    
        return processed_data

    async def collect_filtered(self, sources: List[str]) -> Dict:
        """Collect data from specified sources only."""
        available_sources = self._get_available_sources()
        invalid_sources = set(sources) - set(available_sources.keys())
        
        if invalid_sources:
            raise ValueError(f"Invalid sources requested: {invalid_sources}")
            
        tasks = []
        for source in sources:
            collector = available_sources[source]
            tasks.append(collector())
            
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        processed_data = {}
        for source, result in zip(sources, results):
            if isinstance(result, Exception):
                self.logger.error(f"Error collecting {source}: {str(result)}")
            else:
                processed_data[source] = result
                
        return processed_data

    def _get_available_sources(self) -> Dict:
        """Get mapping of available sources to their collector methods."""
        return {
            # Core threat intel
            'emerging_threats': self.threat_collector.collect_emerging_threats,
            'abuse_ch': self.threat_collector.collect_abuse_ch,
            'otx': self.threat_collector.collect_otx_data,
            'cisa_kev': self.threat_collector.collect_cisa_kev,
            'stix': self.threat_collector.collect_stix_data,
            
            # Vendor intel
            'msrc': self.vendor_collector.collect_msrc_data,
            'virustotal': self.vendor_collector.collect_virustotal_data,
            'mandiant': self.vendor_collector.collect_mandiant_reports,
            'crowdstrike': self.vendor_collector.collect_crowdstrike_reports,
            
            # Specialized intel
            'ransomware': self.specialized_collector.collect_ransomware_intel,
            'supply_chain': self.specialized_collector.collect_supply_chain_data,
            'cloud_security': self.specialized_collector.collect_cloud_security_data
        }

    def _infer_source_name(self, data: List[Dict]) -> str:
        """Infer the source name from the data structure."""
        if not data:
            return 'unknown_source'
            
        sample = data[0]
        if 'rules' in sample:
            return 'emerging_threats'
        elif 'cve_id' in sample:
            return 'vulnerabilities'
        elif 'group_name' in sample:
            return 'ransomware'
        else:
            return 'general_intel'

    async def save_collected_data(self, data: Dict):
        """Save collected data to processed directory."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        for source, content in data.items():
            output_file = self.output_dir / f"{source}_{timestamp}.json"
            with open(output_file, 'w') as f:
                json.dump(content, f, indent=2)
                
            self.logger.info(f"Saved {source} data to {output_file}")

if __name__ == "__main__":
    # Example usage
    async def main():
        orchestrator = ThreatIntelOrchestrator('config/collector_config.yml')
        data = await orchestrator.collect_all()
        await orchestrator.save_collected_data(data)
        
    asyncio.run(main())