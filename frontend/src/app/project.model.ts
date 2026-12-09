export interface Project {
  id: number; title: string; topic: string; duration_seconds: number;
  aspect_ratio: string; status: string; current_stage: string;
  approved_stages: string[]; created_at: string;
}
