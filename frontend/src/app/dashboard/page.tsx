"use client";

import { useEffect, useMemo, useState } from "react";
import {
  getCurrentUser,
  listProjects,
  logoutAccount,
  type AuthUser,
  type Project,
} from "@/lib/api";

const startProjectHref = "/?step=project";

function initials(user: AuthUser) {
  const label = user.full_name?.trim() || user.email;
  return label
    .split(/[\s@._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toLocaleUpperCase())
    .join("");
}

function projectHref(project: Project, intent: "open" | "designer" | "ai" = "open") {
  const section = intent === "designer" ? "designer" : intent === "ai" ? "agent" : "overview";
  return `/projects/${encodeURIComponent(project.id)}/workspace?section=${section}`;
}

function formatDate(value?: string) {
  if (!value) return "غير متاح";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "غير متاح";
  return new Intl.DateTimeFormat("ar", {
    year: "numeric",
    month: "short",
    day: "numeric",
  }).format(date);
}

function Icon({ children }: { children: React.ReactNode }) {
  return (
    <span aria-hidden="true" className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--bg-soft)] text-[var(--brass)]">
      {children}
    </span>
  );
}

function QuickAction({
  href,
  title,
  description,
  icon,
}: {
  href: string;
  title: string;
  description: string;
  icon: string;
}) {
  return (
    <a
      href={href}
      className="group flex min-h-28 items-start gap-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 transition hover:-translate-y-0.5 hover:border-[var(--border-strong)] hover:bg-[var(--surface-hover)]"
    >
      <Icon>{icon}</Icon>
      <span>
        <span className="block font-semibold text-[var(--text)]">{title}</span>
        <span className="mt-1 block text-sm leading-6 text-[var(--muted)]">{description}</span>
      </span>
    </a>
  );
}

function ProjectCard({ project }: { project: Project }) {
  return (
    <article className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 transition hover:border-[var(--border-strong)]">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <Icon>DB</Icon>
          <div className="min-w-0">
            <h3 className="truncate font-semibold">{project.name}</h3>
            <p className="mt-1 truncate text-sm text-[var(--muted)]">
              {project.dbms_type?.toUpperCase() || "محرك قاعدة البيانات غير محدد"}
            </p>
          </div>
        </div>
        <a className="btn-secondary px-4 py-2 text-sm" href={projectHref(project)}>
          فتح المشروع
        </a>
      </div>
      <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2 border-t border-[var(--border)] pt-4 text-sm text-[var(--muted)]">
        {typeof project.table_count === "number" && (
          <span>{project.table_count} جدول</span>
        )}
        <span>آخر تحديث: {formatDate(project.updated_at)}</span>
      </div>
    </article>
  );
}

export default function DashboardPage() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [profileOpen, setProfileOpen] = useState(false);

  async function loadDashboard() {
    setLoading(true);
    setError("");
    try {
      const currentUser = await getCurrentUser();
      if (!currentUser) {
        window.location.href = "/login";
        return;
      }
      const userProjects = await listProjects();
      setUser(currentUser);
      setProjects(userProjects);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذر تحميل لوحة التحكم");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  const analysisCount = useMemo(
    () => projects.filter((project) => project.has_ai_analysis === true).length,
    [projects],
  );
  const recentProjects = projects.slice(0, 5);
  const latestSchemaProject = projects.find(
    (project) => typeof project.table_count === "number",
  );
  const displayName = user?.full_name?.trim() || user?.email || "مرحبًا";

  async function handleLogout() {
    try {
      await logoutAccount();
      window.location.href = "/login";
    } catch (err) {
      setError(err instanceof Error ? err.message : "تعذر تسجيل الخروج");
    }
  }

  return (
    <div className="min-h-screen md:flex">
      <aside className="hidden w-64 shrink-0 flex-col border-l border-[var(--border)] bg-[var(--bg-soft)] p-5 md:flex">
        <a href="/dashboard" className="mb-10 flex items-center gap-3">
          <span className="brand-mark" aria-hidden="true">S</span>
          <span className="text-xl font-bold gradient-text">SeedForge</span>
        </a>
        <nav className="space-y-2" aria-label="التنقل الرئيسي">
          <a href="/dashboard" className="flex items-center gap-3 rounded-lg border border-[var(--border-strong)] bg-[var(--ember-soft)] px-3 py-3 font-medium text-[var(--ember)]">
            <span aria-hidden="true">⌂</span> لوحة التحكم
          </a>
          <a href="#projects" className="flex items-center gap-3 rounded-lg px-3 py-3 text-[var(--muted)] transition hover:bg-[var(--surface)] hover:text-[var(--text)]">
            <span aria-hidden="true">＋</span> مشاريعي
          </a>
        </nav>
        <div className="mt-auto rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <p className="text-sm font-semibold">ابدأ مشروعًا جديدًا</p>
          <p className="mt-1 text-xs leading-5 text-[var(--muted)]">استورد مخططك وابدأ إنشاء البيانات.</p>
          <a href={startProjectHref} className="btn-primary mt-4 block text-center text-sm">إنشاء مشروع</a>
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-5 sm:p-8 lg:p-10">
        <header className="mb-9 flex flex-wrap items-center justify-between gap-4">
          <div className="md:hidden">
            <a href="/dashboard" className="text-xl font-bold gradient-text">SeedForge</a>
          </div>
          <div className="hidden md:block">
            <p className="text-sm text-[var(--muted)]">مساحة العمل</p>
            <h1 className="mt-1 text-2xl font-bold">لوحة التحكم</h1>
          </div>
          <div className="relative mr-auto flex items-center gap-3">
            <a href={startProjectHref} className="btn-primary px-4 py-2 text-sm">＋ مشروع جديد</a>
            <button
              type="button"
              className="flex items-center gap-3 rounded-full border border-[var(--border)] bg-[var(--surface)] py-1.5 pl-3 pr-1.5 text-right"
              aria-expanded={profileOpen}
              onClick={() => setProfileOpen((open) => !open)}
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--brass-soft)] text-sm font-semibold text-[var(--brass)]">
                {user ? initials(user) : "…"}
              </span>
              <span className="hidden max-w-48 truncate text-sm sm:block">{displayName}</span>
            </button>
            {profileOpen && (
              <div className="absolute left-0 top-full z-10 mt-2 min-w-56 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-2 shadow-xl">
                <p className="truncate px-3 py-2 text-xs text-[var(--muted)]">{user?.email}</p>
                <button type="button" onClick={handleLogout} className="w-full rounded-lg px-3 py-2 text-right text-sm text-[var(--danger)] hover:bg-[var(--danger-soft)]">
                  تسجيل الخروج
                </button>
              </div>
            )}
          </div>
        </header>

        <section className="mb-8 flex flex-wrap items-end justify-between gap-5">
          <div>
            <p className="mb-2 text-sm text-[var(--brass)]">مساحة عملك جاهزة</p>
            <h2 className="text-3xl font-bold sm:text-4xl">أهلًا، {displayName}</h2>
            <p className="mt-3 max-w-2xl text-[var(--muted)]">تابع مشاريع قواعد البيانات أو ابدأ مساحة عمل جديدة.</p>
          </div>
          <a href={startProjectHref} className="btn-primary">＋ إنشاء مشروع جديد</a>
        </section>

        {error && (
          <section role="alert" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--danger)]/30 bg-[var(--danger-soft)] p-4 text-sm text-[var(--danger)]">
            <span>{error}</span>
            <button type="button" className="btn-secondary px-3 py-1.5 text-sm" onClick={() => void loadDashboard()}>إعادة المحاولة</button>
          </section>
        )}

        {loading ? (
          <section className="grid gap-4 sm:grid-cols-2" aria-live="polite" aria-label="جار تحميل لوحة التحكم">
            {[1, 2].map((item) => <div key={item} className="h-32 animate-pulse rounded-xl border border-[var(--border)] bg-[var(--surface)]" />)}
            <div className="h-56 animate-pulse rounded-xl border border-[var(--border)] bg-[var(--surface)] sm:col-span-2" />
          </section>
        ) : (
          <>
            <section className="mb-9 grid gap-4 sm:grid-cols-2 lg:grid-cols-3" aria-label="إحصائيات المشاريع">
              <article className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5">
                <p className="text-sm text-[var(--muted)]">إجمالي المشاريع</p>
                <p className="mt-3 font-mono text-3xl font-semibold">{projects.length}</p>
                <p className="mt-2 text-xs text-[var(--muted-dim)]">مشاريعك المرتبطة بحسابك</p>
              </article>
              {projects.some((project) => typeof project.has_ai_analysis === "boolean") && (
                <article className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5">
                  <p className="text-sm text-[var(--muted)]">تحليلات AI</p>
                  <p className="mt-3 font-mono text-3xl font-semibold">{analysisCount}</p>
                  <p className="mt-2 text-xs text-[var(--muted-dim)]">نتائج التحليل المحفوظة في مشاريعك</p>
                </article>
              )}
            </section>

            <section className="mb-10">
              <div className="mb-4 flex items-end justify-between gap-4">
                <div>
                  <h2 className="text-xl font-bold">إجراءات سريعة</h2>
                  <p className="mt-1 text-sm text-[var(--muted)]">ابدأ من المسار الذي يناسبك.</p>
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                <QuickAction href={startProjectHref} title="إنشاء مشروع" description="ابدأ مشروعًا جديدًا وقم بإعداد مخططه." icon="＋" />
                <QuickAction href={`${startProjectHref}&next=import`} title="استيراد SQL" description="أنشئ مشروعًا ثم ارفع ملف SQL لتحليله." icon="SQL" />
                <QuickAction
                  href={latestSchemaProject ? projectHref(latestSchemaProject, "designer") : startProjectHref}
                  title="مصمم قاعدة البيانات"
                  description="افتح مساحة مخطط مشروعك لمتابعة العمل."
                  icon="DB"
                />
                <QuickAction
                  href={latestSchemaProject ? projectHref(latestSchemaProject, "ai") : startProjectHref}
                  title="وكيل قواعد البيانات AI"
                  description="تابع تحليل المخطط للمشروع الذي تعمل عليه."
                  icon="AI"
                />
              </div>
            </section>

            <section id="projects">
              <div className="mb-4 flex items-end justify-between gap-4">
                <div>
                  <h2 className="text-xl font-bold">مشاريعي الأخيرة</h2>
                  <p className="mt-1 text-sm text-[var(--muted)]">أحدث مشاريعك حسب وقت آخر تحديث.</p>
                </div>
              </div>

              {recentProjects.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--surface)] px-6 py-14 text-center">
                  <div className="brand-mark mx-auto mb-5 text-xl text-[var(--brass)]" aria-hidden="true">S</div>
                  <h3 className="text-xl font-semibold">أهلًا بك في SeedForge</h3>
                  <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-[var(--muted)]">لا توجد مشاريع بعد. أنشئ أول مشروع لك لرفع مخطط قاعدة البيانات وتحليله.</p>
                  <a href={startProjectHref} className="btn-primary mt-6 inline-block">إنشاء مشروعك الأول</a>
                </div>
              ) : (
                <div className="grid gap-3 lg:grid-cols-2">
                  {recentProjects.map((project) => <ProjectCard key={project.id} project={project} />)}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
