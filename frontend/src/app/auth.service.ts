import { Injectable, computed, signal } from '@angular/core';
import { AuthChangeEvent, Session } from '@supabase/supabase-js';
import { supabase } from './supabase.client';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private sessionState = signal<Session | null>(null);
  private recoveryState = signal(false);
  readonly session = this.sessionState.asReadonly();
  readonly user = computed(() => this.sessionState()?.user ?? null);
  readonly recovery = this.recoveryState.asReadonly();
  ready: Promise<void>;

  constructor() {
    supabase.auth.onAuthStateChange((event: AuthChangeEvent, session) => {
      this.sessionState.set(session);
      if (event === 'PASSWORD_RECOVERY') this.recoveryState.set(true);
    });
    this.ready = supabase.auth.getSession().then(({ data, error }) => {
      if (error) throw error;
      this.sessionState.set(data.session);
    });
  }

  async getAccessToken(): Promise<string> {
    const { data, error } = await supabase.auth.getSession();
    if (error) throw error;
    if (!data.session?.access_token) {
      throw new Error('Sua sessão expirou. Faça login novamente.');
    }
    this.sessionState.set(data.session);
    return data.session.access_token;
  }

  async signUp(email: string, password: string, name: string) {
    const { data, error } = await supabase.auth.signUp({
      email, password,
      options: { data: { name }, emailRedirectTo: window.location.origin }
    });
    if (error) throw error;
    this.sessionState.set(data.session);
    return data;
  }

  async resendSignupConfirmation(email: string) {
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email,
      options: { emailRedirectTo: window.location.origin }
    });
    if (error) throw error;
  }

  async signIn(email: string, password: string) {
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw error;
    this.sessionState.set(data.session);
    return data;
  }

  async resetPassword(email: string) {
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: window.location.origin
    });
    if (error) throw error;
  }

  async updatePassword(password: string) {
    const { data, error } = await supabase.auth.updateUser({ password });
    if (error) throw error;
    const { data: sessionData } = await supabase.auth.getSession();
    this.sessionState.set(sessionData.session);
    this.recoveryState.set(false);
  }

  async signOut() {
    const { error } = await supabase.auth.signOut();
    if (error) throw error;
    this.sessionState.set(null);
    this.recoveryState.set(false);
  }
}
