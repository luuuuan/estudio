import { Injectable, inject } from '@angular/core';
import { environment } from '../environments/environment';
import { AuthService } from './auth.service';
import { Project, ProjectScript, ProjectImage } from './project.model';

@Injectable({ providedIn: 'root' })
export class ProjectService {
  private auth = inject(AuthService);

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const token = await this.auth.getAccessToken();
    const response = await fetch(`${environment.apiUrl}${path}`, {
      ...options,
      headers: {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        ...(options.headers ?? {}),
        'Authorization': `Bearer ${token}`
      }
    });

    if (!response.ok) {
      let message = `Erro na API (${response.status}).`;
      try {
        const body = await response.json();
        if (typeof body.detail === 'string') {
          message = body.detail;
        } else if (Array.isArray(body.detail)) {
          message = body.detail.map((item: any) => item.msg).join(' ');
        }
      } catch {
        // Mantém a mensagem padrão quando a resposta não contém JSON.
      }
      throw new Error(message);
    }

    if (response.status === 204) return undefined as T;
    return await response.json() as T;
  }

  async list(): Promise<Project[]> {
    return this.request<Project[]>('/projects');
  }

  async create(input: { topic: string; duration_seconds: number; aspect_ratio: string }): Promise<Project> {
    return this.request<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify(input)
    });
  }

  async generateScript(id: string): Promise<ProjectScript> {
    return this.request<ProjectScript>(`/projects/${encodeURIComponent(id)}/script/generate`, { method: 'POST' });
  }

  async getScript(id: string): Promise<ProjectScript> {
    return this.request<ProjectScript>(`/projects/${encodeURIComponent(id)}/script`);
  }

  async reviewScript(id: string, approved: boolean, note = ''): Promise<ProjectScript> {
    return this.request<ProjectScript>(`/projects/${encodeURIComponent(id)}/script/review`, {
      method: 'POST',
      body: JSON.stringify({ approved, note })
    });
  }

  async approve(id: string, approved: boolean): Promise<Project> {
    return this.request<Project>(`/projects/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved })
    });
  }



  async getImages(id: string): Promise<ProjectImage[]> {
    return this.request<ProjectImage[]>(`/projects/${encodeURIComponent(id)}/images`);
  }

  async generateImages(id: string): Promise<{ status: string; message: string }> {
    return this.request<{ status: string; message: string }>(`/projects/${encodeURIComponent(id)}/images/generate`, { method: 'POST' });
  }

  async reviewImage(projectId: string, imageId: string, approved: boolean, note = ''): Promise<ProjectImage> {
    return this.request<ProjectImage>(`/projects/${encodeURIComponent(projectId)}/images/${encodeURIComponent(imageId)}/review`, {
      method: 'POST', body: JSON.stringify({ approved, note })
    });
  }

  async regenerateImage(projectId: string, imageId: string): Promise<{ status: string }> {
    return this.request<{ status: string }>(`/projects/${encodeURIComponent(projectId)}/images/${encodeURIComponent(imageId)}/generate`, { method: 'POST' });
  
}
}
