export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
}

export interface Project {
  id: string;
  title: string;
  idea: string;
  language: string;
  content_type: string;
  aspect_ratio: string;
  target_duration_seconds: number;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectCard extends Omit<Project, "created_at" | "updated_at"> {
  created_at: string;
  updated_at: string;
  job_status: string | null;
  current_stage: string | null;
  stages_completed: number;
  stages_total: number;
}

export interface Job {
  id: string;
  status: string;
  current_stage: string | null;
  error: string | null;
  message: string | null;
}

export interface Step {
  stage: string;
  order_index: number;
  status: string;
  mode: string | null;
  provider: string | null;
  model: string | null;
  error: string | null;
  attempts: number;
  started_at: string | null;
  finished_at: string | null;
}

export interface Workflow {
  project: Project;
  job: Job | null;
  steps: Step[];
  notifications: string[];
}

export interface Scene {
  id: string;
  index: number;
  title: string;
  description: string;
  narration: string;
  dialogue: string;
  duration_seconds: number;
}

export interface Shot {
  id: string;
  index: number;
  scene_id: string | null;
  description: string;
  camera: Record<string, string>;
  duration_seconds: number;
  status: string;
}

export interface Character {
  id: string;
  name: string;
  description: string;
  appearance: string;
  continuity_notes: string;
}

export interface Asset {
  id: string;
  kind: string;
  name: string;
  uri: string;
  mime: string;
  size_bytes: number;
  mode: string;
  status: string;
}

export interface Artifacts {
  scenes: Scene[];
  shots: Shot[];
  characters: Character[];
  script: { note?: string; scenes?: Scene[]; title?: string } | null;
  storyboard: { note?: string } | null;
  timeline: {
    aspect_ratio?: string;
    clips: { shot_index: number; duration_seconds: number; scene_id: string | null }[];
    note?: string;
  } | null;
  assets: Asset[];
}

export interface StageOutput {
  stage: string;
  label: string;
  status: string;
  mode: string | null;
  provider: string | null;
  model: string | null;
  attempts: number;
  error: string | null;
  output: Record<string, unknown> | null;
}

export interface ProviderModel {
  model_id: string;
  modality: string;
  cost_class: string;
  context_window: number | null;
  notes: string;
  enabled: boolean;
}

export interface Provider {
  id: string;
  name: string;
  display_name: string;
  category: string;
  docs_url: string;
  base_url: string;
  free_tier_status: string;
  pricing_note: string;
  commercial_use: string;
  region_note: string;
  last_verified_at: string | null;
  enabled: boolean;
  configured: boolean;
  models: ProviderModel[];
}

export interface Policy {
  flags: Record<string, boolean | number | string>;
  note: string;
  error?: string;
}

export interface UsageSummary {
  date: string;
  providers: { provider: string; requests: number; failures: number; cost_usd: number; today_requests: number }[];
  configured_providers: string[];
  offline_template_active: boolean;
  policy: Record<string, boolean | number | string>;
  estimated_spend_usd: number;
  budget_usd: number;
  note: string;
}

export interface NotificationItem {
  id: string;
  level: string;
  message: string;
  read: boolean;
  created_at: string;
  project_id: string | null;
}

export interface Approval {
  id: string;
  scope: string;
  amount_usd: number;
  status: string;
  note: string;
  created_at: string;
}

export interface Credential {
  id: string;
  provider: string;
  key_name: string;
  masked_value: string;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface ProviderDetection {
  known: boolean;
  provider: string;
  display_name: string;
  base_url: string;
  model: string;
  modality: string;
  models: string[];
  models_by_modality: Record<string, string[]>;
  key_valid: boolean;
  saved: boolean;
  kind: "builtin" | "custom" | "none";
  configured: boolean;
  requires: string[];
  account_id: string;
  detail: string;
}

export interface CustomProviderInput {
  name: string;
  display_name?: string;
  base_url: string;
  model: string;
  modality?: string;
  api_key?: string;
  note?: string;
}
