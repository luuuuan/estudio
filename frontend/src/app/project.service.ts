import { Injectable } from '@angular/core';
import { supabase } from './supabase.client';
import { Project } from './project.model';

@Injectable({ providedIn: 'root' })
export class ProjectService {
  async list(): Promise<Project[]> {
    const { data, error } = await supabase.from('projects').select('*').order('created_at', { ascending: false });
    if (error) throw error;
    return (data ?? []) as Project[];
  }

  async create(input: { topic: string; duration_seconds: number; aspect_ratio: string }): Promise<Project> {
    const { data: userResult, error: userError } = await supabase.auth.getUser();
    if (userError) throw userError;
    if (!userResult.user) throw new Error('Faça login para criar um projeto.');
    const { data, error } = await supabase.from('projects').insert({
      owner_id: userResult.user.id,
      title: `Vídeo: ${input.topic.slice(0, 48)}`,
      topic: input.topic,
      duration_seconds: input.duration_seconds,
      aspect_ratio: input.aspect_ratio
    }).select('*').single();
    if (error) throw error;
    return data as Project;
  }

  async approve(id: number, approved: boolean): Promise<Project> {
    const current = await this.getOne(id);
    const stages = ['script', 'images', 'video_voice', 'final_review', 'completed'];
    const index = stages.indexOf(current.current_stage);
    const approvedStages = [...(current.approved_stages ?? [])];
    let nextStage = current.current_stage;
    let status = current.status;
    if (!approved) status = 'needs_revision';
    else {
      if (!approvedStages.includes(current.current_stage)) approvedStages.push(current.current_stage);
      nextStage = stages[Math.min(index + 1, stages.length - 1)];
      status = nextStage === 'completed' ? 'ready_for_export' : 'in_progress';
    }
    const { data, error } = await supabase.from('projects').update({
      current_stage: nextStage, approved_stages: approvedStages, status
    }).eq('id', id).select('*').single();
    if (error) throw error;
    return data as Project;
  }

  private async getOne(id: number): Promise<Project> {
    const { data, error } = await supabase.from('projects').select('*').eq('id', id).single();
    if (error) throw error;
    return data as Project;
  }
}
