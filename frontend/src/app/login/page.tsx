"use client";

import { useEffect, useState } from "react";
import { getCurrentUser, loginAccount, registerAccount } from "@/lib/api";

export default function LoginPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getCurrentUser().then((user) => {
      if (user) window.location.href = "/dashboard";
    });
  }, []);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      if (mode === "register") {
        await registerAccount({
          email,
          password,
          full_name: fullName.trim() || undefined,
        });
      } else {
        await loginAccount({ email, password });
      }
      window.location.href = "/dashboard";
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <section className="card w-full max-w-md">
        <div className="mb-6 text-center">
          <span className="brand-mark mx-auto mb-4" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
              <path d="M12 2c2.5 3 4 6.2 4 9a4 4 0 1 1-8 0c0-2.8 1.5-6 4-9Z" stroke="var(--ember)" strokeWidth="1.5" />
              <path d="M12 15v7M8.5 22h7" stroke="var(--brass)" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          </span>
          <h1 className="text-2xl font-bold gradient-text">SeedForge</h1>
          <p className="mt-2 text-sm text-[var(--muted)]">
            {mode === "login" ? "سجل الدخول إلى حسابك" : "أنشئ حسابًا جديدًا"}
          </p>
        </div>

        <div className="mb-6 grid grid-cols-2 rounded-lg border border-[var(--border)] p-1">
          <button
            type="button"
            className={`rounded-md px-3 py-2 text-sm ${mode === "login" ? "bg-[var(--ember-soft)] text-[var(--ember)]" : "text-[var(--muted)]"}`}
            onClick={() => setMode("login")}
          >
            تسجيل الدخول
          </button>
          <button
            type="button"
            className={`rounded-md px-3 py-2 text-sm ${mode === "register" ? "bg-[var(--ember-soft)] text-[var(--ember)]" : "text-[var(--muted)]"}`}
            onClick={() => setMode("register")}
          >
            إنشاء حساب
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-[var(--danger)]/30 bg-[var(--danger-soft)] p-3 text-sm text-[var(--danger)]">
            {error}
          </div>
        )}

        <form className="space-y-4" onSubmit={handleSubmit}>
          {mode === "register" && (
            <div>
              <label className="mb-1 block text-sm text-[var(--muted)]">الاسم</label>
              <input className="input" value={fullName} onChange={(event) => setFullName(event.target.value)} placeholder="الاسم الكامل" />
            </div>
          )}
          <div>
            <label className="mb-1 block text-sm text-[var(--muted)]">البريد الإلكتروني</label>
            <input className="input" type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="name@example.com" dir="ltr" />
          </div>
          <div>
            <label className="mb-1 block text-sm text-[var(--muted)]">كلمة المرور</label>
            <input className="input" type="password" required minLength={mode === "register" ? 8 : 1} maxLength={128} autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={(event) => setPassword(event.target.value)} dir="ltr" />
          </div>
          <button className="btn-primary w-full" type="submit" disabled={loading}>
            {loading ? "جارٍ المتابعة..." : mode === "login" ? "تسجيل الدخول" : "إنشاء الحساب"}
          </button>
        </form>

        <div className="my-5 flex items-center gap-3">
          <div className="h-px flex-1 bg-[var(--border)]" />
          <span className="text-xs text-[var(--muted)]">أو</span>
          <div className="h-px flex-1 bg-[var(--border)]" />
        </div>

        <button
          type="button"
          className="btn-secondary w-full"
          onClick={() => {
            window.location.href = "/api/auth/google/start";
          }}
        >
          المتابعة باستخدام Google
        </button>
      </section>
    </main>
  );
}
