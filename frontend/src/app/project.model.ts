export interface Project {
  id: string; title: string; topic: string; duration_seconds: number;
  aspect_ratio: string; status: string; current_stage: string;
  approved_stages: string[]; created_at: string;
}

export interface ScriptScene {
  number: number;
  duration_seconds: number;
  narration: string;
  visual_description: string;
  on_screen_text?: string;
}

export interface ScriptSource {
  title: string;
  url: string;
  excerpt: string;
  publisher: string;
}

export interface ProjectScript {
  title: string;
  summary: string;
  scenes: ScriptScene[];
  sources: ScriptSource[];
  status: string;
  revision_note: string;
  provider: string;
  model: string;
  updated_at: string;
}
