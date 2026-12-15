# Instalação

1. Extraia o ZIP e copie README.md, assets/, scripts/ e .github/ para a raiz do repositório público `henriqueanthonycs/henriqueanthonycs`. Inclua a pasta oculta `.github`.
2. Faça commit dos arquivos na branch padrão. Acesse Actions > Atualizar painéis do perfil > Run workflow.
3. A rotina atualiza o README e os SVGs diariamente. Se o push for bloqueado, verifique Settings > Actions > General > Workflow permissions e as regras da branch. Não é necessário criar token pessoal.

## Fontes e metodologia

- Nome, bio, links sociais e contato público: API do perfil. Preencha seu perfil do GitHub para exibir esses campos. A saudação, o título profissional e a frase são elementos editoriais fixos no script.
- Contadores: repositórios públicos da conta, estrelas e forks recebidos nesses repositórios, seguidores, linguagens distintas nos projetos e commits públicos indexados pela busca `author:USUARIO`. A busca de commits não cobre necessariamente todas as branches ou commits privados.
- Radar: até oito linguagens mais frequentes, com escala de 0 a 100%. Cada valor é a porcentagem de projetos públicos próprios com código detectado em que a linguagem aparece. Exclui forks, o repositório especial do perfil e projetos sem linguagem detectada. As porcentagens não precisam somar 100%, porque um projeto pode usar várias linguagens. Se houver menos de três linguagens, o painel mostra barras. Frequência não mede proficiência, nem autoria de cada linha de código.
- Tecnologias e tópicos: linguagens e tópicos registrados pelo GitHub nos repositórios elegíveis. O detector de linguagens não identifica todas as bibliotecas e frameworks; não atribuímos competências sem evidência.
- Destaques: até seis repositórios próprios, ordenados por estrelas e, em caso de empate, atividade recente. Descrições são copiadas dos metadados.
- Ícones: Skill Icons e Shields.io. Os SVGs dos painéis são gerados localmente.
- Uma falha da API interrompe a atualização antes de publicar, mantendo a versão anterior. Os dados privados não são coletados nem publicados.

A primeira versão contém espaços de espera, sem estatísticas fictícias. O README é gerado integralmente pelo script; para modificar a apresentação fixa, edite a função readme().
