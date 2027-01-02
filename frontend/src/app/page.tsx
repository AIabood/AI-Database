"use client";

import { useEffect, useState } from "react";
import {
  aiUnderstand,
  buildPlan,
  connectMySQL,
  createProject,
  exportData,
  startGeneration,
  uploadSchema,
  getCurrentUser,
  logoutAccount,
  type AuthUser,
  type AnalysisReport,
  type DomainUnderstanding,
  type ExecutionReport,
  type GenerationPlan,
  type SchemaModel,
} from "@/lib/api";
import { Card, StatBadge, type Step, STEPS } from "@/components/Wizard";

const stageMeta: Record<Step, { title: string; description: string }> = {
  welcome: { title: "ابدأ", description: "أنشئ مشروعًا جديدًا وسرّع العملية" },
  project: { title: "المشروع", description: "اكتب معلومات المشروع الأساسية" },
  import: { title: "الاستيراد", description: "ارفع ملف SQL أو اربط MySQL" },
  analyze: { title: "التحليل", description: "اعرض نظرة سريعة على هيكل القاعدة" },
  understand: { title: "الفهم", description: "اكتشف الكيانات والسياق الذكي" },
  configure: { title: "الإعداد", description: "حدد حجم البيانات المطلوب" },
  plan: { title: "الخطة", description: "راجع الخطة قبل التوليد" },
  generate: { title: "التوليد", description: "ابدأ إنشاء البيانات" },
  validate: { title: "التحقق", description: "تحقق من النتائج قبل التصدير" },
  export: { title: "التصدير", description: "احفظ البيانات بصيغة مناسبة" },
  report: { title: "النتيجة", description: "شاهد النتيجة النهائية" },
};

export default function HomePage() {
  const [authLoading, setAuthLoading] = useState(true);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [step, setStep] = useState<Step>("welcome");
  const [projectId, setProjectId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [dbConnected, setDbConnected] = useState(true);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [projectType, setProjectType] = useState("ecommerce");

  const [importMode, setImportMode] = useState<"file" | "mysql">("file");
  const [sqlFile, setSqlFile] = useState<File | null>(null);
  const [mysqlHost, setMysqlHost] = useState("localhost");
  const [mysqlPort, setMysqlPort] = useState("3306");
  const [mysqlDb, setMysqlDb] = useState("");
  const [mysqlUser, setMysqlUser] = useState("root");
  const [mysqlPass, setMysqlPass] = useState("");
  const [dbConnectionMessage, setDbConnectionMessage] = useState("");

  const [analysis, setAnalysis] = useState<AnalysisReport | null>(null);
  const [schema, setSchema] = useState<SchemaModel | null>(null);
  const [domain, setDomain] = useState<DomainUnderstanding | null>(null);
  const [language, setLanguage] = useState("ar");
  const [mode, setMode] = useState("development");
  const [userCount, setUserCount] = useState(100);
  const [productCount, setProductCount] = useState(50);
  const [orderCount, setOrderCount] = useState(200);

  const [plan, setPlan] = useState<GenerationPlan | null>(null);
  const [report, setReport] = useState<ExecutionReport | null>(null);
  const [validationIssues, setValidationIssues] = useState<{ message: string }[]>([]);
  const [exportContent, setExportContent] = useState("");
  const [exportHost, setExportHost] = useState("localhost");
  const [exportPort, setExportPort] = useState("3306");
  const [exportDb, setExportDb] = useState("");
  const [exportUser, setExportUser] = useState("root");
  const [exportPass, setExportPass] = useState("");

  const currentStage = stageMeta[step];
  const progressPercent = Math.round(((STEPS.indexOf(step) + 1) / (STEPS.length - 1)) * 100);
  const railSteps = STEPS.filter((s) => s !== "welcome");
  const currentRailIndex = railSteps.findIndex((s) => s === step);

  useEffect(() => {
    getCurrentUser().then((user) => {
      setAuthUser(user);
      setAuthLoading(false);
      if (!user) window.location.href = "/login";
    });
  }, []);

  useEffect(() => {
    if (!authUser) return;
    const params = new URLSearchParams(window.location.search);
    const initialStep = params.get("step");
    if (initialStep === "project") {
      setStep("project");
    }

    const requestedProjectId = params.get("project_id");
    if (requestedProjectId) {
      const intent = params.get("intent");
      const section = intent === "designer" ? "designer" : intent === "ai" ? "agent" : "overview";
      window.location.replace(
        `/projects/${encodeURIComponent(requestedProjectId)}/workspace?section=${section}`,
      );
    }
  }, [authUser]);

  async function handleLogout() {
    await logoutAccount();
    window.location.href = "/login";
  }

  if (authLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center">
        <p className="text-sm text-[var(--muted)]">جارٍ التحقق من الجلسة...</p>
      </main>
    );
  }

  if (!authUser) {
    return null;
  }

  async function handleConnectDatabaseFirst() {
    setLoading(true);
    setError("");
    try {
      const safeName = name.trim() || mysqlDb.trim() || `Database-${Date.now()}`;
      const project = await createProject({
        name: safeName,
        description: description.trim() || `Database connection: ${mysqlDb}`,
        project_type: projectType,
      });

      const result = await connectMySQL(project.id, {
        host: mysqlHost,
        port: parseInt(mysqlPort, 10) || 3306,
        database: mysqlDb,
        username: mysqlUser,
        password: mysqlPass,
      });

      setProjectId(project.id);
      setAnalysis(result.analysis);
      setDbConnected(true);
      setDbConnectionMessage(`تم الاتصال بقاعدة البيانات: ${mysqlDb}`);
      window.location.href = `/projects/${encodeURIComponent(project.id)}/workspace?section=overview`;
    } catch (e) {
      setDbConnected(false);
      setError(e instanceof Error ? e.message : "Connection failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateProject() {
    setLoading(true);
    setError("");
    try {
      const p = await createProject({ name, description, project_type: projectType });
      setProjectId(p.id);
      const initialSection = new URLSearchParams(window.location.search).get("next") === "import"
        ? "sql"
        : "overview";
      window.location.href = `/projects/${encodeURIComponent(p.id)}/workspace?section=${initialSection}`;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }

  async function handleImport() {
    setLoading(true);
    setError("");
    try {
      let result;
      if (importMode === "file" && sqlFile) {
        result = await uploadSchema(projectId, sqlFile);
      } else if (importMode === "mysql") {
        const dbName = mysqlDb.trim();
        if (!dbName) {
          throw new Error("أدخل اسم قاعدة البيانات أولاً");
        }
        const defaultHost = mysqlHost || "localhost";
        const defaultPort = parseInt(mysqlPort, 10) || 3306;
        const defaultUser = mysqlUser || "root";
        const defaultPass = mysqlPass || "";

        result = await connectMySQL(projectId, {
          host: defaultHost,
          port: defaultPort,
          database: dbName,
          username: defaultUser,
          password: defaultPass,
        });
        setDbConnectionMessage(`تم الاتصال بقاعدة البيانات: ${dbName}`);
      } else {
        throw new Error("اختر ملف SQL أو املأ بيانات MySQL");
      }
      setAnalysis(result.analysis);
      setSchema(result.schema || null);
      window.location.href = `/projects/${encodeURIComponent(projectId)}/workspace?section=overview`;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }

  async function handleUnderstand() {
    setLoading(true);
    setError("");
    try {
      const d = await aiUnderstand(projectId);
      setDomain(d);
      setStep("understand");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }

  async function handleBuildPlan() {
    setLoading(true);
    setError("");
    try {
      const p = await buildPlan(projectId, {
        preset: "custom",
        counts: { users: userCount, products: productCount, orders: orderCount },
        language,
        mode,
      });
      setPlan(p);
      setStep("plan");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerate() {
    setLoading(true);
    setError("");
    setStep("generate");
    try {
      const result = await startGeneration(projectId);
      setReport(result.report);
      setValidationIssues(result.validation?.issues || []);
      setStep("validate");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
      setStep("plan");
    } finally {
      setLoading(false);
    }
  }

  async function handleExport(format: string) {
    setLoading(true);
    setError("");
    try {
      const connection = format === "insert"
        ? {
            host: exportHost,
            port: parseInt(exportPort, 10) || 3306,
            database: exportDb,
            username: exportUser,
            password: exportPass,
          }
        : undefined;
      const result = await exportData(projectId, format, connection);
      if (format === "insert") {
        setExportContent(`Inserted ${result.rows_inserted} rows into MySQL.`);
      } else {
        setExportContent(result.content || JSON.stringify(result.files, null, 2));
      }
      setStep("report");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setStep("welcome");
    setProjectId("");
    setAnalysis(null);
    setDomain(null);
    setPlan(null);
    setReport(null);
    setExportContent("");
    setError("");
    setShowAdvanced(false);
  }

  return (
    <main className="min-h-screen p-6 md:p-12">
      <div className="mx-auto max-w-3xl">
        <header className="mb-8 flex flex-col items-center text-center">
          <div className="mb-4 flex items-center gap-3">
            <span className="brand-mark" aria-hidden="true">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                <path
                  d="M12 2c2.5 3 4 6.2 4 9a4 4 0 1 1-8 0c0-2.8 1.5-6 4-9Z"
                  stroke="var(--ember)"
                  strokeWidth="1.5"
                  strokeLinejoin="round"
                />
                <path d="M12 15v7M8.5 22h7" stroke="var(--brass)" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            </span>
            <h1 className="text-4xl font-bold gradient-text">SeedForge</h1>
          </div>
          <p className="text-[var(--muted)]">أنشئ بيانات واقعية لقاعدة البيانات الخاصة بك في دقائق</p>
          <div className="mt-4 flex items-center gap-3 rounded-full border border-[var(--border)] px-3 py-2 text-sm">
            <span className="text-[var(--muted)]">{authUser.email}</span>
            <a href="/dashboard" className="text-[var(--brass)]">لوحة التحكم</a>
            <button type="button" className="text-[var(--ember)]" onClick={handleLogout}>
              تسجيل الخروج
            </button>
          </div>
        </header>

        {step !== "welcome" && (
          <div className="mb-6 rounded-2xl border border-[var(--border)] bg-[rgba(255,255,255,0.02)] p-4">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <p className="font-mono text-[0.7rem] tracking-wide text-[var(--muted-dim)]">
                  المرحلة {String(currentRailIndex + 1).padStart(2, "0")} / {String(railSteps.length).padStart(2, "0")}
                </p>
                <h2 className="text-lg font-semibold">{currentStage.title}</h2>
              </div>
              <span className="rounded-full border border-[var(--border)] px-3 py-1 font-mono text-xs text-[var(--muted)]">
                {progressPercent}%
              </span>
            </div>
            <p className="mb-4 text-sm text-[var(--muted)]">{currentStage.description}</p>

            <div className="pipeline" role="list" aria-label="مراحل العملية">
              {railSteps.map((s, i) => {
                const status = i < currentRailIndex ? "is-done" : i === currentRailIndex ? "is-current" : "is-upcoming";
                return (
                  <div key={s} className="flex flex-1 items-start">
                    <div className={`pipeline-node ${status}`} role="listitem">
                      <div className="pipeline-dot">{String(i + 1).padStart(2, "0")}</div>
                      <span className="pipeline-label">{stageMeta[s].title}</span>
                    </div>
                    {i < railSteps.length - 1 && (
                      <div className={`pipeline-connector ${i < currentRailIndex ? "is-done" : ""}`} />
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {error && (
          <div className="mb-4 rounded-lg border border-[var(--danger)]/30 bg-[var(--danger-soft)] p-3 text-sm text-[var(--danger)]">
            {error}
          </div>
        )}

        {step === "welcome" && (
          <Card className="text-center">
            <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-[var(--border-strong)] bg-[var(--ember-soft)]">
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
                <path
                  d="M12 2c2.5 3 4 6.2 4 9a4 4 0 1 1-8 0c0-2.8 1.5-6 4-9Z"
                  stroke="var(--ember)"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
              </svg>
            </div>

            <div className="mb-6 flex items-center justify-center gap-3">
              <span className={`rounded-full px-4 py-2 font-mono text-xs ${dbConnected ? "tag-success" : "tag-warning"}`}> 
                {dbConnected ? "● متصل" : "● غير متصل"}
              </span>
              <span className="text-sm text-[var(--muted)]">قاعدة البيانات</span>
            </div>

            <h2 className="mb-3 text-2xl font-semibold">اتصال بقاعدة البيانات</h2>
            <p className="mx-auto mb-6 max-w-2xl text-[var(--muted)]">
              أدخل تفاصيل الاتصال أولاً، ثم يبدا السيرفر بالاتصال بقاعدة البيانات.
            </p>

            <div className="soft-panel mb-8 rounded-2xl p-5 text-right">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm text-[var(--muted)]">اسم قاعدة البيانات</label>
                  <input className="input" placeholder="database name" value={mysqlDb} onChange={(e) => setMysqlDb(e.target.value)} />
                </div>
                <div>
                  <label className="mb-1 block text-sm text-[var(--muted)]">المستخدم</label>
                  <input className="input" placeholder="username" value={mysqlUser} onChange={(e) => setMysqlUser(e.target.value)} />
                </div>
                <div>
                  <label className="mb-1 block text-sm text-[var(--muted)]">Host</label>
                  <input className="input input-mono" placeholder="localhost" value={mysqlHost} onChange={(e) => setMysqlHost(e.target.value)} />
                </div>
                <div>
                  <label className="mb-1 block text-sm text-[var(--muted)]">Port</label>
                  <input className="input input-mono" placeholder="3306" value={mysqlPort} onChange={(e) => setMysqlPort(e.target.value)} />
                </div>
                <div className="md:col-span-2">
                  <label className="mb-1 block text-sm text-[var(--muted)]">Password</label>
                  <input className="input" type="password" placeholder="password" value={mysqlPass} onChange={(e) => setMysqlPass(e.target.value)} />
                </div>
              </div>

              {dbConnectionMessage && (
                <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--success-soft)] p-3 text-sm tag-success">
                  {dbConnectionMessage}
                </div>
              )}
            </div>

            <div className="flex items-center justify-center gap-3">
              <button className="btn-primary" disabled={loading} onClick={handleConnectDatabaseFirst}>
                {loading ? "جاري الاتصال..." : "اتصال بقاعدة البيانات"}
              </button>
            </div>
          </Card>
        )}

        {step === "project" && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">أنشئ مشروعك</h2>
            <div className="space-y-4">
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">اسم المشروع</label>
                <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="E-Commerce Store" />
              </div>
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">الوصف</label>
                <textarea className="input min-h-[90px]" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="متجر إلكتروني لبيع الأجهزة الإلكترونية" />
              </div>
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">نوع المشروع</label>
                <select className="input" value={projectType} onChange={(e) => setProjectType(e.target.value)}>
                  <option value="ecommerce">متجر إلكتروني</option>
                  <option value="crm">CRM</option>
                  <option value="hospital">مستشفى</option>
                  <option value="university">جامعة</option>
                  <option value="custom">مخصص</option>
                </select>
              </div>
            </div>
            <div className="mt-8 flex gap-3">
              <button className="btn-secondary" onClick={() => setStep("welcome")}>رجوع</button>
              <button className="btn-primary" disabled={!name || loading} onClick={handleCreateProject}>
                {loading ? "..." : "التالي"}
              </button>
            </div>
          </Card>
        )}

        {step === "import" && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">اختر طريقة الاستيراد</h2>
            <div className="mb-6 grid gap-3 md:grid-cols-2">
              <button
                className={`rounded-xl border px-4 py-3 text-right transition-colors ${
                  importMode === "file" ? "border-[var(--ember)] bg-[var(--ember-soft)]" : "border-[var(--border)]"
                }`}
                onClick={() => setImportMode("file")}
              >
                <p className="font-semibold">رفع ملف SQL</p>
                <p className="text-sm text-[var(--muted)]">اختر ملفًا جاهزًا من قاعدة البيانات</p>
              </button>
              <button
                className={`rounded-xl border px-4 py-3 text-right transition-colors ${
                  importMode === "mysql" ? "border-[var(--ember)] bg-[var(--ember-soft)]" : "border-[var(--border)]"
                }`}
                onClick={() => setImportMode("mysql")}
              >
                <p className="font-semibold">ربط MySQL</p>
                <p className="text-sm text-[var(--muted)]">أدخل بيانات الاتصال مباشرة</p>
              </button>
            </div>

            {importMode === "file" ? (
              <label className="soft-panel block cursor-pointer rounded-xl p-4 text-center">
                <p className="mb-2 font-medium">اختر ملف SQL</p>
                <input type="file" accept=".sql" onChange={(e) => setSqlFile(e.target.files?.[0] || null)} className="hidden" />
                <span className="font-mono text-sm text-[var(--muted)]">{sqlFile ? sqlFile.name : "انقر للرفع"}</span>
              </label>
            ) : (
              <div className="space-y-4">
                <div className="rounded-2xl border border-[var(--border)] bg-[rgba(255,255,255,0.02)] p-4">
                  <p className="mb-2 text-sm font-medium text-[var(--muted)]">اسم قاعدة البيانات</p>
                  <input className="input" placeholder="مثال: ecommerce" value={mysqlDb} onChange={(e) => setMysqlDb(e.target.value)} />
                  <p className="mt-2 font-mono text-[10px] text-[var(--muted-dim)]">الخادم الافتراضي: localhost • المنفذ: 3306 • المستخدم: root</p>
                </div>
                {dbConnectionMessage && (
                  <div className="tag-success rounded-lg p-3 text-sm">{dbConnectionMessage}</div>
                )}
              </div>
            )}

            <div className="mt-8 flex gap-3">
              <button className="btn-primary" disabled={loading} onClick={handleImport}>
                {loading ? "..." : "اتصال بقاعدة البيانات"}
              </button>
            </div>
          </Card>
        )}

        {step === "analyze" && analysis && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">ملخص هيكل القاعدة</h2>
            <div className="summary-grid mb-6">
              <StatBadge label="Tables" value={analysis.table_count} />
              <StatBadge label="Columns" value={analysis.column_count} />
              <StatBadge label="Foreign Keys" value={analysis.foreign_key_count} />
            </div>

            {schema && (
              <section className="database-visual mb-6">
                <div className="database-map-header">
                  <div>
                    <h3>مخطط قاعدة البيانات</h3>
                    <p>الهيكل الحالي بعد الاتصال</p>
                  </div>
                  <span className="db-status-chip">{schema.tables.length} جداول</span>
                </div>

                <div className="db-map-board">
                  {schema.tables.map((table) => (
                    <article key={table.name} className="db-table-node">
                      <h4>{table.name}</h4>
                      <ul className="columns">
                        {table.columns.map((col) => (
                          <li key={col.name}>
                            <strong>{col.name}</strong>
                            <span>{col.data_type}</span>
                          </li>
                        ))}
                      </ul>
                    </article>
                  ))}
                </div>

                {schema.relationships && schema.relationships.length > 0 && (
                  <div className="db-relation-strip">
                    <h4>العلاقات</h4>
                    <div className="relations">
                      {schema.relationships.map((rel, index) => (
                        <span key={index}>
                          {rel.from_table || "table"}.{rel.from_column || "column"} → {rel.to_table || "table"}.{rel.to_column || "column"}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </section>
            )}

            <div className="soft-panel p-4 text-sm">
              <p className="mb-2 font-semibold">التحذيرات</p>
              {analysis.warnings.length > 0 ? (
                analysis.warnings.map((w, i) => (
                  <p key={i} className="tag-warning mb-1 font-mono text-xs">▲ {w}</p>
                ))
              ) : (
                <p className="text-[var(--muted)]">لا توجد تحذيرات</p>
              )}
            </div>
            <button className="btn-primary mt-8" disabled={loading} onClick={handleUnderstand}>
              {loading ? "..." : "متابعة"}
            </button>
          </Card>
        )}

        {step === "understand" && domain && (
          <Card>
            <h2 className="mb-4 text-xl font-semibold">الفهم الذكي للمشروع</h2>
            <p className="mb-2 text-lg">يبدو أن هذا <strong className="text-[var(--ember)]">{domain.domain}</strong>.</p>
            <p className="mb-6 text-[var(--muted)]">{domain.summary}</p>
            <div className="soft-panel p-4">
              <h3 className="mb-3 font-medium">الكيانات المكتشفة</h3>
              <ul className="space-y-2">
                {domain.entities.map((e, i) => (
                  <li key={i} className="flex items-center gap-2 text-sm">
                    <span className="text-[var(--brass)]">●</span>
                    <span>{e.name}</span>
                    <span className="font-mono text-xs text-[var(--muted)]">({e.mapped_tables.join(", ")})</span>
                  </li>
                ))}
              </ul>
            </div>
            <button className="btn-primary mt-8" onClick={() => setStep("configure")}>اعتماد</button>
          </Card>
        )}

        {step === "configure" && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">حدد حجم البيانات</h2>
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">المستخدمين</label>
                <input className="input input-mono" type="number" value={userCount} onChange={(e) => setUserCount(+e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">المنتجات</label>
                <input className="input input-mono" type="number" value={productCount} onChange={(e) => setProductCount(+e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-sm text-[var(--muted)]">الطلبات</label>
                <input className="input input-mono" type="number" value={orderCount} onChange={(e) => setOrderCount(+e.target.value)} />
              </div>
            </div>

            <div className="mt-6 rounded-xl border border-[var(--border)] p-4">
              <button className="text-sm text-[var(--muted)]" onClick={() => setShowAdvanced((v) => !v)}>
                {showAdvanced ? "إخفاء الإعدادات المتقدمة" : "إظهار الإعدادات المتقدمة"}
              </button>
              {showAdvanced && (
                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-sm text-[var(--muted)]">اللغة</label>
                    <select className="input" value={language} onChange={(e) => setLanguage(e.target.value)}>
                      <option value="ar">العربية</option>
                      <option value="en">الإنجليزية</option>
                      <option value="mixed">مختلطة</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-sm text-[var(--muted)]">وضع التشغيل</label>
                    <select className="input" value={mode} onChange={(e) => setMode(e.target.value)}>
                      <option value="development">Development</option>
                      <option value="demo">Demo</option>
                      <option value="qa">QA</option>
                    </select>
                  </div>
                </div>
              )}
            </div>

            <button className="btn-primary mt-8" disabled={loading} onClick={handleBuildPlan}>
              {loading ? "..." : "إنشاء خطة البيانات"}
            </button>
          </Card>
        )}

        {step === "plan" && plan && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">الخطة المقترحة</h2>
            <div className="soft-panel mb-6 p-4">
              {plan.steps.map((s, i) => (
                <div key={s.table} className="flex items-center justify-between border-b border-[var(--border)] py-2 last:border-b-0">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-[var(--muted-dim)]">{String(i + 1).padStart(2, "0")}</span>
                    <div>
                      <p className="font-medium">{s.table}</p>
                      <p className="text-sm text-[var(--muted)]">{s.description}</p>
                    </div>
                  </div>
                  <span className="font-mono text-sm text-[var(--brass)]">~{s.estimated_rows}</span>
                </div>
              ))}
            </div>
            <p className="mb-6 text-[var(--muted)]">
              إجمالي السجلات المتوقعة:{" "}
              <span className="font-mono text-[var(--text)]">{plan.total_estimated_rows.toLocaleString()}</span>
            </p>
            <button className="btn-primary" disabled={loading} onClick={handleGenerate}>
              {loading ? "..." : "ابدأ التوليد"}
            </button>
          </Card>
        )}

        {step === "generate" && (
          <Card className="text-center">
            <h2 className="mb-6 text-xl font-semibold">جاري توليد البيانات...</h2>
            <div className="progress-bar mb-4">
              <div className="progress-fill animate-pulse" style={{ width: "70%" }} />
            </div>
            <p className="text-[var(--muted)]">قد تستغرق العملية بعض الوقت، ولكنها ستظهر لك النتيجة قريبًا.</p>
          </Card>
        )}

        {step === "validate" && report && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">نتيجة التحقق</h2>
            {validationIssues.length === 0 ? (
              <p className="tag-success mb-6 font-medium">✓ جميع الفحوصات نجحت</p>
            ) : (
              <div className="soft-panel mb-6 p-4">
                {validationIssues.map((issue, i) => (
                  <p key={i} className="tag-warning mb-1 font-mono text-xs">▲ {issue.message}</p>
                ))}
              </div>
            )}
            <button className="btn-primary" onClick={() => setStep("export")}>متابعة للتصدير</button>
          </Card>
        )}

        {step === "export" && (
          <Card>
            <h2 className="mb-6 text-xl font-semibold">اختر طريقة التصدير</h2>
            <div className="mb-6 flex flex-wrap gap-3">
              <button className="btn-primary" disabled={loading} onClick={() => handleExport("sql")}>SQL Script</button>
              <button className="btn-secondary" disabled={loading} onClick={() => handleExport("csv")}>CSV</button>
              <button className="btn-secondary" disabled={loading} onClick={() => handleExport("json")}>JSON</button>
              <button className="btn-secondary" disabled={loading} onClick={() => handleExport("insert")}>Insert into MySQL</button>
            </div>
            <div className="space-y-3 rounded-xl border border-[var(--border)] p-4">
              <h3 className="font-medium">اتصال MySQL للتصدير المباشر</h3>
              <input className="input input-mono" placeholder="Host" value={exportHost} onChange={(e) => setExportHost(e.target.value)} />
              <input className="input input-mono" placeholder="Port" value={exportPort} onChange={(e) => setExportPort(e.target.value)} />
              <input className="input" placeholder="Database" value={exportDb} onChange={(e) => setExportDb(e.target.value)} />
              <input className="input" placeholder="Username" value={exportUser} onChange={(e) => setExportUser(e.target.value)} />
              <input className="input" type="password" placeholder="Password" value={exportPass} onChange={(e) => setExportPass(e.target.value)} />
            </div>
          </Card>
        )}

        {step === "report" && report && (
          <Card>
            <h2 className={`mb-6 text-2xl font-semibold ${report.success ? "tag-success" : "tag-warning"}`}>
              {report.success ? "تمت العملية بنجاح" : "تمت العملية مع بعض التحذيرات"}
            </h2>
            <div className="soft-panel mb-8 p-4 font-mono text-sm">
              <p>Tables: {report.tables_count}</p>
              <p>Rows Generated: {report.rows_generated.toLocaleString()}</p>
              <p>Execution Time: {report.execution_time_seconds}s</p>
              <p>Warnings: {report.warnings}</p>
              <p>Errors: {report.errors}</p>
            </div>
            {exportContent && (
              <pre className="mb-6 max-h-48 overflow-auto rounded-lg bg-black/40 p-4 text-left font-mono text-xs" dir="ltr">
                {exportContent.slice(0, 2000)}{exportContent.length > 2000 ? "..." : ""}
              </pre>
            )}
            <button className="btn-primary" onClick={reset}>مشروع جديد</button>
          </Card>
        )}
      </div>
    </main>
  );
}