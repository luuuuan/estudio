# Etapa 2 — Supabase

1. Crie um projeto em https://supabase.com/dashboard.
2. Abra SQL Editor.
3. Execute `migrations/0001_initial_schema.sql`.
4. Em Project Settings → API, copie Project URL e publishable/anon key.
5. Configure essas informações no frontend (somente chave pública/publishable).
6. Nunca coloque `service_role` ou segredo JWT no Angular.

A migration cria:
- `profiles`, associado a `auth.users`;
- `projects`, com `owner_id`;
- políticas RLS para cada usuário acessar somente os próprios projetos;
- criação automática do perfil no cadastro.

## Pendência de integração
O backend FastAPI do MVP ainda usa SQLite e não autentica usuários. Não publique a API atual com dados reais. A próxima implementação deve validar o JWT do Supabase em todas as rotas e associar cada projeto ao usuário autenticado antes do deploy público.
