from dataclasses import dataclass, field


@dataclass(frozen=True)
class DomainPattern:
    domain: str
    label: str
    keywords: tuple[str, ...]
    entity_patterns: tuple[str, ...]
    suggested_data_types: dict[str, str] = field(default_factory=dict)


DOMAIN_CONFIG: dict[str, DomainPattern] = {
    "ecommerce": DomainPattern(
        domain="ecommerce",
        label="E-Commerce",
        keywords=(
            "shop", "store", "ecommerce", "commerce", "products", "product", "orders", "order",
            "customers", "customer", "users", "user", "cart", "checkout", "payments", "payment",
            "shipping", "delivery", "catalog", "inventory", "items", "basket",
            "متجر", "تجارة", "منتجات", "منتج", "طلبات", "طلب", "عملاء", "عميل", "مستخدم", "مستخدمين",
            "سلة", "دفع", "مدفوعات", "خدمة", "توصيل", "شحن"
        ),
        entity_patterns=(
            "users", "customers", "orders", "products", "payments", "cart", "shipping", "categories"
        ),
        suggested_data_types={
            "email": "email",
            "price": "decimal",
            "created_at": "datetime",
            "status": "enum",
        },
    ),
    "education": DomainPattern(
        domain="education",
        label="Education",
        keywords=(
            "education", "school", "university", "students", "student", "teachers", "teacher",
            "courses", "course", "lessons", "lesson", "learning", "learn", "quizzes", "quiz",
            "questions", "question", "answers", "answer", "class", "classroom",
            "تعليم", "مدرسة", "جامعة", "طلاب", "طالب", "مدرسين", "مدرس", "دورات", "دورة", "حصة", "حصص",
            "اختبارات", "اختبار", "أسئلة", "سؤال", "إجابات", "إجابة", "صف", "قاعة"
        ),
        entity_patterns=(
            "students", "teachers", "courses", "lessons", "quizzes", "questions", "answers", "classrooms"
        ),
        suggested_data_types={
            "email": "email",
            "created_at": "datetime",
            "grade": "decimal",
            "status": "enum",
        },
    ),
    "healthcare": DomainPattern(
        domain="healthcare",
        label="Healthcare",
        keywords=(
            "healthcare", "hospital", "clinic", "patient", "patients", "doctor", "doctors",
            "appointments", "appointment", "medical", "care", "diagnosis", "records", "record",
            "صحة", "مستشفى", "عيادة", "مريض", "مرضى", "طبيب", "أطباء", "مواعيد", "موعد", "تشخيص", "سجل", "سجلات"
        ),
        entity_patterns=(
            "patients", "doctors", "appointments", "medical_records", "diagnosis", "care_plans"
        ),
        suggested_data_types={
            "email": "email",
            "birth_date": "datetime",
            "status": "enum",
            "diagnosis": "text",
        },
    ),
    "banking": DomainPattern(
        domain="banking",
        label="Banking",
        keywords=(
            "bank", "banking", "account", "accounts", "transaction", "transactions", "transfer",
            "card", "cards", "credit", "debit", "loan", "loans", "deposit", "withdrawal", "balance",
            "بنك", "حساب", "حسابات", "معاملة", "معاملات", "تحويل", "بطاقة", "بطاقات", "قرض", "قروض", "رصيد"
        ),
        entity_patterns=(
            "accounts", "transactions", "cards", "customers", "loans", "balances"
        ),
        suggested_data_types={
            "amount": "decimal",
            "created_at": "datetime",
            "status": "enum",
            "email": "email",
        },
    ),
    "social_media": DomainPattern(
        domain="social_media",
        label="Social Media",
        keywords=(
            "social", "social media", "posts", "post", "feeds", "feed", "followers", "follower",
            "likes", "content", "profile", "profiles", "messages", "chat", "groups", "community",
            "وسائط اجتماعية", "منشورات", "منشور", "تغذية", "متابعين", "متابع", "إعجابات", "ملف", "ملفات",
            "رسائل", "دردشة", "مجموعات", "مجتمع"
        ),
        entity_patterns=(
            "users", "posts", "profiles", "messages", "groups", "comments", "followers"
        ),
        suggested_data_types={
            "email": "email",
            "created_at": "datetime",
            "content": "text",
            "status": "enum",
        },
    ),
    "inventory": DomainPattern(
        domain="inventory",
        label="Inventory",
        keywords=(
            "inventory", "stock", "warehouse", "products", "product", "items", "item", "materials",
            "suppliers", "supplier", "orders", "purchase", "sales", "stock_level",
            "مخزون", "مستودع", "منتجات", "منتج", "عناصر", "عنصر", "مواد", "مورد", "موردين", "طلبات", "شراء", "مبيعات"
        ),
        entity_patterns=(
            "products", "stock", "suppliers", "items", "warehouses", "orders"
        ),
        suggested_data_types={
            "price": "decimal",
            "quantity": "integer",
            "created_at": "datetime",
            "status": "enum",
        },
    ),
    "hr": DomainPattern(
        domain="hr",
        label="Human Resources",
        keywords=(
            "hr", "human resources", "employees", "employee", "recruitment", "candidate", "candidates",
            "attendance", "payroll", "salary", "performance", "departments", "department", "roles",
            "موارد بشرية", "موظفون", "موظف", "توظيف", "مرشح", "مرشحين", "حضور", "رواتب", "راتب", "أداء", "أقسام", "قسم", "أدوار"
        ),
        entity_patterns=(
            "employees", "departments", "roles", "attendance", "payroll", "candidates"
        ),
        suggested_data_types={
            "email": "email",
            "salary": "decimal",
            "hire_date": "datetime",
            "status": "enum",
        },
    ),
    "logistics": DomainPattern(
        domain="logistics",
        label="Logistics",
        keywords=(
            "logistics", "delivery", "warehouse", "transport", "fleet", "shipment", "shipments",
            "routes", "route", "drivers", "driver", "tracking", "orders", "order",
            "لوجستيات", "توصيل", "خدمة", "شحن", "مخزن", "مستودع", "رحلات", "مسارات", "سائق", "سائقين", "تتبع", "طلبات"
        ),
        entity_patterns=(
            "orders", "shipments", "routes", "drivers", "warehouses", "tracking"
        ),
        suggested_data_types={
            "created_at": "datetime",
            "status": "enum",
            "quantity": "integer",
            "price": "decimal",
        },
    ),
    "booking": DomainPattern(
        domain="booking",
        label="Booking",
        keywords=(
            "booking", "bookings", "reservation", "reservations", "hotel", "room", "rooms",
            "schedule", "sessions", "calendar", "travel", "trip", "appointments", "appointment",
            "حجز", "حجوزات", "حجز", "إقامة", "غرفة", "غرف", "جدول", "مجلس", "تقويم", "رحلة", "رحلات", "مواعيد"
        ),
        entity_patterns=(
            "customers", "bookings", "reservations", "hotels", "rooms", "appointments"
        ),
        suggested_data_types={
            "created_at": "datetime",
            "status": "enum",
            "price": "decimal",
            "email": "email",
        },
    ),
    "custom": DomainPattern(
        domain="custom",
        label="Custom",
        keywords=(
            "custom", "personalized", "special", "specific", "business", "workflow", "automation",
            "specialized", "unique", "requirement", "requirements", "need", "needs", "automation",
            "أريد", "أحتاج", "أبني", "أنشئ", "مشروع", "نظام", "خاص", "مخصص", "تخصيص", "تلقائي", "أتمتة", "متطلبات"
        ),
        entity_patterns=(
            "users", "records", "operations", "workflow", "custom_entities"
        ),
        suggested_data_types={
            "created_at": "datetime",
            "status": "enum",
            "name": "text",
        },
    ),
    "generic": DomainPattern(
        domain="generic",
        label="Generic",
        keywords=(
            "system", "platform", "records", "users", "data", "operations", "application", "service",
            "نظام", "منصة", "سجلات", "بيانات", "عمليات", "تطبيق", "خدمة"
        ),
        entity_patterns=(
            "users", "records", "system", "data", "operations"
        ),
        suggested_data_types={
            "created_at": "datetime",
            "status": "enum",
        },
    ),
}

ENTITY_PATTERNS = {
    "users": {"users", "user", "accounts", "account", "members", "member", "مستخدم", "مستخدمين", "عضو", "أعضاء"},
    "customers": {"customers", "customer", "زبائن", "زبون", "عملاء"},
    "students": {"students", "student", "طلاب", "طالب"},
    "teachers": {"teachers", "teacher", "instructors", "instructor", "مدرسين", "مدرس", "معلم", "معلمين"},
    "courses": {"courses", "course", "دورات", "دورة"},
    "lessons": {"lessons", "lesson", "حصص", "حصة"},
    "quizzes": {"quizzes", "quiz", "اختبارات", "اختبار"},
    "questions": {"questions", "question", "أسئلة", "سؤال"},
    "answers": {"answers", "answer", "إجابات", "إجابة"},
    "products": {"products", "product", "items", "item", "منتجات", "منتج", "عناصر", "عنصر"},
    "orders": {"orders", "order", "transactions", "transaction", "طلبات", "طلب", "معاملات", "معاملة"},
    "payments": {"payments", "payment", "مدفوعات", "دفع"},
    "patients": {"patients", "patient", "مرضى", "مريض"},
    "doctors": {"doctors", "doctor", "أطباء", "طبيب"},
    "appointments": {"appointments", "appointment", "مواعيد", "موعد"},
    "medical_records": {"medical records", "record", "records", "سجل", "سجلات", "تاريخ طبي"},
    "accounts": {"accounts", "account", "حساب", "حسابات"},
    "transactions": {"transactions", "transaction", "معاملات", "معاملة"},
    "cards": {"cards", "card", "بطاقات", "بطاقة"},
    "loans": {"loans", "loan", "قروض", "قرض"},
    "balances": {"balances", "balance", "أرصدة", "رصيد"},
    "posts": {"posts", "post", "منشورات", "منشور"},
    "profiles": {"profiles", "profile", "ملفات", "ملف"},
    "messages": {"messages", "message", "رسائل", "رسالة"},
    "groups": {"groups", "group", "مجموعات", "مجموعة"},
    "comments": {"comments", "comment", "تعليقات", "تعليق"},
    "followers": {"followers", "follower", "متابعين", "متابع"},
    "warehouse": {"warehouse", "warehouses", "مستودع", "مستودعات"},
    "supplier": {"suppliers", "supplier", "مورد", "موردين"},
    "stock": {"stock", "stock level", "مخزون", "جرد"},
    "employees": {"employees", "employee", "موظفون", "موظف"},
    "departments": {"departments", "department", "أقسام", "قسم"},
    "roles": {"roles", "role", "أدوار", "دور"},
    "candidates": {"candidates", "candidate", "مرشحين", "مرشح"},
    "shipments": {"shipments", "shipment", "شحنات", "شحنة"},
    "routes": {"routes", "route", "مسارات", "مسار"},
    "drivers": {"drivers", "driver", "سائق", "سائقين"},
    "tracking": {"tracking", "تتبع"},
    "travel": {"travel", "trips", "trip", "رحلة", "رحلات"},
    "booking": {"booking", "bookings", "reservation", "reservations", "حجوزات", "حجز"},
}
