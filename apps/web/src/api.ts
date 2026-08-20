const baseUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

export type Task = { id: string; title: string; description: string | null; status: string; priority: string; due_at: string | null; estimate_minutes: number | null; archived_at: string | null; created_at: string; updated_at: string; project_id: string | null; label_ids: string[]; label_colors?: Record<string, string | null> };
export type TaskFilters = { status?: string; priority?: string; projectId?: string; labelId?: string; query?: string; sort?: string; direction?: string; includeArchived?: boolean };
export type BoardColumn = { id: string; name: string; key: string; position: number; wip_limit: number | null; is_done: boolean };
export type Pomodoro = { id: string; task_id: string | null; kind: string; status: "running" | "paused" | "completed" | "cancelled"; started_at: string | null; planned_seconds: number; actual_seconds: number };
export type Project = { id: string; name: string; color: string | null };
export type Label = { id: string; name: string; color: string | null };
export type TokenPair = { access_token: string; refresh_token: string; token_type: "bearer" };
export type AuditEvent = { id: string; entity_type: string; entity_id: string; action: string; payload_json: Record<string, unknown>; created_at: string };
export type Preference = { view: "board" | "list" | "pomodoro"; filters_json: Record<string, string>; sort: string; direction: "asc" | "desc" };

async function request(path: string, init: RequestInit): Promise<Response> {
  const response = await fetch(`${baseUrl}${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Request failed");
  }
  return response;
}

export async function login(email: string, password: string): Promise<TokenPair> {
  const response = await request("/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) });
  return response.json();
}

export async function register(email: string, password: string, displayName: string): Promise<void> {
  await request("/auth/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password, display_name: displayName || null }) });
}
export async function refreshSession(refreshToken: string): Promise<TokenPair> { const response = await request("/auth/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: refreshToken }) }); return response.json(); }

export async function getTasks(accessToken: string, filters: TaskFilters = {}): Promise<Task[]> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.projectId) params.set("project_id", filters.projectId);
  if (filters.labelId) params.set("label_id", filters.labelId);
  if (filters.query) params.set("query", filters.query);
  if (filters.sort) params.set("sort", filters.sort);
  if (filters.direction) params.set("direction", filters.direction);
  if (filters.includeArchived) params.set("include_archived", "true");
  const response = await request(`/tasks${params.size ? `?${params}` : ""}`, { headers: { Authorization: `Bearer ${accessToken}` } });
  return response.json();
}

export async function createTask(accessToken: string, title: string, description?: string | null, options: Partial<Pick<Task, "status" | "priority" | "due_at" | "estimate_minutes" | "project_id" | "label_ids">> = {}): Promise<Task> {
  const response = await request("/tasks", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ title, description: description || null, ...options }) });
  return response.json();
}

export async function updateTask(accessToken: string, id: string, update: Partial<Pick<Task, "title" | "description" | "status" | "priority" | "due_at" | "project_id" | "label_ids">>): Promise<Task> {
  const response = await request(`/tasks/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify(update) });
  return response.json();
}

export async function archiveTask(accessToken: string, id: string): Promise<void> {
  await request(`/tasks/${id}`, { method: "DELETE", headers: { Authorization: `Bearer ${accessToken}` } });
}

export async function restoreTask(accessToken: string, id: string): Promise<Task> {
  const response = await request(`/tasks/${id}/restore`, { method: "POST", headers: { Authorization: `Bearer ${accessToken}` } });
  return response.json();
}

export async function getBoard(accessToken: string): Promise<BoardColumn[]> {
  const response = await request("/board", { headers: { Authorization: `Bearer ${accessToken}` } });
  return response.json();
}

export async function updateBoardColumn(accessToken: string, id: string, update: { name?: string; wip_limit?: number }): Promise<BoardColumn> {
  const response = await request(`/board/columns/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify(update) });
  return response.json();
}

export async function moveTask(accessToken: string, id: string, status: string, position: number): Promise<Task> {
  const response = await request(`/tasks/${id}/move`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ status, position }) });
  return response.json();
}

export async function getPomodoros(accessToken: string): Promise<Pomodoro[]> { const response = await request("/pomodoros", { headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function startPomodoro(accessToken: string, taskId: string | null, plannedSeconds: number): Promise<Pomodoro> { const response = await request("/pomodoros", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ task_id: taskId, planned_seconds: plannedSeconds }) }); return response.json(); }
export async function pomodoroAction(accessToken: string, id: string, action: "pause" | "resume" | "complete" | "cancel"): Promise<Pomodoro> { const response = await request(`/pomodoros/${id}/${action}`, { method: "POST", headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function getProjects(accessToken: string): Promise<Project[]> { const response = await request("/projects", { headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function createProject(accessToken: string, name: string): Promise<Project> { const response = await request("/projects", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ name }) }); return response.json(); }
export async function getLabels(accessToken: string): Promise<Label[]> { const response = await request("/labels", { headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function createLabel(accessToken: string, name: string, color: string): Promise<Label> { const selectedColor = color === "#5848e5" ? window.prompt("Choose a label color (hex)", "#009B4D") || "#009B4D" : color; const response = await request("/labels", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ name, color: selectedColor }) }); return response.json(); }
export async function updateLabel(accessToken: string, id: string, name: string, color: string): Promise<Label> { const response = await request(`/labels/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify({ name, color }) }); return response.json(); }
export async function deleteLabel(accessToken: string, id: string): Promise<void> { await request(`/labels/${id}`, { method: "DELETE", headers: { Authorization: `Bearer ${accessToken}` } }); }
export async function getAuditEvents(accessToken: string): Promise<AuditEvent[]> { const response = await request("/audit-events", { headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function getPreferences(accessToken: string): Promise<Preference> { const response = await request("/preferences", { headers: { Authorization: `Bearer ${accessToken}` } }); return response.json(); }
export async function savePreferences(accessToken: string, preference: Preference): Promise<Preference> { const response = await request("/preferences", { method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` }, body: JSON.stringify(preference) }); return response.json(); }
