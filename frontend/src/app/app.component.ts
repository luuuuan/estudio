import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ProjectService } from './project.service';
import { Project } from './project.model';

@Component({
  selector: 'app-root', standalone: true, imports: [CommonModule, FormsModule],
  template: `
  <main class="shell">
    <aside class="sidebar">
      <div class="brand"><span class="brand-icon">8</span><div><b>ESTÚDIO</b><small>PIXEL LAB</small></div></div>
      <div class="nav-label">WORKSPACE</div>
      <a class="nav active">▦ &nbsp; Projetos</a><a class="nav">✧ &nbsp; Biblioteca</a><a class="nav">◈ &nbsp; Provedores IA</a>
      <div class="side-bottom"><span class="live-dot"></span> MODO GRATUITO <small>Protótipo em desenvolvimento</small></div>
    </aside>
    <section class="content">
      <header><div><div class="eyebrow">WORKSPACE / PROJETOS</div><h1>Seu próximo vídeo começa aqui<span>.</span></h1><p>Transforme ideias em experiências educativas no universo 8-bit.</p></div><div class="avatar">8B</div></header>
      <section class="hero">
        <div><div class="eyebrow yellow">✦ NOVO PROJETO</div><h2>O que vamos<br>descobrir hoje?</h2><p>Defina o tema. O estúdio organiza as etapas e você aprova cada entrega.</p></div>
        <div class="form-card">
          <label>TEMA DO VÍDEO</label><textarea [(ngModel)]="topic" placeholder="Ex.: Como o coração bombeia sangue?"></textarea>
          <div class="form-row"><div><label>DURAÇÃO</label><select [(ngModel)]="duration"><option [ngValue]="10">10 segundos</option><option [ngValue]="20">20 segundos</option><option [ngValue]="30">30 segundos</option><option [ngValue]="40">40 segundos</option><option [ngValue]="60">60 segundos</option></select></div><div><label>FORMATO</label><select [(ngModel)]="ratio"><option>9:16</option><option>16:9</option><option>1:1</option></select></div></div>
          <button (click)="create()" [disabled]="loading || topic.trim().length < 3">{{loading ? 'CRIANDO...' : '✦  CRIAR PROJETO'}}</button>
          <small class="hint">Você revisa o roteiro, as imagens e a narração antes da montagem.</small>
          <p class="error" *ngIf="error">{{error}}</p>
        </div>
      </section>
      <div class="section-head"><div><div class="eyebrow">SEU WORKSPACE</div><h2>Projetos recentes</h2></div><span class="counter">{{projects.length}} PROJETO(S)</span></div>
      <div class="empty" *ngIf="!projects.length"><div class="empty-icon">▧</div><b>Nenhum projeto por enquanto</b><span>Crie seu primeiro vídeo para começar.</span></div>
      <div class="project-grid" *ngIf="projects.length">
        <article class="project-card" *ngFor="let p of projects">
          <div class="thumb"><span class="pixel">8-BIT</span><span class="ratio">{{p.aspect_ratio}}</span><div class="orb">✦</div></div>
          <div class="project-info"><div class="project-status">{{stageName(p.current_stage)}}</div><h3>{{p.topic}}</h3><p>{{p.duration_seconds}}s · {{p.aspect_ratio}} · {{p.status === 'ready_for_export' ? 'Pronto para exportação' : 'Em produção'}}</p>
            <div class="progress"><i [style.width.%]="progress(p)"></i></div>
            <div class="actions" *ngIf="p.current_stage !== 'completed'"><button class="approve" (click)="approve(p, true)">Aprovar etapa →</button><button class="reject" (click)="approve(p, false)">Solicitar ajuste</button></div>
            <div class="done" *ngIf="p.current_stage === 'completed'">✓ Etapas aprovadas — montagem será habilitada na próxima versão.</div>
          </div>
        </article>
      </div>
      <footer>ESTÚDIO 8-BIT <span>BUILD 0.1.0 · FEITO PARA CRIAR</span></footer>
    </section>
  </main>`
})
export class AppComponent implements OnInit {
  private api = inject(ProjectService);
  projects: Project[] = [];
  topic = ''; duration = 30; ratio = '9:16'; loading = false; error = '';
  ngOnInit() { this.refresh(); }
  refresh() { this.api.list().subscribe({next: p => this.projects = p, error: () => this.error = 'Não foi possível conectar à API. Confira se o backend está iniciado.'}); }
  create() {
    this.error = ''; this.loading = true;
    this.api.create({topic:this.topic.trim(), duration_seconds:Number(this.duration), aspect_ratio:this.ratio})
      .subscribe({next: p => {this.topic=''; this.projects=[p,...this.projects]; this.loading=false;}, error: e => {this.error=e.error?.detail || 'Erro ao criar projeto.'; this.loading=false;}});
  }
  approve(p: Project, approved: boolean) {
    this.api.approve(p.id, approved).subscribe({next: updated => this.projects=this.projects.map(x=>x.id===p.id?updated:x), error: e=>this.error=e.error?.detail || 'Erro ao atualizar etapa.'});
  }
  progress(p: Project) { return p.current_stage==='completed'?100:({script:15,images:40,video_voice:68,final_review:88} as any)[p.current_stage] || 10; }
  stageName(s: string) { return ({script:'Aguardando aprovação do roteiro',images:'Aguardando aprovação das imagens',video_voice:'Aguardando aprovação de vídeo e voz',final_review:'Revisão final',completed:'Concluído'} as any)[s] || s; }
}
