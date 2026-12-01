# SRE Frota — SPEC

Sistema de gestão de saídas (viagens), caronas e frota da SRE. UI em pt-BR.

## Perfis
- Solicitante (público, sem login): informa nome + e-mail no formulário.
- Administrador: `/login` com senha única (ADMIN_PASSWORD em backend/.env) → cookie httpOnly `sre_admin` (JWT 12h). Rotas `/api/admin/*` exigem o cookie (401 sem ele).

## Rotas frontend
- `/` portal público: abas Nova solicitação | Caronas disponíveis | Acompanhar pedido (protocolo ou e-mail)
- `/login`, `/admin` (abas Solicitações, Caronas, Veículos, Motoristas, Diretorias)
- `/guia/:tripId` Guia do motorista imprimível (admin)

## Dados (Mongo)
- trips: protocolo SRE-AAAA-NNNN, solicitante_nome/email, diretoria, tipo (Emergencial|Rotina), data_servico, data_saida, hora_saida, hora_retorno, roteiro, motorista_aguarda, motorista_necessario, condutor_nome, servidor_local_embarque, passageiros (1..5 sem contar o motorista), destinos[1..10]{municipio,local,endereco,email?}, objetivo, status (pendente|deferida|indeferida|concluida|cancelada), vehicle_id, driver_id, admin_obs
- caronas: protocolo CAR-AAAA-NNNN, trip_id, nome, email, diretoria, motivo, status (pendente|deferida|indeferida), admin_obs
- vehicles {modelo, placa, vagas (lugares incl. motorista), ativo}, drivers {nome, telefone, cnh, ativo}, diretorias {nome}
- Todos os veículos desta frota têm 5 assentos totais, incluindo o motorista. Novas solicitações aceitam até 4 passageiros (incluindo solicitante). Vagas de carona livres = veículo.vagas - 1 (motorista) - passageiros da solicitação - caronas deferidas.

## Fluxos
- Deferir viagem exige veículo + motorista. Viagens deferidas com data_saida >= hoje aparecem no quadro de caronas.
- Pedido de carona sem observações é deferido automaticamente se houver vaga; se a viagem ainda aguarda alocação, é deferido após a alocação caso ainda haja lugar. Pedidos com observações ficam pendentes para decisão administrativa.
- E-mails (Resend gerenciado, best-effort em background): admin (ADMIN_EMAIL) recebe aviso de nova solicitação/carona; solicitante recebe decisão de viagem/carona.

## Seed (backend/seed.py, idempotente)
- 5 diretorias exemplo; veículos: Fiat Cronos ABC-1D23 (5), Chevrolet Spin DEF-4G56 (7), Renault Duster GHI-7J89 (5); 3 motoristas.

## Atualização — cancelamento, contatos, guia por e-mail e alertas
- Solicitante (painel 01): novos campos `solicitante_celular` (obrigatório), `setor` (obrigatório), `ramal` (opcional).
- Motorista: novo campo `email` — recebe a Guia do Motorista por e-mail (`send_driver_guide`) ao deferir a viagem, ao alterar veículo/motorista ou dados (PATCH /api/admin/trips/{id}/detalhes), ao deferir/cancelar carona deferida, e via reenvio manual (POST /api/admin/trips/{id}/guia/enviar).
- Caronas (layout conforme CARONAS-COMPLETO.md): cards em lista com data, vagas, solicitante, veículo e formulário inline (nome, celular, e-mail, diretoria, observações). Viagens pendentes aparecem como "aguardando alocação" e aceitam pedidos; a carona só pode ser deferida após a viagem ser deferida. Dados dos caronas (nome, celular, e-mail) aparecem no detalhe da viagem (admin) e na guia.
- Cancelamento sem login: POST /api/cancelar {protocolo, email} — viagens (SRE-…) e caronas (CAR-…), até 16h do dia anterior à saída (America/Sao_Paulo). Status vira `cancelada` (soft); cancelar viagem cancela suas caronas e avisa caronas/motorista/admin.
- Alerta de saída: cron `.emergent/crons.yml` a cada 15 min → POST /api/cron/alertas (Bearer WEBHOOK_CRON_SECRET, idempotente por X-Webhook-Id) envia e-mail a solicitante, caronas deferidas e motorista para viagens deferidas que saem nos próximos 30 min (flag `alerta_enviado`). Celular/SMS: adiado.

## Atualização — escolas da SRE e Guia NTE
- `backend/data/escolas.json`: 142 escolas importadas da planilha "Lista das Escolas da SRE-A" (códigos do município e da escola, nome completo, município, endereço, nº, bairro, CEP, telefone e e-mail). GET /api/escolas.
- Datas do serviço externo e de saída da SRE: preenchimento em `DD/MM/AAAA` ou seleção em calendário pt-BR. O formulário inclui “Preencher dados de teste”, que popula os campos com valores fictícios sem enviar a solicitação.
- Formulário (Destinos): o campo "Local do evento" sugere escolas ao digitar (≥2 letras, nome/município/código); ao escolher, preenche município, local e endereço completo. Texto livre continua permitido (CAMG/outros órgãos).
- E-mails: no e-mail de retorno do solicitante, digitar `@` sugere o domínio `@educacao.mg.gov.br`. Cada destino inclui e-mail da escola, preenchido da lista oficial ao selecionar uma escola; pedidos aceitam de 1 a 10 destinos.
- Setor NTE (setor == "nte", sem diferenciar maiúsculas/minúsculas): toda solicitação enviada gera a **Guia NTE** (dados da guia do motorista + dados do solicitante, serviço externo, datas/horários/roteiro, destino/local do evento, objetivo). A página pública /guia-nte/{protocolo}?email=… (GET /api/guia-nte/{protocolo}?email=) gera uma folha imprimível por destino; outros setores mantêm uma guia única com todos os destinos. As guias não incluem campos de quilometragem/hora real e têm campo de assinatura do Diretor da escola. E-mail enviado ao solicitante e ao admin no envio e reenviado junto com a guia do motorista (deferimento/alterações/caronas). Link no sucesso do envio, em Acompanhar (busca por e-mail) e no menu admin.
- Setor **Prestação de Contas**: reconhece `pcontas` e `prestação de contas` sem diferenciar maiúsculas/minúsculas ou acentos. Gera e envia ao solicitante e à administração uma guia de confirmação de visita, com uma folha por destino e campos para registrar data/horário da visita; a assinatura do Diretor da escola confirma a realização. A rota pública compartilhada é `/guia-setor/{protocolo}?email=…` (GET `/api/guia-setor/{protocolo}?email=`); a URL legada `/guia-nte/{protocolo}` continua funcionando para solicitações NTE.
- Pedidos de carona solicitam o setor do solicitante e incluem essa informação no painel e nos e-mails administrativos. O painel atualiza a lista de caronas a cada 15 segundos, mostra um contador na aba e um aviso para pedidos pendentes; erros de carregamento são exibidos em vez de aparentar lista vazia.
- Após o deferimento de uma carona, a guia atualizada da solicitação é enviada novamente ao motorista/solicitante. Quando a viagem pertence aos setores NTE ou Prestação de Contas, uma guia de setor atualizada é criada e enviada ao e-mail cadastrado do solicitante da viagem e à administração.
- No formulário de viagem, quando o total de passageiros (incluindo o solicitante principal) for maior que um, abre-se um formulário por servidor acompanhante com nome, celular, e-mail e setor. Esses dados são validados, enviados à administração e exibidos no detalhe e guia do motorista.
- O formulário pergunta se é necessário motorista. Quando não, exige o nome completo do condutor credenciado e permite deferir sem atribuir motorista cadastrado; a guia é enviada ao solicitante para repasse ao condutor. Também permite informar servidor/local de encontro fora da SRE. Cada veículo tem cinco assentos totais, incluindo o motorista; a solicitação aceita até quatro passageiros contando o solicitante.
- O campo de observações foi removido do formulário público. O modelo e as exibições administrativas/guias mantêm compatibilidade com observações já existentes.
- A página inicial oferece perfis de entrada: Solicitante/Passageiro (`/sistema`), Motorista (`/motorista`) e Área administrativa (`/login`). O perfil do motorista consulta o e-mail cadastrado em `/api/motoristas/perfil`, lista viagens em `/api/motoristas/viagens` e abre a guia em `/motorista/guia/{tripId}` validando o e-mail do motorista.
