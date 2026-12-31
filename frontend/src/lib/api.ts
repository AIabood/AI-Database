const API_BASE = "/api/projects";

export interface Project {
  id: string;
  name: string;
  description: string;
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

export interface AnalysisReport {
  table_count: number;
  column_count: number;
  foreign_key_count: number;
  errors: string[];
  warnings: string[];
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
