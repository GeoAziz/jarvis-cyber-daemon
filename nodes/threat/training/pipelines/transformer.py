"""
Data transformation pipeline for converting threat intel to training data.
"""
import logging
from typing import List, Dict, Union, Optional
from pathlib import Path
import json
from datetime import datetime
import pandas as pd
from sklearn.model_selection import train_test_split
from .validation import (
    TrainingExample, ThreatDetectionExample, VulnerabilityExample,
    IncidentResponseExample, validate_training_data
)

class DataTransformer:
    def __init__(self, config_path: str):
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        
    def transform_all(self, raw_data: Dict[str, List[Dict]]) -> Dict[str, List[TrainingExample]]:
        """Transform all collected data into training examples."""
        transformed_data = {
            'threat_detection': [],
            'vulnerability_assessment': [],
            'incident_response': []
        }
        
        for source, data in raw_data.items():
            try:
                if source in ['emerging_threats', 'abuse_ch', 'otx', 'msrc']:
                    examples = self._transform_threat_detection(data, source)
                    transformed_data['threat_detection'].extend(examples)
                    
                elif source in ['cisa_kev', 'osv', 'supply_chain']:
                    examples = self._transform_vulnerability(data, source)
                    transformed_data['vulnerability_assessment'].extend(examples)
                    
                elif source in ['dfir_report', 'mandiant', 'crowdstrike']:
                    examples = self._transform_incident_response(data, source)
                    transformed_data['incident_response'].extend(examples)
                    
            except Exception as e:
                self.logger.error(f"Error transforming {source} data: {str(e)}")
                continue
                
        # Validate transformed data
        for category, examples in transformed_data.items():
            try:
                validate_training_data(examples)
            except ValueError as e:
                self.logger.error(f"Validation failed for {category}: {str(e)}")
                transformed_data[category] = []
                
        return transformed_data

    def _transform_threat_detection(self, data: List[Dict], source: str) -> List[ThreatDetectionExample]:
        """Transform threat detection data into training examples."""
        examples = []
        
        for item in data:
            try:
                text = self._generate_threat_text(item)
                example = ThreatDetectionExample(
                    text=text,
                    label=self._determine_threat_label(item),
                    metadata=self._extract_metadata(item),
                    confidence=self._calculate_confidence(item),
                    source=source,
                    timestamp=datetime.now(),
                    threat_type=self._determine_threat_type(item),
                    severity=self._determine_severity(item),
                    indicators=self._extract_indicators(item),
                    suggested_actions=self._generate_actions(item)
                )
                examples.append(example)
                
            except Exception as e:
                self.logger.warning(f"Error transforming threat item: {str(e)}")
                continue
                
        return examples

    def _transform_vulnerability(self, data: List[Dict], source: str) -> List[VulnerabilityExample]:
        """Transform vulnerability data into training examples."""
        examples = []
        
        for item in data:
            try:
                text = self._generate_vulnerability_text(item)
                example = VulnerabilityExample(
                    text=text,
                    label=self._determine_vuln_label(item),
                    metadata=self._extract_metadata(item),
                    confidence=self._calculate_confidence(item),
                    source=source,
                    timestamp=datetime.now(),
                    vulnerability=self._extract_vulnerability(item),
                    exploit_likelihood=self._calculate_exploit_likelihood(item),
                    patch_available=self._check_patch_availability(item),
                    workaround_available=self._check_workaround_availability(item)
                )
                examples.append(example)
                
            except Exception as e:
                self.logger.warning(f"Error transforming vulnerability item: {str(e)}")
                continue
                
        return examples

    def _transform_incident_response(self, data: List[Dict], source: str) -> List[IncidentResponseExample]:
        """Transform incident response data into training examples."""
        examples = []
        
        for item in data:
            try:
                text = self._generate_incident_text(item)
                example = IncidentResponseExample(
                    text=text,
                    label=self._determine_incident_label(item),
                    metadata=self._extract_metadata(item),
                    confidence=self._calculate_confidence(item),
                    source=source,
                    timestamp=datetime.now(),
                    incident_phase=self._determine_incident_phase(item),
                    incident_type=self._determine_incident_type(item),
                    recommended_actions=self._generate_incident_actions(item),
                    timeline=self._extract_timeline(item)
                )
                examples.append(example)
                
            except Exception as e:
                self.logger.warning(f"Error transforming incident item: {str(e)}")
                continue
                
        return examples

    def prepare_training_data(self, 
                            transformed_data: Dict[str, List[TrainingExample]],
                            test_size: float = 0.2,
                            val_size: float = 0.1) -> Dict[str, Dict[str, pd.DataFrame]]:
        """Prepare final training, validation, and test datasets."""
        prepared_data = {}
        
        for category, examples in transformed_data.items():
            if not examples:
                continue
                
            # Convert to DataFrame
            df = pd.DataFrame([example.dict() for example in examples])
            
            # Split into train, validation, and test sets
            train_val, test = train_test_split(df, test_size=test_size, random_state=42)
            train, val = train_test_split(train_val, test_size=val_size/(1-test_size), random_state=42)
            
            prepared_data[category] = {
                'train': train,
                'validation': val,
                'test': test
            }
            
            # Log split sizes
            self.logger.info(f"{category} split sizes - Train: {len(train)}, Val: {len(val)}, Test: {len(test)}")
            
        return prepared_data

    def save_prepared_data(self, 
                          prepared_data: Dict[str, Dict[str, pd.DataFrame]], 
                          output_dir: Path):
        """Save prepared datasets to disk."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        for category, splits in prepared_data.items():
            category_dir = output_dir / category
            category_dir.mkdir(exist_ok=True)
            
            for split_name, df in splits.items():
                output_path = category_dir / f"{split_name}.parquet"
                df.to_parquet(output_path)
                self.logger.info(f"Saved {category}/{split_name} to {output_path}")

    def _load_config(self, config_path: str) -> Dict:
        """Load transformation configuration."""
        with open(config_path) as f:
            return json.load(f)

    # Helper methods for text generation
    def _generate_threat_text(self, item: Dict) -> str:
        """Generate natural language description of threat."""
        template = (
            f"Detected {item.get('type', 'threat')} from {item.get('source', 'unknown source')}. "
            f"Severity: {item.get('severity', 'unknown')}. "
            f"Description: {item.get('description', 'No description available')}. "
            f"Indicators: {', '.join(str(i) for i in item.get('indicators', []))}"
        )
        return template

    def _generate_vulnerability_text(self, item: Dict) -> str:
        """Generate natural language description of vulnerability."""
        template = (
            f"Vulnerability {item.get('id', 'unknown')} affects {item.get('affected_products', ['unknown'])}. "
            f"Severity: {item.get('severity', 'unknown')}. "
            f"Description: {item.get('description', 'No description available')}. "
            f"Remediation: {item.get('remediation', 'No remediation available')}"
        )
        return template

    def _generate_incident_text(self, item: Dict) -> str:
        """Generate natural language description of security incident."""
        template = (
            f"Security incident of type {item.get('type', 'unknown')} detected. "
            f"Phase: {item.get('phase', 'unknown')}. "
            f"Impact: {item.get('impact', 'unknown')}. "
            f"Description: {item.get('description', 'No description available')}. "
            f"Recommended actions: {', '.join(item.get('actions', ['No actions specified']))}"
        )
        return template

    # Helper methods for metadata extraction
    def _extract_metadata(self, item: Dict) -> Dict:
        """Extract relevant metadata from item."""
        return {
            'timestamp': item.get('timestamp', datetime.now().isoformat()),
            'source': item.get('source', 'unknown'),
            'type': item.get('type', 'unknown'),
            'tags': item.get('tags', []),
            'confidence': item.get('confidence', 0.5)
        }

    def _calculate_confidence(self, item: Dict) -> float:
        """Calculate confidence score for the item."""
        # Implementation depends on source and type of data
        return item.get('confidence', 0.5)

    def _determine_severity(self, item: Dict) -> str:
        """Determine severity level from item."""
        severity_map = {
            'critical': 'critical',
            'high': 'high',
            'medium': 'medium',
            'low': 'low',
            'informational': 'info'
        }
        return severity_map.get(item.get('severity', '').lower(), 'medium')