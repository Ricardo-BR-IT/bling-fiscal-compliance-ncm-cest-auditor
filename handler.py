import json
import hmac
import hashlib
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, Optional

# Constants for Fiscal Rules
NCM_REGEX = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")
CEST_REGEX = re.compile(r"^\d{2}\.\d{3}\.\d{2}$")

def _calculate_tax_risk(ncm: str, cest: str, origin: str, dest: str) -> Dict[str, Any]:
    """Simulates fiscal risk assessment based on NCM/CEST correlation."""
    is_valid_format = bool(NCM_REGEX.match(ncm) and CEST_REGEX.match(cest))
    # Mock logic: Certain NCMs require specific CESTs for ICMS-ST compliance
    risk_score = 0 if is_valid_format else 95
    return {
        "risk_level": "LOW" if risk_score < 20 else "HIGH",
        "score": risk_score,
        "requires_manual_review": risk_score > 50,
        "timestamp": datetime.utcnow().isoformat()
    }

def _verify_webhook_signature(payload: str, signature: str, secret: str) -> bool:
    """Verifies HMAC-SHA256 signature for Bling webhooks."""
    expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Core engine for fiscal compliance auditing."""
    if not isinstance(payload, dict):
        raise ValueError("Invalid payload format")

    if action == "validate_tax_matrix_consistency":
        ncm = payload.get("ncm_code", "")
        cest = payload.get("cest_code", "")
        origin = payload.get("origin_state", "SP")
        dest = payload.get("destination_state", "SP")
        
        audit = _calculate_tax_risk(ncm, cest, origin, dest)
        return {"action": action, "status": "success", "audit_result": audit}

    elif action == "sync_ncm_cest_updates":
        # Placeholder for API sync logic
        token = tenant_ctx.get("access_token")
        return {
            "action": action,
            "synced": True if token else False,
            "message": "NCM/CEST tables updated" if token else "Offline mode: local cache used"
        }

    elif action == "block_invalid_nfe_submission":
        is_simples = payload.get("is_simples_nacional", True)
        audit = _calculate_tax_risk(payload.get("ncm_code", ""), payload.get("cest_code", ""), "", "")
        blocked = audit["risk_level"] == "HIGH"
        return {
            "action": action,
            "blocked": blocked,
            "reason": "Fiscal inconsistency detected" if blocked else None,
            "nfe_id": payload.get("product_id")
        }

    return {"action": action, "status": "unknown_action", "handled": False}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classifies and processes incoming Bling ERP webhooks."""
    valid_events = ["order.created", "invoice.issued", "payment.received"]
    
    if event_type not in valid_events:
        return {"handled": False, "event_type": event_type, "reason": "unsupported_event"}

    # Logic: If order created, trigger immediate fiscal audit
    result = {}
    if event_type == "order.created":
        result = execute_action("validate_tax_matrix_consistency", {
            "ncm_code": payload.get("ncm", "0000.00.00"),
            "cest_code": payload.get("cest", "00.000.00"),
            "origin_state": payload.get("uf", "SP")
        }, tenant_ctx)

    return {
        "handled": True,
        "event_type": event_type,
        "processed_at": datetime.utcnow().isoformat(),
        "audit_summary": result
    }

def calculate_margin_waterfall(sale_price: float, costs: float, tax_rate: float) -> Dict[str, Decimal]:
    """Calculates net margin after accounting for taxes and base costs."""
    price = Decimal(str(sale_price))
    cost = Decimal(str(costs))
    tax = price * Decimal(str(tax_rate))
    net = price - cost - tax
    return {
        "gross_revenue": price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "tax_deduction": tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "net_margin": net.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    }