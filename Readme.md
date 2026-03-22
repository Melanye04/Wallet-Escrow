Este documento descreve a implementação do motor financeiro de custódia (Escrow), focado em integridade de dados, atomicidade e trilha de auditoria.

 Fluxo de Negócio (Escrow Lifecycle)
O fluxo foi projetado para garantir que o dinheiro nunca "suma" e que cada movimentação seja justificada.

HOLD (Retenção): O valor é recebido do gateway de pagamento, uma EscrowWallet é criada para o pedido e o crédito é registrado no Ledger.

LOCK (Bloqueio): Durante qualquer movimentação, a linha da carteira é travada via SQL (SELECT FOR UPDATE) para evitar gasto duplo.

RELEASE/REFUND (Liquidação): O valor é debitado da carteira, distribuído (Vendedor + Taxa da Plataforma) e o status é atualizado.

Arquitetura do Banco de Dados
A modelagem segue o princípio de Ledger Imutável. O saldo da carteira é apenas um reflexo da soma de suas entradas no Ledger.

Tabelas Principais
escrow_wallet: Armazena o estado atual e o saldo consolidado de cada order_id.

ledger: O "Livro-Razão". Contém o histórico de todas as movimentações (entradas positivas e saídas negativas). É a fonte da verdade.

escrow_log: Registro de eventos brutos para auditoria externa e debugging

Mecanismos de Segurança Financeira
Prevenção de Gasto Duplo (Race Conditions)
Utilizamos Row-Level Locking no PostgreSQL. Ao processar uma liberação, o sistema executa um SELECT ... FOR UPDATE, impedindo que requisições simultâneas processem o mesmo saldo.

Princípio de Partida Dobrada (Double-Entry)
Nenhuma alteração de saldo ocorre isoladamente. Cada update na escrow_wallet obriga a criação de um registro correspondente na tabela ledger.

Reconciliação Automática
O sistema possui uma rotina de auditoria que recalcula o saldo de todas as carteiras baseando-se no histórico do Ledger. Caso sum(ledger.amount) != wallet.balance, um alerta de inconsistência é disparado imediatamente.

