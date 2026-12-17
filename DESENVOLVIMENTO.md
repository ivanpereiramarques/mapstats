# MapStats 0.6.0

O diretório geo_zonal contém o plugin completo. O manual em inglês fica em geo_zonal/README.md. A versão em português está em geo_zonal/README.pt-BR.md. Instale o arquivo MapStats-0.6.0.zip. Este pacote fonte também inclui os testes e geradores.

## Verificação local

A partir desta pasta, use o Python fornecido com o QGIS. Em PowerShell, ajuste o caminho para a instalação local.

```powershell
$pythonQgis = 'C:\Program Files\QGIS 4.2.1\bin\python-qgis.bat'
& $pythonQgis test_geozonal.py
& $pythonQgis package.py
& $pythonQgis example.py release
```

O primeiro script abre um processo separado com interface fora da tela e perfil temporário. Não execute os testes dentro do console de um projeto em uso. O script usa a instância de projeto do próprio processo para criar e limpar dados fictícios. O segundo gera os dois arquivos ZIP, sem dados locais nem caches. O último grava e reabre o projeto portátil na pasta release. A geração substitui arquivos com os mesmos nomes nessa pasta.

## Idioma e compatibilidade

O inglês é o padrão. O menu Project → Language muda a preferência do MapStats para a próxima abertura do QGIS. Para testar sem alterar preferências, use MAPSTATS_LANGUAGE com en ou pt_BR no processo de teste. O script test_language.py verifica a alternância usando um arquivo INI temporário.

O arquivo test_project.py reabre o projeto sintético e recalcula as sete análises. Prefira gerar o exemplo no QGIS 3.44 e verificá-lo também no QGIS 4. O QGIS 3 pode ignorar configurações de projetos salvos pelo QGIS 4. Os identificadores internos do antigo GeoZonal permanecem estáveis.

O pacote local não envia arquivos a serviços externos. Antes da distribuição pública, inserir os endereços reais da página, do repositório e do rastreador de problemas em metadata.txt. Conferir também os créditos e os dados de citação.

## Cobertura

- Teste de abertura em janela Qt com mapa do QGIS, menus, barras e painel lateral. Simula um painel sem encaixe em (0, 0) e a perda tardia do encaixe. Verifica janela compacta, abas agrupadas, posição flutuante válida e reabertura fora da tela. É um teste com a interface do hospedeiro simulada, em perfil temporário.

- QGIS 4.2.1 com Qt 6 e QGIS 3.44.2 com Qt 5 em Windows. Compatibilidade mínima declarada 3.44.
- Inicialização do complemento, seleção rápida, calculadora e canais derivados, estatísticas e busca por cobertura, CSV, planilha com boxplots editáveis e figuras PNG e SVG.
- Expressões permitidas, operações fora de domínio, cálculos de razão, NoData, divisor nulo, grade de resolução diferente e deslocamentos globais por entrada.
- Modelos sintéticos com uma e duas populações. O teste com uma faixa simulada de zeros identifica grupos adicionais e confirma a recuperação de duas populações quando essas leituras saem do teste. Os pontos da camada não são alterados.
- PCA com reconstrução dos dados padronizados, silhueta contra um exemplo calculado diretamente, KDE integrada, probabilidades do GMM, BIC e camadas classificadas.
- Perímetro total, vizinhos com e sem linha compartilhada, último trecho incompleto, insuficiência de leituras e contraste conhecido em pontos e rasters. Verificação de simbologia e de visualizações.
- Projeto de exemplo com 3.000 leituras sintéticas e dois GeoPackages anexados. O gerador verifica a reabertura, os dois grupos internos e três combinações de contato.

- AUC com empates e separação total, correlação negativa nos três métodos, canais constantes, permutação de rótulos, concordância da vizinhança e triagem de rasters e de pontos.
- As 16 análises, retorno de uma área para a mistura gaussiana, restauração das fórmulas e das revisões, limites e perfis de contato, gravação e escape de texto do HTML. O exemplo guarda sete análises, reabre o QGZ e recalcula o GMM com a receita restaurada.

## Organização do código

- diagnostics.py e diagnostic_plot.py implementam as cinco comparações da versão 0.5.
- sessions.py grava configurações e resultados no projeto do QGIS. report.py exporta HTML sem dependências externas.

- variables.py, formulas.py e spatial.py tratam seleção, expressões e coleta. O interpretador aceita um conjunto limitado de operações e não executa código Python informado pelo usuário.
- populations.py implementa PCA, mistura gaussiana, BIC, silhueta e KDE. research.py reúne pareamento espacial, K-means, comparação de áreas e criação das camadas pontuais.
- contacts.py calcula faixas e trechos e cria a camada de contraste. As geometrias de entrada permanecem intactas.
- advanced.py, analysis_panel.py, advanced_plot.py e analysis_plot.py ligam os resultados à interface do QGIS.
- guide.py e learn.py reúnem a ajuda em linguagem simples e os detalhes de cálculo.
