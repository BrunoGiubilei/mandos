# Checklist da Norma Mandos 0.1.0

## Antes de começar
- [ ] Repositório clonado em ambiente isolado (sem hooks rodando, sem submodules já carregados)
- [ ] Ferramenta Mandos versão >= 0.1.0 instalada

## Step 1: Snapshot e Inventário
- [ ] Executar `mandos snapshot --repo <url>` — gera hash da árvore e inventário
- [ ] Confirmar hash SHA-256 da árvore no inventário
- [ ] Confirmar existência de `mandos/run-<id>/run.json`

## Step 2: Análise Estática
- [ ] Inventário de linguagens detectadas
- [ ] Inventário de módulos/chaves identificados
- [ ] Verificação de segredos expostos (chaves, senhas, tokens)
- [ ] Padrões de arquitetura detectados (pkexec, systemctl, etc.)
- [ ] Evidências de dependências externas

## Step 3: Revisão Humana
- [ ] Revisor humano confirma/exclui cada achado
- [ ] Preenchimento da matriz de rastreabilidade
- [ ] Registro de riscos aceitos explicitamente
- [ ] Decisões de fundo justificadas

## Step 4: Certificação
- [ ] Certificado JSON gerado com todos os campos obrigatórios
- [ ] Assinatura com chave privada Ed25519
- [ ] PDF de leitura rápida gerado
- [ ] Verificação pública possível (`mandos verify`)

## Pós-certificação
- [ ] Salvar chave pública para verificação futura
- [ ] Anotar versão da norma usada (`0.1.0`)
- [ ] Documentar pendências ou dívida de verificação
