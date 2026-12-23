import json

from app.classification.classifier import classify_description
from app.models.requests import ClassifyRequest


def test_ecommerce_classification():
    result = classify_description("أريد إنشاء متجر إلكتروني يحتوي على مستخدمين ومنتجات وطلبات ومدفوعات.")
    assert result.domain == "ecommerce"
    assert result.entities
    assert "users" in result.entities
    assert "products" in result.entities
    assert "orders" in result.entities
    assert "payments" in result.entities
    assert 0 <= result.confidence <= 1


def test_education_classification():
    result = classify_description("منصة تعليمية فيها طلاب ومدرسين ودورات واختبارات")
    assert result.domain == "education"
    assert set(["students", "teachers", "courses", "lessons", "quizzes", "questions", "answers"]) <= set(result.entities)
    assert result.domain in {"education"}
    assert 0 <= result.confidence <= 1


def test_banking_classification():
    result = classify_description("نظام مصرفي مع حسابات ومعاملات وتحويلات وبطاقات")
    assert result.domain == "banking"
    assert "accounts" in result.entities or "transactions" in result.entities
    assert 0 <= result.confidence <= 1


def test_unknown_description_falls_back_to_generic_or_custom():
    result = classify_description("نظام غير محدد لتسجيل أشياء كثيرة")
    assert result.domain in {"generic", "custom"}
    assert 0 <= result.confidence <= 1


def test_empty_description_returns_safe_result():
    result = classify_description("")
    assert result.domain == "generic"
    assert result.entities == []
    assert result.keywords == []
    assert result.suggested_data_types == {}
    assert result.explanation


def test_multiple_entities_are_detected_independently_of_domain():
    result = classify_description("وحدة إدارة شؤون الموظفين ودورات وطلاب ومشاريع")
    entities = set(result.entities)
    assert entities
    assert len(entities) > 1
    assert 0 <= result.confidence <= 1


def test_confidence_is_calculated_and_bounded():
    result = classify_description("متجر إلكتروني لمنتجات وطلبات")
    assert 0 <= result.confidence <= 1
    assert isinstance(result.confidence, float)


def test_classify_request_model_accepts_text_input():
    request = ClassifyRequest(description="منصة تعليمية فيها طلاب ومدرسين")
    assert request.description
