import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ProjectService } from './project.service';
import { Project, ProjectScript } from './project.model';
import { AuthService } from './auth.service';

@Component({
  selector: 'app-root', standalone: true, imports: [CommonModule, FormsModule],
  template: `
  <section class="auth-screen" *ngIf="!auth.user(); else workspace">
    <div class="auth-card">
      <div class="brand auth-brand"><span class="brand-icon">8</span><div><b>ESTÚDIO</b><small>PIXEL LAB</small></div></div>
      <div class="eyebrow yellow">SEU ESPAÇO DE CRIAÇÃO</div>
      <h1>{{authMode === 'login' ? 'Bem-vindo de volta.' : authMode === 'signup' ? 'Crie sua conta.' : authMode === 'reset' ? 'Recuperar acesso.' : 'Nova senha.'}}</h1>
      <p class="auth-description">Entre para organizar seus vídeos educativos em pixel art.</p>
      <label *ngIf="authMode === 'signup'">SEU NOME</label>
      <input *ngIf="authMode === 'signup'" [(ngModel)]="name" placeholder="Como podemos chamar você?" />
      <label>E-MAIL</label><input type="email" [(ngModel)]="email" placeholder="voce@email.com" />
      <label *ngIf="authMode !== 'reset'">{{authMode === 'update' ? 'NOVA SENHA' : 'SENHA'}}</label>
      <input *ngIf="authMode !== 'reset'" type="password" [(ngModel)]="password" placeholder="Mínimo de 6 caracteres" />
      <button (click)="submitAuth()" [disabled]="authLoading">{{authLoading ? 'AGUARDE...' : authMode === 'login' ? 'ENTRAR' : authMode === 'signup' ? 'CRIAR CONTA' : authMode === 'reset' ? 'ENVIAR LINK DE RECUPERAÇÃO' : 'SALVAR NOVA SENHA'}}</button>
      <p class="error" *ngIf="error">{{error}}</p><p class="success" *ngIf="notice">{{notice}}</p>
      <div class="auth-links" *ngIf="authMode === 'login'"><button class="link-button" (click)="authMode='signup'; clearMessages()">Criar uma conta</button><button class="link-button" (click)="authMode='reset'; clearMessages()">Esqueci minha senha</button></div>
      <div class="auth-links" *ngIf="authMode !== 'login'"><button class="link-button" (click)="authMode='login'; clearMessages()">Voltar para entrar</button></div>
      <div class="auth-links" *ngIf="authMode === 'signup'"><button class="link-button" (click)="resendConfirmation()" [disabled]="authLoading">Não recebeu o e-mail? Reenviar confirmação</button></div>
      <small class="hint">Se a confirmação de e-mail estiver ativa, confirme seu cadastro antes de entrar.</small>
    </div>
  </section>
  <ng-template #workspace>
  <main class="shell">
    <aside class="sidebar">
      <div class="brand"><span class="brand-icon">8</span><div><b>ESTÚDIO</b><small>PIXEL LAB</small></div></div>
      <div class="nav-label">WORKSPACE</div>
      <a class="nav active">▦ &nbsp; Projetos</a><a class="nav">✧ &nbsp; Biblioteca</a><a class="nav">◈ &nbsp; Provedores IA</a>
      <div class="side-bottom"><span class="live-dot"></span> MODO GRATUITO <small>Protótipo em desenvolvimento</small></div>
    </aside>
    <section class="content">
      <header><div><div class="eyebrow">WORKSPACE / PROJETOS</div><h1>Seu próximo vídeo começa aqui<span>.</span></h1><p>Transforme ideias em experiências educativas no universo 8-bit.</p></div><div class="header-user"><span>{{auth.user()?.email}}</span><button class="logout" (click)="logout()">Sair</button><div class="avatar">8B</div></div></header>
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
          <div class="project-info"><div class="project-status">{{p.status === 'needs_revision' ? 'Ajustes solicitados · ' : ''}}{{stageName(p.current_stage)}}</div><h3>{{p.topic}}</h3><p>{{p.duration_seconds}}s · {{p.aspect_ratio}} · {{p.status === 'ready_for_export' ? 'Pronto para exportação' : 'Em produção'}}</p>
            <div class="progress"><i [style.width.%]="progress(p)"></i></div>
            <div class="project-status" *ngIf="p.current_stage === 'script' && scriptStates[p.id] === 'generating'">Pesquisa e geração do roteiro em andamento...</div>
            <div class="actions" *ngIf="p.current_stage === 'script'">
              <button class="approve" *ngIf="!['generating','pending_review','approved'].includes(scriptStates[p.id] || '')" (click)="generateScript(p)" [disabled]="scriptLoadingId === p.id">{{scriptLoadingId === p.id ? 'PESQUISANDO...' : scriptStates[p.id] === 'generation_failed' ? 'Tentar novamente' : scriptStates[p.id] === 'revision_requested' ? 'Gerar nova versão' : '✦ Gerar roteiro'}}</button>
              <button class="approve" *ngIf="scriptStates[p.id] === 'generating'" disabled>PESQUISANDO...</button>
              <button class="reject" *ngIf="['pending_review','approved','revision_requested'].includes(scriptStates[p.id] || '')" (click)="openScript(p)">Ver roteiro</button>
            </div>
            <div class="actions" *ngIf="p.current_stage !== 'script' && p.current_stage !== 'completed'"><button class="approve" (click)="approve(p, true)">Aprovar etapa →</button><button class="reject" (click)="approve(p, false)">Solicitar ajuste</button></div>
            <div class="done" *ngIf="p.current_stage === 'completed'">✓ Etapas aprovadas — montagem será habilitada na próxima versão.</div>
          </div>
        </article>
      </div>
      <section class="script-review" *ngIf="selectedScript && selectedProject">
        <div class="section-head"><div><div class="eyebrow">ETAPA 1 / PESQUISA E ROTEIRO</div><h2>{{selectedScript.title}}</h2></div><button class="reject" (click)="closeScript()">Fechar</button></div>
        <p>{{selectedScript.summary}}</p>
        <p class="hint" *ngIf="selectedScript.revision_note">Ajustes solicitados: {{selectedScript.revision_note}}</p>
        <article class="script-scene" *ngFor="let scene of selectedScript.scenes">
          <h3>Cena {{scene.number}} · {{scene.duration_seconds}}s</h3>
          <p><b>Narração:</b> {{scene.narration}}</p>
          <p><b>Visual 8-bit:</b> {{scene.visual_description}}</p>
          <p *ngIf="scene.on_screen_text"><b>Texto na tela:</b> {{scene.on_screen_text}}</p>
        </article>
        <h3>Fontes consultadas</h3>
        <article class="script-source" *ngFor="let source of selectedScript.sources">
          <a [href]="source.url" target="_blank" rel="noopener">{{source.title}}</a>
          <p>{{source.excerpt}}</p>
        </article>
        <label>OBSERVAÇÕES PARA AJUSTES</label>
        <textarea [(ngModel)]="scriptNote" placeholder="Descreva o que precisa ser alterado no roteiro..."></textarea>
        <div class="actions"><button class="approve" (click)="reviewScript(true)">Aprovar roteiro →</button><button class="reject" (click)="reviewScript(false)">Solicitar ajustes</button></div>
      </section>
      <footer>ESTÚDIO 8-BIT <span>BUILD 0.1.0 · FEITO PARA CRIAR</span></footer>
    </section>
  </main>
  </ng-template>`
})
export class AppComponent implements OnInit {
  private api = inject(ProjectService);
  auth = inject(AuthService);
  projects: Project[] = [];
  selectedProject: Project | null = null;
  selectedScript: ProjectScript | null = null;
  scriptLoadingId = '';
  scriptStates: Record<string, string> = {};
  scriptNote = '';
  topic = ''; duration = 30; ratio = '9:16'; loading = false; error = '';
  authMode: 'login' | 'signup' | 'reset' | 'update' = 'login';
  email = ''; password = ''; name = ''; authLoading = false; notice = '';

  async ngOnInit() {
    await this.auth.ready;
    if (this.auth.recovery()) this.authMode = 'update';
    if (this.auth.user()) await this.refresh();
  }
  async refresh() {
    try {
      this.projects = await this.api.list();
      await Promise.all(this.projects.filter(p => p.current_stage === 'script').map(async p => {
        try {
          const script = await this.api.getScript(p.id);
          this.scriptStates[p.id] = script.status;
          if (script.status === 'generating') void this.watchScriptGeneration(p);
        } catch {
          delete this.scriptStates[p.id];
        }
      }));
    } catch (e: any) {
      this.error = e.message || 'Não foi possível carregar seus projetos. Confira as políticas RLS.';
    }
  }
  async submitAuth() {
    this.error = ''; this.notice = ''; this.authLoading = true;
    try {
      if (this.authMode === 'signup') {
        const result = await this.auth.signUp(this.email.trim(), this.password, this.name.trim());
        this.notice = result.session ? 'Conta criada com sucesso.' : 'Cadastro iniciado. Confira seu e-mail para confirmar a conta.';
        if (result.session) await this.refresh();
      } else if (this.authMode === 'reset') {
        await this.auth.resetPassword(this.email.trim());
        this.notice = 'Se o e-mail estiver cadastrado, você receberá um link de recuperação.';
      } else if (this.authMode === 'update') {
        await this.auth.updatePassword(this.password);
        this.notice = 'Senha atualizada com sucesso.';
        this.password = ''; this.authMode = 'login';
      } else {
        await this.auth.signIn(this.email.trim(), this.password);
        await this.refresh();
      }
    } catch (e: any) { this.error = e.message || 'Não foi possível concluir a autenticação.'; }
    finally { this.authLoading = false; }
  }
  async resendConfirmation() {
    this.error = ''; this.notice = '';
    const email = this.email.trim();
    if (!email) {
      this.error = 'Informe seu e-mail para reenviarmos a confirmação.';
      return;
    }
    this.authLoading = true;
    try {
      await this.auth.resendSignupConfirmation(email);
      this.notice = 'Se existir um cadastro pendente para esse e-mail, uma nova mensagem de confirmação será enviada. Verifique também o spam.';
    } catch (e: any) {
      this.error = e.message || 'Não foi possível solicitar o reenvio. Aguarde um pouco e tente novamente.';
    } finally {
      this.authLoading = false;
    }
  }

  async logout() { await this.auth.signOut(); this.projects = []; this.scriptStates = {}; this.password = ''; this.authMode = 'login'; }
  clearMessages() { this.error = ''; this.notice = ''; }
  async create() {
    this.error = ''; this.loading = true;
    try { const p = await this.api.create({topic:this.topic.trim(), duration_seconds:Number(this.duration), aspect_ratio:this.ratio}); this.topic=''; this.projects=[p,...this.projects]; }
    catch (e: any) { this.error = e.message || 'Erro ao criar projeto.'; }
    finally { this.loading = false; }
  }
  async generateScript(p: Project) {
    this.error = '';
    this.scriptLoadingId = p.id;
    this.scriptStates[p.id] = 'generating';
    try {
      const started = await this.api.generateScript(p.id);
      this.scriptStates[p.id] = started.status;
      void this.watchScriptGeneration(p, true);
    } catch (e: any) {
      this.error = e.message || 'Não foi possível iniciar a geração do roteiro.';
      try {
        const saved = await this.api.getScript(p.id);
        this.scriptStates[p.id] = saved.status;
        if (saved.status === 'generating') void this.watchScriptGeneration(p, true);
      } catch {
        this.scriptStates[p.id] = 'generation_failed';
      }
    } finally {
      this.scriptLoadingId = '';
    }
  }

  async watchScriptGeneration(p: Project, openWhenReady = false) {
    for (let attempt = 0; attempt < 225; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 4000));
      try {
        const script = await this.api.getScript(p.id);
        this.scriptStates[p.id] = script.status;
        if (script.status === 'pending_review' || script.status === 'approved' || script.status === 'revision_requested') {
          if (openWhenReady) {
            this.selectedScript = script;
            this.selectedProject = p;
            this.scriptNote = script.revision_note || '';
          }
          return;
        }
        if (script.status === 'generation_failed') {
          if (openWhenReady) this.error = 'A geração do roteiro falhou. Você pode tentar novamente.';
          return;
        }
        if (script.status !== 'generating') return;
      } catch {
        // Uma falha temporária ao consultar o status não cancela a tarefa no backend.
      }
    }
    if (this.scriptStates[p.id] === 'generating') {
      this.error = 'A geração ainda está em andamento. Você pode voltar mais tarde; o estado ficará salvo.';
    }
  }
  async openScript(p: Project) {
    this.error = '';
    try {
      this.selectedScript = await this.api.getScript(p.id);
      this.selectedProject = p;
      this.scriptStates[p.id] = this.selectedScript.status;
      this.scriptNote = this.selectedScript.revision_note || '';
      if (this.selectedScript.status === 'generating') {
        this.error = 'A pesquisa e a geração deste roteiro ainda estão em andamento. Esta tela pode ser atualizada sem perder o progresso.';
      } else if (this.selectedScript.status === 'generation_failed') {
        this.error = 'A última tentativa de geração falhou. Você pode tentar novamente.';
      }
    } catch (e: any) {
      this.error = e.message || 'Ainda não existe roteiro para este projeto. Clique em Gerar roteiro.';
    }
  }
  closeScript() { this.selectedScript = null; this.selectedProject = null; this.scriptNote = ''; }
  async reviewScript(approved: boolean) {
    if (!this.selectedProject) return;
    const project = this.selectedProject;
    try {
      this.selectedScript = await this.api.reviewScript(project.id, approved, this.scriptNote.trim());
      this.scriptStates[project.id] = this.selectedScript.status;
      if (approved) {
        const updated = await this.api.approve(project.id, true);
        this.projects = this.projects.map(item => item.id === project.id ? updated : item);
        this.closeScript();
      } else {
        this.projects = this.projects.map(item => item.id === project.id ? { ...item, status: 'needs_revision' } : item);
      }
    } catch (e: any) {
      this.error = e.message || 'Não foi possível registrar a revisão do roteiro.';
    }
  }
  async approve(p: Project, approved: boolean) {
    try { const updated = await this.api.approve(p.id, approved); this.projects=this.projects.map(x=>x.id===p.id?updated:x); }
    catch (e: any) { this.error=e.message || 'Erro ao atualizar etapa.'; }
  }
  progress(p: Project) { return p.current_stage==='completed'?100:({script:15,images:40,video_voice:68,final_review:88} as any)[p.current_stage] || 10; }
  stageName(s: string) { return ({script:'Aguardando aprovação do roteiro',images:'Aguardando aprovação das imagens',video_voice:'Aguardando aprovação da animação e narração',final_review:'Revisão final',completed:'Concluído'} as any)[s] || s; }
}
