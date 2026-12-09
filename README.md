# Estúdio 8-Bit — MVP inicial

Aplicação web para planejar vídeos educativos em pixel art, com fluxo de aprovação humana.

## O que já está implementado
- Criar projetos com tema, duração (múltiplos de 10 s) e proporção.
- Listar projetos.
- API REST em FastAPI.
- Persistência local SQLite para desenvolvimento; PostgreSQL via `DATABASE_URL` para deploy.
- Fluxo de aprovação por etapa: roteiro, imagens, animação/narração e revisão final.
- Interface Angular standalone.
- Adaptador de IA em modo `mock`, preparado para conectar provedores reais sem acoplar o fluxo a um fornecedor.

## O que ainda NÃO está conectado
A geração real de imagens, vídeos e voz, pesquisa factual automática, armazenamento de mídia e renderização MP4 ainda são etapas seguintes. O modo mock permite testar o fluxo sem custos e sem fingir que mídia real foi gerada.

## Arquitetura de deploy free-first
- Frontend: Cloudflare Pages (site estático).
- Banco, autenticação e Storage: Supabase Free.
- API: Render Free para protótipo; serviço pode dormir após inatividade e acordar com atraso.
- Processamento pesado: não executar geração de vídeo/FFmpeg dentro de uma instância web gratuita. Usar APIs com cota gratuita quando disponíveis ou worker externo; geração local pode ser adicionada como alternativa.

Atenção: planos gratuitos têm limites e podem mudar. O Render informa que serviços gratuitos entram em sleep após 15 minutos sem tráfego, perdem arquivos locais em reinicializações e não suportam one-off jobs. O Supabase Free inclui limites de banco/armazenamento e pode pausar projetos inativos. Consulte os links oficiais abaixo antes de publicar.

## Executar localmente

### Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```
API: http://localhost:8000  
Swagger: http://localhost:8000/docs

### Frontend
```bash
cd frontend
npm install
npm start
```
Aplicação: http://localhost:4200

O Angular aponta para `http://localhost:8000/api` por padrão. Para produção, configure `src/environments/environment.ts`.

## Variáveis de ambiente
Copie `backend/.env.example` para `backend/.env`.
- `DATABASE_URL`: SQLite local ou URL PostgreSQL do Supabase.
- `CORS_ORIGINS`: origens permitidas separadas por vírgula.
- `AI_PROVIDER`: `mock` inicialmente.
- `AI_API_KEY`: manter somente no backend, nunca no Angular.

## Próximos marcos
1. Supabase Auth + políticas RLS e isolamento por usuário.
2. Pesquisa e roteiro com fontes verificáveis.
3. Geração de imagens por cena + galeria para aprovação.
4. Geração de voz e vídeo por provedores plugáveis.
5. Renderização FFmpeg em worker com fila persistente.
6. Exportação MP4 e pacote de publicação por rede social.

## Referências oficiais consultadas em 08/12/2026
- Supabase Free: https://supabase.com/pricing
- Render Free: https://render.com/docs/free
- Hugging Face Spaces: https://huggingface.co/docs/hub/spaces-overview
