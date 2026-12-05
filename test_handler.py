import pytest
from handler import execute_action, handle_webhook, calculate_margin_waterfall
from decimal import Decimal

def test_validate_tax_matrix_consistency_success():
    """Test primary fiscal validation with valid NCM/CEST codes."""
    payload = {
        "product_id": "123456789",
        "ncm_code": "8517.12.31",
        "cest_code": "21.054.00",
        "origin_state": "SP",
        "destination_state": "RJ",
        "is_simples_nacional": True,
        "check_date": "2023-10-27"
    }
    result = execute_action("validate_tax_matrix_consistency", payload, {})
    
    assert result["status"] == "success"
    assert result["audit_result"]["risk_level"] == "LOW"
    assert result["audit_result"]["score"] == 0
    assert result["audit_result"]["requires_manual_review"] is False
    assert "timestamp" in result["audit_result"]

def test_sync_ncm_cest_updates_logic():
    """Test sync action with and without tenant context."""
    # Case: With token
    res_with_token = execute_action("sync_ncm_cest_updates", {}, {"access_token": "secret_123"})
    assert res_with_token["synced"] is True
    assert "updated" in res_with_token["message"]
    
    # Case: Without token
    res_no_token = execute_action("sync_ncm_cest_updates", {}, {})
    assert res_no_token["synced"] is False
    assert "Offline" in res_no_token["message"]

def test_block_invalid_nfe_submission_high_risk():
    """Test blocking logic for invalid NCM/CEST formats."""
    payload = {
        "product_id": "999",
        "ncm_code": "INVALID",
        "cest_code": "00.000.00",
        "is_simples_nacional": True
    }
    result = execute_action("block_invalid_nfe_submission", payload, {})
    
    assert result["blocked"] is True
    assert result["nfe_id"] == "999"
    assert result["reason"] == "Fiscal inconsistency detected"

def test_handle_webhook_order_created():
    """Test webhook processing for order creation."""
    payload = {
        "ncm": "1234.56.78",
        "cest": "12.345.67",
        "uf": "MG"
    }
    result = handle_webhook("order.created", payload, {"access_token": "abc"})
    
    assert result["handled"] is True
    assert result["event_type"] == "order.created"
    assert result["audit_summary"]["status"] == "success"
    assert result["audit_summary"]["audit_result"]["risk_level"] == "LOW"

def test_handle_webhook_unsupported_event():
    """Test resilience against unsupported webhook events."""
    result = handle_webhook("unknown.event", {}, {})
    assert result["handled"] is False
    assert result["reason"] == "unsupported_event"

def test_calculate_margin_waterfall_precision():
    """Test financial calculation precision and rounding."""
    result = calculate_margin_waterfall(100.00, 40.00, 0.15)
    
    assert result["gross_revenue"] == Decimal("100.00")
    assert result["tax_deduction"] == Decimal("15.00")
    assert result["net_margin"] == Decimal("45.00")

def test_invalid_payload_handling():
    """Test that invalid payload types raise ValueError."""
    with pytest.raises(ValueError, match="Invalid payload format"):
        execute_action("validate_tax_matrix_consistency", "not_a_dict", {})

def test_boundary_risk_assessment():
    """Test edge cases for NCM/CEST regex validation."""
    # Empty strings
    res = execute_action("validate_tax_matrix_consistency", {"ncm_code": "", "cest_code": ""}, {})
    assert res["audit_result"]["score"] == 95
    assert res["audit_result"]["risk_level"] == "HIGH"
    
    # Malformed strings
    res_malformed = execute_action("validate_tax_matrix_consistency", {"ncm_code": "123", "cest_code": "123"}, {})
    assert res_malformed["audit_result"]["score"] == 95

def test_unknown_action_handling():
    """Test behavior when an undefined action is passed."""
    result = execute_action("do_nothing", {}, {})
    assert result["status"] == "unknown_action"
    assert result["handled"] is False