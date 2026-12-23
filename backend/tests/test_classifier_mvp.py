import pytest

from app.api import projects
from app.classification.classifier import classify_description
from app.models.requests import ClassifyRequest


def test_ecommerce_description_is_classified_to_ecommerce():
    result = classify_description("أريد إنشاء متجر إلكتروني يحتوي على مستخدمين ومنتجات وطلبات ومدفوعات.")
    assert result.domain == "ecommerce"
    assert result.confidence >= 0.5
    assert "users" in result.entities
    assert "products" in result.entities
    assert "orders" in result.entities
    assert "payments" in result.entities


def test_unknown_description_falls_back_to_custom():
    result = classify_description("أريد نظامًا خاصًا جدًا لأتمتة عمليات غير محددة.")
    assert result.domain == "custom"
    assert result.confidence >= 0


def test_api_classify_request_shape_is_supported():
    request = ClassifyRequest(description="أريد متجرًا إلكترونيًا مع مستخدمين ومنتجات وطلبات")
    assert request.description

    result = projects.classify_api(request)
    assert result.domain in {"ecommerce", "custom"}
    assert isinstance(result.confidence, float)
