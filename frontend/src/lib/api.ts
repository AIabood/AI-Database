const API_BASE = "/api/projects";

export interface AuthIdentity {
  provider: "EMAIL_PASSWORD" | "GOOGLE";
  provider_subject: string;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name?: string | null;
  email_verified: boolean;
  identities: AuthIdentity[];
}

async function authRequest(path: string, options: RequestInit = {}) {
  const res = await fetch(`/api/auth${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || "Authentication failed");
  }
  return data;
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  try {
    return await authRequest("/me");
  } catch {
    return null;
  }
}

export async function registerAccount(data: {
  email: string;
  password: string;
  full_name?: string;
}) {
  const result = await authRequest("/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
  return result.user as AuthUser;
}

export async function loginAccount(data: { email: string; password: string }) {
  const result = await authRequest("/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
  return result.user as AuthUser;
}

export async function logoutAccount() {
  await authRequest("/logout", { method: "POST" });
}

export async function disconnectIdentity(provider: "EMAIL_PASSWORD" | "GOOGLE") {
  return authRequest(`/identities/${provider}`, { method: "DELETE" });
}

export interface Project {
  id: string;
  name: string;
  description: string;
  type?: string;
  dbms_type?: string | null;
  table_count?: number | null;
  has_ai_analysis?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface ProjectDetails extends Project {
  project_type?: string;
  db_schema?: SchemaModel | null;
  current_schema_version?: number | null;
  analysis?: AnalysisReport | null;
  domain?: DomainUnderstanding | null;
  plan?: GenerationPlan | null;
}

export interface ColumnSchema {
  name: string;
  data_type: string;
  nullable?: boolean;
  primary_key?: boolean;
  auto_increment?: boolean;
  unique?: boolean;
  default?: string | null;
  max_length?: number | null;
}

export interface RelationshipSchema {
  type?: string;
  from_table?: string;
  from_column?: string;
  to_table?: string;
  to_column?: string;
}

export interface TableSchema {
  name: string;
  columns: ColumnSchema[];
  foreign_keys?: Array<{
    column: string;
    referenced_table: string;
    referenced_column: string;
  }>;
  indexes?: string[];
}

export interface SchemaModel {
  tables: TableSchema[];
  relationships: RelationshipSchema[];
  dependency_order: string[];
}

export interface SchemaVersion {
  id: string;
  version_number: number;
  description?: string | null;
  created_at: string;
}

export interface SchemaFinding {
  id: string;
  title: string;
  category: string;
  severity: "info" | "low" | "medium" | "high";
  affected_table?: string | null;
  affected_column?: string | null;
  description: string;
  impact: string;
  recommendation: string;
  proposal?: {
    operation: "add_index";
    table: string;
    column: string;
  } | null;
}

export interface SchemaAgentReport {
  mode: "generative" | "rule-based";
  findings: SchemaFinding[];
}

export interface AnalysisReport {
  table_count: number;
  column_count: number;
  foreign_key_count: number;
  errors: string[];
  warnings: string[];
}

export async function parseSchemaSql(
  projectId: string,
  sql: string,
  dialect: "mysql" | "postgres",
): Promise<{ schema: SchemaModel; analysis: AnalysisReport }> {
  const res = await fetch(`${API_BASE}/${projectId}/schema/parse`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sql, dialect }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "SQL validation failed");
  return data;
}

export async function listSchemaVersions(
  projectId: string,
): Promise<{ current_version_id: string | null; versions: SchemaVersion[] }> {
  const res = await fetch(`${API_BASE}/${projectId}/schema/versions`, {
    credentials: "include",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Failed to load schema versions");
  return data;
}

export async function restoreSchemaVersion(projectId: string, versionId: string) {
  const res = await fetch(`${API_BASE}/${projectId}/schema/versions/${versionId}/restore`, {
    method: "POST",
    credentials: "include",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Failed to load schema version");
  return data as { schema: SchemaModel; source_version: number; requires_save: true };
}

export async function createSchemaVersion(
  projectId: string,
  schema: SchemaModel,
  dialect: "mysql" | "postgres",
  description: string,
) {
  const res = await fetch(`${API_BASE}/${projectId}/schema/versions`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ schema, dialect, description }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : data.detail?.message;
    const validationErrors = Array.isArray(data.detail?.errors) ? data.detail.errors.join("; ") : "";
    throw new Error([detail || "Failed to save schema version", validationErrors].filter(Boolean).join(": "));
  }
  return data as { version: SchemaVersion; analysis: AnalysisReport };
}

export async function analyzeProjectSchema(
  projectId: string,
  schema: SchemaModel,
): Promise<SchemaAgentReport> {
  const res = await fetch(`${API_BASE}/${projectId}/ai/analyze`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ schema }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Schema analysis failed");
  return data;
}

export interface DomainUnderstanding {
  domain: string;
  summary: string;
  entities: { name: string; mapped_tables: string[]; description?: string }[];
  scenarios: string[];
}

export interface GenerationStep {
  order: number;
  table: string;
  description: string;
  estimated_rows: number;
}

export interface GenerationPlan {
  steps: GenerationStep[];
  total_estimated_rows: number;
}

export interface ExecutionReport {
  success: boolean;
  tables_count: number;
  rows_generated: number;
  execution_time_seconds: number;
  warnings: number;
  errors: number;
  table_breakdown: Record<string, number>;
}

export async function createProject(data: {
  name: string;
  description: string;
  project_type: string;
}): Promise<Project> {
  const res = await fetch(API_BASE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create project");
  return res.json();
}

export async function listProjects(): Promise<Project[]> {
  const res = await fetch(API_BASE, { credentials: "include" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to load projects");
  }
  return res.json();
}

export async function getProject(projectId: string): Promise<ProjectDetails> {
  const res = await fetch(`${API_BASE}/${projectId}`, { credentials: "include" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to load project");
  }
  return res.json();
}

export async function uploadSchema(projectId: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/${projectId}/schema/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function connectMySQL(
  projectId: string,
  connection: {
    host: string;
    port: number;
    database: string;
    username: string;
    password: string;
  }
) {
  const res = await fetch(`${API_BASE}/${projectId}/schema/connect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(connection),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Connection failed");
  }
  return res.json();
}

export async function aiUnderstand(projectId: string): Promise<DomainUnderstanding> {
  const res = await fetch(`${API_BASE}/${projectId}/ai/understand`, { method: "POST" });
  if (!res.ok) throw new Error("AI analysis failed");
  return res.json();
}

export async function buildPlan(
  projectId: string,
  config: {
    preset: string;
    counts: Record<string, number>;
    language: string;
    mode: string;
  }
): Promise<GenerationPlan> {
  const res = await fetch(`${API_BASE}/${projectId}/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(config),
  });
  if (!res.ok) throw new Error("Plan creation failed");
  return res.json();
}

export async function startGeneration(projectId: string) {
  const res = await fetch(`${API_BASE}/${projectId}/generate`, { method: "POST" });
  if (!res.ok) throw new Error("Generation failed");
  return res.json();
}

export async function exportData(
  projectId: string,
  format: string,
  connection?: {
    host: string;
    port: number;
    database: string;
    username: string;
    password: string;
  }
) {
  const res = await fetch(`${API_BASE}/${projectId}/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ format, connection }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Export failed");
  }
  return res.json();
}
