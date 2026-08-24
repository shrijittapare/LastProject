import json
import re
from typing import Dict

class FraudService:
    def __init__(self):
        """Initialize fraud detection service"""
        # Common fraud indicators
        self.fraud_keywords = [
            "alter", "change", "modify", "overwrite", "correction"
        ]
        
        # Amount patterns
        self.amount_pattern = r'\$?\d{1,3}(?:,\d{3})*(?:\.\d{2})?'
    
    def analyze_fraud(self, ocr_result: Dict) -> Dict:
        """Analyze OCR results for fraud indicators"""
        text = ocr_result.get("text", "").lower()
        confidence = ocr_result.get("confidence", 0)
        
        fraud_score = 0.0
        suspicious_regions = []
        
        # Check 1: Low OCR confidence (more lenient threshold)
        if confidence < 0.5:
            fraud_score += 20
            suspicious_regions.append({
                "type": "low_confidence",
                "description": "Low OCR confidence indicates potential tampering",
                "severity": "medium"
            })
        
        # Check 2: Fraud keywords
        for keyword in self.fraud_keywords:
            if keyword in text:
                fraud_score += 15
                suspicious_regions.append({
                    "type": "suspicious_keyword",
                    "description": f"Found fraud indicator: '{keyword}'",
                    "severity": "high"
                })
        
        # Check 3: Multiple amount patterns (potential alteration)
        amounts = re.findall(self.amount_pattern, text)
        if len(amounts) > 2:
            fraud_score += 25
            suspicious_regions.append({
                "type": "multiple_amounts",
                "description": f"Multiple amount patterns detected: {amounts}",
                "severity": "high"
            })
        
        # Check 4: Check for date patterns (DD/MM/YYYY, MM/DD/YYYY, etc.)
        date_pattern = r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}'
        if not re.search(date_pattern, text):
            fraud_score += 5
            suspicious_regions.append({
                "type": "missing_date",
                "description": "No date pattern detected",
                "severity": "low"
            })
        
        # Cap score at 100
        fraud_score = min(fraud_score, 100)
        
        # Determine risk level
        if fraud_score < 30:
            risk_level = "low"
            decision = "approve"
        elif fraud_score < 60:
            risk_level = "medium"
            decision = "flag"
        else:
            risk_level = "high"
            decision = "reject"
        
        return {
            "score": fraud_score,
            "risk_level": risk_level,
            "decision": decision,
            "suspicious_regions": json.dumps(suspicious_regions)
        }
    
    def verify_signature(self, reference_signature: str, current_signature: str) -> Dict:
        """Placeholder for signature verification using Siamese CNN"""
        # This is a placeholder - in production, this would use a trained Siamese CNN
        # For now, return a mock similarity score
        
        # Mock implementation - would be replaced with actual ML model
        similarity_score = 0.85  # Mock value
        
        if similarity_score > 0.8:
            decision = "match"
        elif similarity_score > 0.6:
            decision = "uncertain"
        else:
            decision = "mismatch"
        
        return {
            "similarity_score": similarity_score,
            "decision": decision,
            "confidence": 0.9
        }
