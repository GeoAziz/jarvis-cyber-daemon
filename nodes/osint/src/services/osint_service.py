from typing import Dict, List, Optional
from datetime import datetime
import uuid
from loguru import logger
from bs4 import BeautifulSoup
import aiohttp
from shared.model_interface import ModelInterface

class OsintService:
    def __init__(self, storage_service, message_service):
        self.storage_service = storage_service
        self.message_service = message_service
        self.model = None
        self.active_scans = {}
        
    async def start_scan(self) -> str:
        """Initialize a new OSINT scan"""
        scan_id = str(uuid.uuid4())
        self.active_scans[scan_id] = {
            "status": "initializing",
            "start_time": datetime.utcnow().isoformat(),
            "findings": []
        }
        return scan_id
    
    async def run_scan(self, scan_id: str):
        """Execute the OSINT scan"""
        try:
            self.active_scans[scan_id]["status"] = "running"
            
            # Example: Scan security blogs and forums
            targets = [
                "https://www.bleepingcomputer.com/",
                "https://thehackernews.com/",
                "https://www.darkreading.com/"
            ]
            
            for target in targets:
                try:
                    findings = await self._scan_target(target)
                    self.active_scans[scan_id]["findings"].extend(findings)
                    
                    # Store findings in MinIO
                    await self.storage_service.store_findings(scan_id, findings)
                    
                    # Notify other nodes
                    await self.message_service.publish_findings(scan_id, findings)
                    
                except Exception as e:
                    logger.error(f"Error scanning {target}: {str(e)}")
            
            self.active_scans[scan_id]["status"] = "completed"
            self.active_scans[scan_id]["end_time"] = datetime.utcnow().isoformat()
            
        except Exception as e:
            logger.error(f"Scan {scan_id} failed: {str(e)}")
            self.active_scans[scan_id]["status"] = "failed"
            self.active_scans[scan_id]["error"] = str(e)
    
    async def _scan_target(self, url: str) -> List[Dict]:
        """Scan a specific target URL for intelligence"""
        findings = []
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Extract article titles and links
                    for article in soup.find_all('article'):
                        finding = {
                            "type": "article",
                            "source": url,
                            "timestamp": datetime.utcnow().isoformat(),
                            "title": article.find('h1').text if article.find('h1') else "Unknown",
                            "url": article.find('a')['href'] if article.find('a') else None,
                            "content_preview": article.get_text()[:500]
                        }
                        findings.append(finding)
        
        return findings
    
    async def get_scan_status(self, scan_id: str) -> Dict:
        """Get the current status of a scan"""
        if scan_id not in self.active_scans:
            return {"error": "Scan not found"}
        return self.active_scans[scan_id]