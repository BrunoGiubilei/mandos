# Limitações e autodeclaração

O Mandos é um MVP local e aberto. As limitações abaixo são intencionais e devem ser consideradas ao interpretar um certificado.

## Autodeclaração, não auditoria independente

Um certificado Mandos é uma **autodeclaração verificável da equipe** que executou o processo. Ele documenta que:

- um snapshot reproduzível foi criado para um commit/árvore específico;
- uma análise estática foi executada e seus achados foram registrados;
- pessoas identificadas revisaram achados, registros e rastreabilidade, com justificativas e timestamps;
- o certificado não foi alterado após a assinatura Ed25519.

Ele **não** prova que o software está correto, seguro ou livre de defeitos, nem constitui auditoria independente, certificação de conformidade regulatória ou garantia de terceiros. O emissor e o revisor são humanos identificados; nenhum agente de IA aprova ou assina em nome de uma pessoa.

## Análise estática

- A análise é somente leitura e **não executa** o código, testes, builds, hooks ou scripts do repositório analisado.
- As regras são heurísticas versionadas baseadas em padrões textuais; elas podem gerar falsos positivos e não cobrem todas as classes de vulnerabilidade.
- A ausência de achados não significa ausência de problemas: pode haver vulnerabilidades lógicas, de configuração, de dependências, de runtime ou fora do escopo das regras.
- Regras atuais cobrem padrões como `pkexec`/`sudo`, `subprocess` com `shell=True`, `tarfile.extractall`, checagem de symlink/TOCTOU, escrita previsível, segredos hardcoded e download seguido de execução. O conjunto é deliberadamente inicial e pode ser estendido em novas versões de norma.
- Por padrão, arquivos de documentação (`.md`, `.markdown`, `.rst`, `.txt`, `.adoc`) não são alvo das regras estáticas, pois exemplos e comandos ilustrativos geram ruído; uma regra pode optar por incluí-los com `incluir_documentacao: true` ou restringir-se por `extensoes`.
- Arquivos binários, acima do limite de leitura (2 MiB por padrão), symlinks e diretórios ignorados (`node_modules`, `.venv`, `dist`, `build`, caches) não são analisados.

## Limites do snapshot

- O `tree_hash` cobre o conteúdo extraído (diretórios, arquivos e symlinks), excluindo `.git`. Ele não inclui metadados Git como histórico, submodules ou atributos não materializados.
- Submodules não são inicializados/carregados; aparecem apenas como referências no snapshot.
- Repositórios remotos usam as credenciais Git/SSH já configuradas localmente; o Mandos não armazena tokens. Clone remoto exige rede e `git` no `PATH`.
- `--inventario-only` para caminho local não copia o repositório para a run; o snapshot e a análise passam a referenciar o diretório local, que pode mudar após o registro do `tree_hash`.

## Revisão humana

- A qualidade das decisões depende das pessoas que revisam. O Mandos garante que decisões e confirmações tenham revisor, justificativa e timestamp, mas não valida a competência ou imparcialidade do revisor.
- O modo interativo é de terminal e salva incrementalmente; o modo `--decisoes` permite automação, mas ainda exige revisor humano identificado nos dados.
- G3 depende de artefatos de requisitos/ADRs/prompts encontrados no snapshot ou de registros manuais feitos pelo revisor; se nenhum existir e nenhum for registrado, a emissão fica bloqueada.
- Alterar achados ou decisões após uma emissão invalida a emissão vigente (G6 volta a pendente) e preserva a emissão anterior em `emissoes_anteriores`.

## Chaves e verificação

- A verificação autônoma usa a chave pública embutida no certificado; isso confirma integridade e autoria pela chave correspondente ao fingerprint, mas não prova a identidade civil do emissor. Distribua fingerprints por canal confiável quando precisar dessa garantia.
- Perder a chave privada impede novas emissões com o mesmo fingerprint; certificados antigos continuam verificáveis pela chave pública embutida. `mandos chave gerar --forcar` sobrescreve chaves existentes e deve ser usado com cautela.
- Revogação é representada pelo campo `status` (`revogado`); o MVP não possui lista de revogação distribuída nem timestamp authority.
- A consulta de atualização da norma depende de rede/host estático; offline, o comando informa o modo offline e usa cache local quando disponível.

## Escopo do MVP

- PDF mínimo gerado com biblioteca padrão (texto com Helvetica/WinAnsi, sem imagens, formulários ou assinatura PDF separada); a validade está no JSON canônico.
- Não há servidor, banco de dados, interface web, autenticação multiusuário ou integração CI dedicada.
- O site estático é gerado manualmente por `ferramentas/gerar-site.py`; publicação em GitHub Pages é responsabilidade do operador.
