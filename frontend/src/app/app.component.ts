import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ProjectService } from './project.service';
import { Project } from './project.model';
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
            <div class="actions" *ngIf="p.current_stage !== 'completed'"><button class="approve" (click)="approve(p, true)">Aprovar etapa →</button><button class="reject" (click)="approve(p, false)">Solicitar ajuste</button></div>
            <div class="done" *ngIf="p.current_stage === 'completed'">✓ Etapas aprovadas — montagem será habilitada na próxima versão.</div>
          </div>
        </article>
      </div>
      <footer>ESTÚDIO 8-BIT <span>BUILD 0.1.0 · FEITO PARA CRIAR</span></footer>
    </section>
  </main>
  </ng-template>`
})
export class AppComponent implements OnInit {
  private api = inject(ProjectService);
  auth = inject(AuthService);
  projects: Project[] = [];
  topic = ''; duration = 30; ratio = '9:16'; loading = false; error = '';
  authMode: 'login' | 'signup' | 'reset' | 'update' = 'login';
  email = ''; password = ''; name = ''; authLoading = false; notice = '';

  async ngOnInit() {
    await this.auth.ready;
    if (this.auth.recovery()) this.authMode = 'update';
    if (this.auth.user()) await this.refresh();
  }
  async refresh() {
    try { this.projects = await this.api.list(); }
    catch (e: any) { this.error = e.message || 'Não foi possível carregar seus projetos. Confira as políticas RLS.'; }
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

  async logout() { await this.auth.signOut(); this.projects = []; this.password = ''; this.authMode = 'login'; }
  clearMessages() { this.error = ''; this.notice = ''; }
  async create() {
    this.error = ''; this.loading = true;
    try { const p = await this.api.create({topic:this.topic.trim(), duration_seconds:Number(this.duration), aspect_ratio:this.ratio}); this.topic=''; this.projects=[p,...this.projects]; }
    catch (e: any) { this.error = e.message || 'Erro ao criar projeto.'; }
    finally { this.loading = false; }
  }
  async approve(p: Project, approved: boolean) {
    try { const updated = await this.api.approve(p.id, approved); this.projects=this.projects.map(x=>x.id===p.id?updated:x); }
    catch (e: any) { this.error=e.message || 'Erro ao atualizar etapa.'; }
  }
  progress(p: Project) { return p.current_stage==='completed'?100:({script:15,images:40,video_voice:68,final_review:88} as any)[p.current_stage] || 10; }
  stageName(s: string) { return ({script:'Aguardando aprovação do roteiro',images:'Aguardando aprovação das imagens',video_voice:'Aguardando aprovação da animação e narração',final_review:'Revisão final',completed:'Concluído'} as any)[s] || s; }
}
