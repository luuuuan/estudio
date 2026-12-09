import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../environments/environment';
import { Project } from './project.model';

@Injectable({ providedIn: 'root' })
export class ProjectService {
  private http = inject(HttpClient);
  private base = `${environment.apiUrl}/projects`;
  list() { return this.http.get<Project[]>(this.base); }
  create(data: { topic: string; duration_seconds: number; aspect_ratio: string }) {
    return this.http.post<Project>(this.base, data);
  }
  approve(id: number, approved: boolean) {
    return this.http.post<Project>(`${this.base}/${id}/approve`, { approved });
  }
  retry(id: number) { return this.http.post<Project>(`${this.base}/${id}/retry`, {}); }
}
