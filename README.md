# SRE Frota

Sistema de solicitação de saídas, caronas e gestão da frota da SRE Metropolitana A.

## Funcionalidades

- Portal público para solicitar veículos, pedir caronas e acompanhar solicitações por protocolo ou e-mail.
- Área administrativa para analisar solicitações, alocar veículos e motoristas e gerenciar cadastros.
- Portal do motorista para consultar viagens atribuídas e acessar guias.
- Guias de viagem e de setor, notificações por e-mail e controle de capacidade da frota.
- Pedidos de carona sem observações são reservados automaticamente quando há vaga; pedidos com observações aguardam análise administrativa.

## Tecnologias

- Frontend: React, TypeScript, Vite e Tailwind CSS.
- Backend: FastAPI, Pydantic e MongoDB (Motor).

## Desenvolvimento local

Configure `backend/.env` com as variáveis necessárias, usando [.env.example](.env.example) como referência. Não publique valores reais de ambiente.

```powershell
# Backend (porta 8001)
cd backend
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 0.0.0.0 --port 8001 --reload

# Frontend (em outro terminal, porta 3000)
cd frontend
npm install
npm run dev
```

O Vite encaminha as chamadas `/api` ao backend local. MongoDB deve estar disponível conforme `MONGO_URL` e `DB_NAME`. Como a reserva de vagas usa transações, o MongoDB precisa operar como replica set ou cluster fragmentado (por exemplo, MongoDB Atlas); uma instância standalone não oferece transações.

## Variáveis de ambiente

As variáveis do backend são carregadas de `backend/.env`:

- `MONGO_URL`, `DB_NAME`: conexão e banco MongoDB.
- `ADMIN_PASSWORD`, `JWT_SECRET`: acesso à área administrativa e assinatura da sessão.
- `CORS_ORIGINS`: origens permitidas para a API.
- `ADMIN_EMAIL`, `EMERGENT_EMAIL_KEY`, `EMAIL_FROM_NAME`, `EMAIL_REPLY_TO`: notificações por e-mail.
- `WEBHOOK_CRON_SECRET`: autenticação opcional do endpoint de alertas agendados.
- `APP_TZ`: fuso horário do sistema (padrão `America/Sao_Paulo`).

## Validação

```powershell
cd frontend
npm run build

cd ..\backend
python -m pytest -q
```

## Docker

O `Dockerfile` constrói a API. Configure as variáveis de ambiente e conecte o contêiner a uma instância MongoDB. O frontend é construído e servido separadamente.
