# MapStats 0.6.1

[English guide](README.md) · [Página do projeto e vídeo](https://ivanpereiramarques.github.io/#mapstats)

Complemento do QGIS para comparar distribuições por área e delimitar manchas semelhantes. O cálculo usa as camadas já carregadas no projeto. Para desenhar polígonos, recomendamos também o Geo Magic Wand. Os dois complementos funcionam de forma independente. A execução não modifica os dados de entrada.

O MapStats inicia em inglês. Para usar português, escolha **Project → Language → Português (Brasil)** no rodapé do painel e reinicie o QGIS. A preferência vale apenas para o plugin neste perfil. Para voltar, escolha **Projeto → Idioma → English** e reinicie.

O MapStats mantém as configurações e os identificadores usados pelo GeoZonal. Os nomes de camadas, campos e entradas salvas são preservados. Relatórios guardados mantêm os textos e imagens originais. Para gerar uma nova versão em outro idioma, restaure o registro e exporte o relatório atual. Abra projetos antigos com a mesma versão principal do QGIS usada para salvá-los ou com uma versão mais recente.

## Instalação

O MapStats está no [repositório oficial de complementos do QGIS](https://plugins.qgis.org/plugins/geo_zonal/). No QGIS 3.44 ou 4.x, abra **Complementos → Gerenciar e instalar complementos**. Na aba **Todos**, procure **MapStats** e clique em **Instalar complemento**.

Para instalar manualmente, baixe [MapStats-0.6.1.zip](https://github.com/ivanpereiramarques/mapstats/releases/download/v0.6.1/MapStats-0.6.1.zip). No gerenciador de complementos, escolha **Instalar a partir do ZIP** e selecione o arquivo sem descompactá-lo.

## Começar

1. Abra o MapStats pelo menu **Complementos** ou pelo ícone dos três boxplots.
2. Na aba **Dados**, escolha uma camada de polígonos e marque **Só selecionados** se quiser restringir a análise. Para uma medição rápida, use **Desenhar área**.
3. **Por polígono** produz uma linha por feição e acrescenta o FID ao rótulo. **Por unidade geológica** une as geometrias de cada valor do campo escolhido antes de amostrar. O agrupamento exige valores preenchidos. Corrija geometrias inválidas antes de calcular.
4. Marque uma ou várias bandas raster ou campos numéricos de camadas de pontos. **Seleção rápida → Gamaespectrometria** sugere canais pelo nome. Confira a seleção, especialmente em rasters multibanda. Ao lado de um campo ou banda, edite a unidade com duplo clique. O rótulo não converte valores. O filtro de texto não desmarca itens ocultos.
5. Clique em **Calcular estatísticas**. Se adicionar outras camadas ao projeto, use **Atualizar camadas**. Depois de editar os dados ou trocar o SRC, recalcule para renovar os resultados.

## Investigar fácies no projeto MapStats_Example_0.6.1.qgz

Para começar sem configurar as entradas, abra o arquivo de exemplo, abra o MapStats e escolha **Projeto… → Restaurar do projeto…**. Há sete análises prontas. A primeira coloca o granito no topo da tabela de heterogeneidade. A segunda colore as duas nuvens. Em **Criar grupos**, confira a distribuição dos pontos no mapa. O relatório HTML de exemplo reúne as sete análises e abre sem QGIS.

Para reproduzir as etapas manualmente, siga as instruções abaixo.

O exemplo opcional reúne 3.000 pontos em malha de 100 m, um único granito e duas encaixantes. As coordenadas e as leituras são fictícias. Os dados estão embutidos no projeto.

1. Abra o projeto no QGIS. Em **Dados**, escolha **Synthetic units**, **Por unidade geológica**, campo **unit**. Use **Seleção rápida → Gamaespectrometria** para marcar K, eTh e eU. Marque também **Edge**, uma resposta sintética separada.
2. Em **Calculadora**, escolha **eU / eTh**. Associe A a eU e B a eTh. Aplique e clique em **Calcular estatísticas**. Confira a variável U_Th na aba de boxplots.
3. Em **Análises → Grupos prováveis (GMM)**, selecione **Granite**. Em **Escolher canais**, mantenha apenas K, eTh e eU. Execute com até cinco componentes. No teste do projeto, o modelo com menor BIC separou as 917 leituras do granito em dois grupos de 451 e 466 pontos. Use **Exibir** para ver os grupos e **Criar grupos** para inspecionar as probabilidades no mapa.
4. Compare com **PCA**, **Densidade KDE** e **Silhueta**. No gráfico de PCA, arraste um retângulo sobre uma nuvem e veja onde os pontos ocorrem. Uma componente estatística pode refletir variações de cobertura ou aquisição. Confira a geologia em campo.
5. Em **Contatos**, use **Granite**, canal **Edge**, largura de 100 m, cinco faixas por lado, trechos de 500 m e N mínimo de 1. O perímetro gera 23 trechos. A vizinha Gneiss gera 12 e Quartzite gera 11. Confira o lado leste no mapa de calor. O sinal é elevado dos dois lados da borda e o contraste entre as medianas pode ser pequeno.
6. Clique em uma coluna do mapa de calor. Volte ao perfil transversal para conferir o trecho. Em **Mapa de contraste**, compare as colunas de borda com o Δ. **Criar linhas** guarda os resultados em memória, sem editar os polígonos.

## Guardar um trabalho

O botão **Projeto…** fica no rodapé do painel. Cada entrada recebe um nome. Salve também o projeto do QGIS com **Ctrl+S**. Uma cópia do projeto pode incluir gráficos, resultados, fórmulas, nomes das fontes e coordenadas de leituras revisadas.

- Em **Dados**, guarde as variáveis, fórmulas, ajustes, unidades e o agrupamento. As análises já calculadas guardam as entradas usadas no último cálculo. Depois de editar uma fórmula, recalcule antes de guardar uma análise.
- Em **Estatísticas e boxplots**, guarde o boxplot da variável atual e o resumo. Em **Análises**, guarde a visualização que está aberta e seus parâmetros. As leituras ocultas ou excluídas são verificadas por identificação, valor e localização ao restaurar. A seleção feita por arraste no gráfico é temporária.
- Em **Áreas similares**, guarde os parâmetros da fonte ativa e os limites da tabela. Ao restaurar, confira os limites e a extensão atual antes de executar uma busca. Os limites guardados continuam com os valores anteriores. As camadas temporárias devem ser exportadas separadamente.
- **Restaurar do projeto…** recupera as fórmulas e opções. As análises são recalculadas nas camadas atuais. Uma mudança na fonte pode mudar os resultados. Mantenha os identificadores e nomes das camadas. Com **Só selecionados** é preciso repetir a seleção de feições. Para uma área desenhada provisoriamente, exporte o relatório enquanto a análise estiver aberta.
- **Exportar relatório atual em HTML…** fica disponível nas abas de boxplots ou de análises com resultado. **Exportar análises guardadas em HTML…** reúne as cópias guardadas sem recalcular. O arquivo abre localmente e contém imagens, tabelas e método. Cada tabela traz até 3.000 linhas. Para levar a tabela completa use o CSV. Imagens aumentam o tamanho do projeto.
- Ao abrir, o MapStats verifica se o QGIS reservou espaço para o painel. Se faltar o encaixe, o painel tenta ocupar a parte inferior. Em janelas pequenas, as abas permitem rolagem. Uma posição flutuante visível é preservada. O duplo clique no título encaixado é ignorado. O botão de flutuar continua disponível.

## Seleção e variáveis calculadas

A seleção rápida acrescenta correspondências pelos nomes. Para Landsat 8/9, Sentinel-2 e ASTER, procure usar o identificador do sensor e a banda física no nome da camada ou banda. A sequência genérica de um arquivo multibanda é ambígua. Use o filtro e **Marcar todos os visíveis** ou guarde a seleção como predefinição. As predefinições guardam nomes de camadas e canais no perfil do QGIS. Confirme os resultados em casos de homônimos.

A calculadora aceita expressões com A a H, números com ponto decimal, parênteses, +, -, *, /, ^, **abs**, **sqrt**, **ln**, **log10** e **exp**. A expressão é avaliada antes de agregar as leituras. Escolha campos da mesma camada de pontos ou bandas raster. Em rasters, a referência é a grade da entrada de maior pixel estimado, com vizinho mais próximo. Confira o registro espacial e a resolução. NoData, nulos, valores não finitos e divisões com módulo do denominador menor ou igual ao limite são descartados. O limite inicial é zero.

As variáveis podem ser editadas ou removidas pela calculadora. Para reutilizá-las, guarde a configuração em **Projeto…** e salve o projeto do QGIS. Recalcule as estatísticas após cada alteração. Os resultados funcionam nos boxplots, análises, contatos e buscas. A revisão de uma entrada após o cálculo é própria daquela variável e não se propaga às outras. Para alterar a cobertura de todas as derivações, trate as entradas antes do cálculo.

### Ajustes antes da divisão

O padrão em todos os modelos é **Sem ajuste**. Clique em **Como funciona?** na calculadora para ver exemplos. Em **Letras**, digite B para ajustar só o denominador de A/B ou deixe vazio para aplicar a cada entrada separadamente. Considere uma entrada com −0,20, 0,50 e 2,00 e valor de referência 0,01.

| Opção | Resultado | Cuidados |
| --- | --- | --- |
| Sem ajuste | −0,20, 0,50 e 2,00 | A divisão por zero é sempre descartada. |
| Translação aditiva | 0,01, 0,71 e 2,21 | Soma a diferença até o alvo se o mínimo for menor. Um extremo pode deslocar toda a banda. |
| Piso | 0,01, 0,50 e 2,00 | Troca apenas as leituras menores. Pode acumular observações no piso. |
| Máscara | Sem dado, 0,50 e 2,00 | Ignora a leitura se a entrada ficar abaixo do valor estabelecido. |
| Somar constante | −0,19, 0,51 e 2,01 | Aplica a mesma soma informada, qualquer que seja o mínimo. |

A translação varre cada fonte inteira respeitando os filtros da camada e os valores NoData. Cada entrada mantém o mesmo deslocamento em todas as áreas e nas buscas. Os parâmetros da análise registram o mínimo e o deslocamento. A fórmula não altera a fonte. O limite de divisão considera o módulo do divisor **depois** do ajuste. Use limite de divisão zero para conservar divisores transladados até 0,01.

Para imagens de satélite, confira as máscaras de qualidade e a escala radiométrica antes de calcular índices. A translação por mínimo da cena muda índices normalizados. As referências para [reflectância Landsat](https://www.usgs.gov/faqs/how-do-i-use-a-scale-factor-landsat-level-2-science-products), [NDVI](https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index) e [Sentinel-2](https://sentiwiki.copernicus.eu/web/s2-products) descrevem os produtos e suas convenções.

### Medição rápida

Marque os canais em **Dados** e clique em **Desenhar área**. No mapa, crie um vértice por clique esquerdo. **Backspace** desfaz o último vértice e **Esc** cancela. Depois de pelo menos três vértices, clique com o botão direito ou tecle **Enter**. O cálculo começa automaticamente se houver canais marcados. Também é possível desenhar primeiro, marcar os canais e calcular em seguida.

O contorno fica disponível como **Área provisória**. Um novo desenho concluído substitui o anterior. **Limpar desenho** remove o contorno. Os resultados do último cálculo ficam disponíveis para revisão e exportação até o próximo cálculo ou troca de projeto. O desenho não entra na lista de camadas nem é salvo com o projeto. Para comparar várias áreas entre si, use uma camada de polígonos.

## Exemplo das versões anteriores · GeoZonal_Exemplo.qgz

O projeto contém quatro rasters de 100 m, quatro polígonos e 390 estações em dez linhas. Os dados e a posição são fictícios. Os pontos reproduzem valores sintéticos arredondados para testar a interface.

1. Selecione **Unidades sintéticas**, **Por unidade geológica** e o campo **unidade**. Use **Seleção rápida → Gamaespectrometria** e **Calcular estatísticas**. As quatro áreas viram três unidades e há oito variáveis, quatro de cada fonte.
2. Selecione **eTh (ppm)** e **Granito A**. Clique no círculo de 64 ppm. O mapa vai ao centro da célula L31 C35 em X 503450 e Y 7646950, EPSG 31982. Ocultar reduz o gráfico de 310 para 309 leituras e mantém a tabela com 310. Excluir reduz os dois para 309. Desfaça as duas ações.
3. Em **Canais lado a lado**, confira K, eTh, eU e CT em vermelho, verde, azul e preto. A segunda linha mostra os pontos. Cada diagrama tem seu próprio eixo. Leia as escalas antes de comparar as alturas. Em **Cores e composição…** altere títulos, unidades visuais, ordem, visibilidade e número de colunas.
4. Em **Áreas similares**, escolha **Granito A**, fonte **Rasters**, os quatro canais, **Intervalos por canal**, **P05 a P95** e mínimo de quatro células. Marque **Excluir referência** e desmarque **Só extensão visível**. Na grade original, surgem cinco manchas com 151, 89, 41, 28 e 10 células.
5. Com os mesmos canais e **Mahalanobis**, corte no percentil 95 da referência, o teste produz cinco manchas que somam 667 células. Experimente desmarcar CT para comparar a assinatura dos três canais do ternário.
6. Volte aos intervalos do passo 4 e clique em **Compatibilidade (%)**. Dentro da referência passam 237 de 310 células válidas (76,45%). Fora passam 328 de 15.654 (2,10%). Com o filtro de quatro células e a referência excluída, as cinco manchas somam 319 células. As outras nove pertencem a manchas menores.
7. Na aba **Análises**, escolha **Histograma**, o raster de eTh e **Granito A**. Clique em **Executar**. Selecione a barra de 64 ppm. **Criar camada** produz um ponto no centro dessa célula. Troque para **Dispersão**, use os rasters de eTh e eU e selecione uma nuvem de pontos arrastando o mouse.

## Explorar e revisar

**Boxplots** compara a mesma variável entre áreas em uma escala comum. **Canais lado a lado** reúne os canais de uma área. A caixa vai de Q1 a Q3. Os bigodes chegam aos valores observados mais extremos dentro de Q1 − 1,5 × IQR e Q3 + 1,5 × IQR. Círculos além dos bigodes podem representar anomalias de interesse. Não há exclusão automática.

- Clique em um círculo para localizar a estação ou o centro do pixel. Cliques repetidos alternam atípicos sobrepostos ou muito próximos. Sobre a caixa, o clique busca a medição visível de valor mais próximo. Confira valor, identificador e coordenadas antes de revisar.
- O botão direito abre as ações de revisão. **Ocultar no gráfico** refaz a distribuição visual e mantém as estatísticas e a referência. **Excluir da análise** retira a medição do gráfico, das estatísticas e do ajuste da referência nessa área e variável. Ao rever a referência, confira novamente os limites manuais do canal.
- Desmarcar **Atípicos** em **Cores e composição…** esconde apenas os símbolos. **Reincluir** restaura a leitura escolhida em **Leituras da área**. **Desfazer** reverte a última revisão. A revisão é temporária. Exporte antes de recalcular ou encerrar.
- **Mínimo** e **Máximo** usam os extremos da tabela. Em caso de empate, usa-se a primeira ocorrência para o mínimo e a última para o máximo, em ordenação estável.
- Selecione uma medida ou um extremo e use **↓ Menor** ou **↑ Maior**. Cada clique move o mapa até a próxima leitura de valor estritamente menor ou maior, saltando empates e exclusões. Leituras ocultas só no gráfico continuam acessíveis. O botão é desativado quando o extremo é atingido.
- A paleta pode seguir os canais, a legenda dos polígonos, uma cor única ou cores personalizadas. Se a unidade tiver vários símbolos, usa-se a primeira cor encontrada. As preferências podem ser salvas no perfil do QGIS.

## Exportar

**Excel · boxplots editáveis** gera gráficos XY formados por séries de linhas e marcadores. Cada objeto aceita edição de título, cor, espessura e posição no Excel. O menu de edição é o de dispersão XY. A orientação é vertical e as caixas usam contornos. A aparência preenchida do QGIS é preservada em PNG e SVG.

- **Por área** mostra os canais marcados para a área ativa. **Comparação** reúne até doze áreas por gráfico para cada canal. **Caixas** fornece os valores editáveis dos bigodes, quartis, mediana e média. **Traçados** contém os vértices e os valores individuais dos atípicos. As séries apontam para essas células.
- **Leituras** registra os valores visíveis em cada série. **Resumo**, **Extremos**, **Revisão** e **Método** documentam a análise no QGIS. Essas tabelas são registros da exportação. Alterar as leituras no Excel não recalcula a análise. Para revisar a amostra inteira, use o painel e exporte de novo.
- **Excel · só tabelas** omite os gráficos e as séries. Os arquivos CSV usam UTF-8. Em português, o separador de campos é ponto e vírgula e o decimal é vírgula. Em inglês, os campos usam vírgula e o decimal é ponto. O CSV de leituras inclui os valores ocultos e excluídos com o estado atual e as coordenadas no SRC da fonte. Os índices de linhas e colunas começam em 1 no canto superior esquerdo.
- Em **Boxplots** ou **Canais lado a lado**, marque **Vertical** para mudar a orientação daquela aba. Para guardar a preferência no perfil, confirme **Cores e composição…** com a opção de lembrar ativada.
- Para montar uma figura em outro programa, escolha a variável e a área e use **Boxplot único · PNG** ou **Boxplot único · SVG**. A imagem tem fundo transparente, identificação da série e contagem de leituras visíveis. A orientação segue a aba do gráfico. Nas abas de tabelas, vale a orientação de **Boxplots**. **Boxplot único · Excel** gera um gráfico vertical editável e as tabelas da série escolhida.
- **Gráfico da aba · PNG** e **Gráfico da aba · SVG** exportam a composição completa em **Canais lado a lado**. Nas demais abas, exportam a comparação da variável ativa.

## Amostragem e interpretação

**N** conta leituras válidas. A **média** pode ser muito influenciada por uma anomalia intensa. A **mediana** separa a metade inferior da superior. **P10** é o percentil 10. **Q1** e **Q3** são os percentis 25 e 75. O **IQR** é a largura da metade central, calculada por Q3 − Q1. O **DP** mede a dispersão em torno da média. O **MAD** é a mediana dos desvios absolutos em relação à mediana, menos sensível a valores extremos. Todos esses indicadores de posição e dispersão mantêm a unidade do canal.

- Raster numérico real em grade regular com dimensão definida pelo provedor do QGIS. Usa a grade que o QGIS entrega e a regra de centro de célula da rasterização do GDAL. Sem ponderação pela fração do pixel. Uma área pequena pode retornar zero células. Analise os canais numéricos originais, pois os canais RGB de uma composição renderizada não têm a mesma interpretação.
- Pontos intersectando o polígono, inclusive no limite. Cada parte de um multiponto entra separadamente. Um ponto em um contato pode pertencer a duas áreas distintas. Na mesma unidade uma sobreposição conta apenas uma vez. A geometria é transformada para o SRC da fonte antes da coleta.
- NoData reconhecido pelo provedor, valores nulos e não finitos são descartados. Valores finitos como −9999, zero e negativos são válidos salvo se configurados como NoData. Confira os valores sentinela do levantamento antes do cálculo.
- Peso 1 por leitura. A distribuição dos pontos pode refletir a densidade das linhas de voo. O número de células de uma grade interpolada não mede o número de dados independentes. DP populacional, MAD sem fator de escala, percentis com interpolação linear em (N − 1) × p.
- Os resultados e os valores para revisão permanecem na memória. A busca usa uma máscara da área comum e polígonos em memória. Para grades muito grandes, comece com poucos polígonos e limite a busca à extensão visível. A interface permite cancelar entre blocos. União, ordenação e poligonização extensas podem demorar.

## Procurar áreas similares

Ajuste a referência e marque os canais que devem participar. A busca inclui por padrão o interior e o exterior do polígono ou da unidade. Marque **Excluir referência** para restringir os resultados à parte externa. Uma mancha contínua pode cruzar o limite do polígono quando a referência é incluída.

A fonte pode ser um conjunto de rasters ou os campos de uma camada de pontos. Em ambos os casos a busca usa apenas observações completas nos canais escolhidos. Distância menor indica maior semelhança.

- **Intervalos por canal** exige que todos os canais estejam dentro dos respectivos limites inclusivos. Escolha P05–P95, Q1–Q3, média ± um DP ou mínimo e máximo. Dê duplo clique para editar com ponto ou vírgula decimal. O raster opcional de distância mostra o maior afastamento relativo ao centro das faixas. Até 1 indica compatibilidade. Uma faixa de largura zero exige igualdade.
- **Euclidiana padronizada** mede o afastamento ao centro da referência depois de dividir cada canal pelo seu DP. **Mahalanobis** também considera como os canais variam juntos. Por exemplo, se eTh e eU costumam crescer juntos, um eTh alto com eU baixo pode destoar dessa relação. A matriz é regularizada se houver direções de variação quase nula. O painel informa quando isso ocorre.
- O corte pode ser uma distância máxima ou um percentil das distâncias na própria referência. P95 não expressa probabilidade geológica. Evite usar muitos canais com poucos pontos ou canais quase constantes. Em intervalos, os limites automáticos vêm das estatísticas individuais. Nos dois outros métodos, a referência é ajustada com os vetores completos na grade ou nos pontos de busca.

### Rasters

Em **Grade e alinhamento…**, o modo automático usa o canal com maior área de pixel estimada. Também é possível escolher um raster marcado e definir uma célula quadrada nas unidades do seu SRC. Rasters alinhados compartilham o SRC, o tamanho dos pixels e a posição das bordas das células, mesmo que tenham extensões diferentes.

Na parte comum das grades, o método padrão é vizinho mais próximo. Bilinear combina vizinhos e média por área agrega células menores. **Exigir alinhamento** interrompe a busca quando seria preciso reamostrar. A reamostragem vale só para a busca. Os originais e as estatísticas individuais são preservados. Pixels reamostrados podem repetir informações. A vizinhança considera quatro lados, sem unir manchas que se tocam apenas pelo canto.

### Pontos do levantamento

Cada ponto completo recebe distância, indicador de compatibilidade e identificador do alvo. O valor zero no campo alvo indica que o ponto ficou fora de um agrupamento aceito. A camada de saída também traz o FID de origem e os canais usados.

Em **Linhas e agrupamento…**, ajuste a distância de ligação entre vizinhos em metros e, se houver um campo de linha de voo, o número mínimo de linhas distintas. Os contornos resultam da união de círculos de raio igual à metade da distância de ligação. São aproximações da cobertura das medições. Para fontes em coordenadas geográficas, os cálculos métricos usam a zona UTM do centro da referência. Confira a projeção em áreas extensas.

O ajuste opcional por célula dá o mesmo peso total a cada célula ocupada no modelo de distância. A tabela de estatísticas continua contando uma vez cada leitura. A interpolação IDW opcional usa até oito vizinhos no raio de ligação e pesos inversamente proporcionais ao quadrado da distância. Ela interpola apenas as distâncias de similaridade e não participa da seleção dos pontos ou do desenho dos polígonos.

### Guardar resultados

**Excluir referência** retira a área de treinamento da busca. **Só extensão visível** limita o trabalho ao retângulo da vista. As camadas são temporárias. Para guardar polígonos ou pontos, use **Exportar → Salvar feições como…** e escolha GeoPackage. Salve também o raster de distância se desejar mantê-lo. Compare os alvos com geologia, relevo e qualidade da aquisição antes de interpretar qualquer correspondência litológica.

### Como ler a compatibilidade

**Compatibilidade (%)** aplica o mesmo critério de busca e informa quanto da cobertura válida atende a esse critério, antes de filtrar por tamanho mínimo de mancha ou número de linhas de voo. O relatório inclui a referência mesmo quando **Excluir referência** está marcado para a geração de alvos. Com **Só extensão visível**, o denominador se restringe à vista. Uma célula vazia na coluna de percentual indica ausência de cobertura válida.

Em rasters, o denominador é a área das células com todos os canais válidos. Usa-se a célula inteira se o centro cair na área. O total geométrico do polígono é informado separadamente. Em pontos, divide-se o número de medições compatíveis pelo de medições completas. Uma linha de voo mais densamente amostrada pesa mais. As demais unidades aparecem em linhas independentes e podem se sobrepor. Evite somar essas linhas.

Se 60 dos 80 hectares válidos passarem, a compatibilidade é de 75%, mesmo que o polígono tenha 100 hectares. A própria referência pode ter compatibilidade inferior a 90% com P05–P95 porque cada canal impõe seu próprio intervalo. O resultado interno descreve o ajuste. Use uma área independente para testar uma hipótese.

## Análises

Depois do cálculo inicial, abra a aba **Análises**, escolha o método, confira a fonte e clique em **Executar**. **Como interpretar** explica o resultado com um exemplo e indica o que conferir antes de tirar conclusões. A aba **Detalhes do cálculo** apresenta os critérios usados. A **Tabela** contém os números do gráfico. **CSV** inclui o método e os parâmetros. **PNG / SVG** exporta a figura. Seleções no gráfico destacam localizações no mapa. **Criar camada** guarda os pontos temporariamente no projeto.

| Método | Como usar e interpretar |
| --- | --- |
| Histograma | A altura de cada barra conta valores naquela faixa. Clique ou arraste para conferir onde ocorrem. Varie o número de classes e confira a posição dos pontos. |
| Dispersão | Cada ponto representa um par de canais no mesmo local. Arraste para selecionar um conjunto de pontos. O coeficiente de Pearson varia de −1 a +1. Perto de zero a relação linear é fraca. Um canal constante deixa o coeficiente indefinido. |
| Ranking de unidades | Ordena os perfis pela semelhança com a referência. Observe o N mínimo, a menor contagem válida entre os canais. Poucas medições tornam o perfil mais incerto. |
| Matriz de similaridade | Cada cruzamento mostra o índice entre duas áreas. A diagonal é 100. Compare grupos com perfis próximos e consulte os valores exatos na tabela. |
| Dendrograma | Une primeiro os perfis mais próximos. A posição horizontal de cada união indica a distância média entre os pares dos dois conjuntos. A ordem vertical das folhas serve para leitura. |
| Subpopulações | K-means divide uma área em 2 a 12 grupos de valores semelhantes. Compare as médias nas unidades originais e use **Criar camada** para mapear os grupos. Varie o número de grupos e verifique se o padrão se mantém. |
| Contatos | Compara faixas de distância ao limite mais próximo. As distâncias são negativas fora e positivas dentro. A linha mostra a mediana e a faixa colorida vai de Q1 a Q3. Cinco faixas de 100 m por lado cobrem 500 m em cada direção. |
| PCA | PC1 e PC2 representam os dois primeiros eixos da matriz de correlação. A tabela mostra variância e coeficientes. A camada guarda os escores de todas as componentes. |
| Grupos prováveis (GMM) | Compara de 1 até 12 componentes gaussianas com covariância completa. Usa até 20 mil observações no ajuste e todas as leituras completas na classificação. O modelo de menor BIC fornece uma probabilidade por componente e uma classe por ponto. |
| Densidade KDE | Estima a densidade gaussiana em grade, em uma ou duas dimensões. Varie o fator de suavização de Scott e confira se os picos persistem. |
| Silhueta | Compara separação e coesão das classes K-means em distâncias euclidianas padronizadas, com até 2 mil observações. A silhueta não avalia a hipótese de um único grupo. |

**Assinaturas por área** desenha o perfil das medianas padronizadas. A linha laranja destaca a referência. A tabela traz as medianas nas unidades originais. A posição relativa muda conforme o conjunto de áreas.

**Poder de separação** compara duas áreas. Use os seletores **Área A** e **Área B** na mesma linha. Passe o ponteiro sobre um nome para vê-lo por inteiro. Ordena os canais pela AUC orientada de 0,5 a 1, com empates valendo meio ponto. O d de Cohen é assinado na ordem A menos B. A sobreposição e a distância de Bhattacharyya usam frequências relativas em 32 classes comuns. Um canal pode ter AUC próxima de 0,5 e ainda distinguir distribuições com larguras diferentes.

**Matriz de correlação** compara os canais nas mesmas leituras de uma área. Pearson mede relação linear, Spearman usa a ordem dos valores e Kendall compara pares. Valores constantes ficam em branco. **Matriz de similaridade** compara as distribuições das áreas.

**Sensibilidade** refaz a divisão por K-means após retirar cada canal, sempre com os mesmos pontos e o mesmo número de grupos. Alinha os números das classes antes de contar quantos pontos mudaram de grupo. Uma mudança grande também pode indicar que a divisão é instável.

**Heterogeneidade** ordena as áreas pela largura dos 50% centrais das leituras (IQR), dividida pela média das larguras por canal e depois promediada entre canais com alguma largura positiva. Só entram áreas com pelo menos 20 leituras completas e pelo menos 2 × (número de canais + 1). A triagem adicional usa até 2.500 posições por área. Ela procura picos na densidade, compara uma e duas nuvens e informa a proporção de vizinhos da mesma classe em relação ao acaso. O número de picos, o BIC e a vizinhança aparecem em colunas próprias e não alteram o ranking. Nos gráficos de barras de heterogeneidade, sensibilidade e poder de separação aparecem as primeiras 40 linhas.

Dê duplo clique em uma linha da tabela de heterogeneidade e depois clique em **Executar**. O GMM compara uma e duas nuvens com os mesmos canais. **Nuvens e incerteza** mostra até 60 mil pontos nos dois primeiros canais ou o canal único contra a maior probabilidade. Os círculos pretos destacam casos abaixo de 70% para o grupo mais provável. Esse valor serve apenas de referência visual. O ajuste considera todos os canais escolhidos e até 20 mil leituras, por isso pode divergir da triagem. A camada inclui todas as classificações, com p_max e as probabilidades por grupo. Confira a qualidade e a distribuição dos dados antes de interpretar os grupos.

As visualizações com mais de 3.000 linhas mostram uma prévia da tabela. O CSV exporta todas as linhas da visualização atual. As camadas temporárias podem ser exportadas pelo QGIS. **Como interpretar** informa o método e os cuidados específicos de cada análise.

### Ler os contatos

**Sem divisão** preserva o perfil agregado. Um comprimento positivo divide cada parte em trechos e permite abrir o mapa de calor com a distância acumulada no eixo X e distância transversal no eixo Y. Uma linha pontilhada vertical separa partes desconectadas. O último trecho de cada parte pode ser mais curto. Cada leitura é atribuída ao trecho mais próximo, com desempate pelo menor índice. Na opção com vizinha, as duas áreas precisam ter sido analisadas e compartilhar uma linha sem sobreposição. O lado externo fica restrito à vizinha. O programa rejeita uma grade com mais de 10 mil trechos ou 120 mil combinações de faixa e trecho.

A cor do mapa de calor expressa a mediana por faixa. A camada de linhas traz o contraste **mediana interna menos mediana externa** para todo o alcance. Tons vermelhos indicam valores internos maiores, azuis indicam valores externos maiores e cinza indica N insuficiente. A intensidade usa terços do maior módulo observado. Compare os valores numéricos ao mudar de área. O N mínimo se aplica por faixa no perfil e no mapa de calor e por lado no contraste. Em cada lado a coluna de borda compara a mediana da faixa mais próxima com a da mais distante, exigindo duas ou mais faixas. O Δ mede diferença e não significância estatística.

### Como o índice de similaridade é calculado

O ranking, a matriz e o dendrograma usam P10, Q1, mediana, Q3 e P90 de cada canal. Duas áreas com medianas iguais podem diferir nos valores extremos. Para comparar unidades de medida diferentes, cada canal é padronizado pela média e pelo DP dos cinco percentis do conjunto de áreas. Cada área recebe o mesmo peso. Canais constantes e áreas com algum canal sem dados são omitidos. São necessárias de duas a 500 áreas para a comparação.

A distância **d** é a raiz da média das diferenças padronizadas ao quadrado. O índice descritivo do MapStats é **100 / (1 + d)**. Para distâncias 0, 1 e 3, os índices são 100, 50 e 25. Um índice 50 não significa que metade da superfície passou na busca, nem atribui probabilidade à presença da mesma rocha. A seleção de canais e de áreas influencia a escala. Compare os índices dentro de um mesmo conjunto. Evite incluir duas vezes uma mesma variável.

### O que entra na análise

- Histograma, dispersão e KDE usam os valores visíveis. A ocultação altera também as tabelas desses gráficos. A exclusão afeta os cálculos da área e do canal revisados. As demais análises incluem leituras apenas ocultas.
- Dispersão, KDE bivariada, PCA, GMM, K-means, correlação, sensibilidade e heterogeneidade combinam campos da mesma camada de pontos por feição e posição. Para rasters, usam vizinho mais próximo na grade comum do canal com maior área de pixel estimada. Só entram pares ou vetores completos. Na dispersão, a figura e o destaque no mapa podem usar uma amostra para agilizar o desenho. A seleção e a camada criada usam todos os registros correspondentes.
- K-means padroniza os canais com variação e usa cinco inicializações com semente 42. Acima de 50 mil observações, ajusta os centros numa amostra de 50 mil e atribui todas as observações completas aos grupos. A localização não entra no cálculo. O número do grupo segue o centro em ordem crescente no primeiro canal com variação. Os grupos são hipóteses a verificar no mapa.
- Por padrão, Contatos usa o perímetro completo, incluindo furos e bordas do recorte. Em uma unidade dissolvida, as divisões internas desaparecem. O perfil pode reunir vários vizinhos externos. O limite zero pertence à faixa interna. A análise lê também as medições externas à área e considera exclusões feitas na referência. Prefira larguras compatíveis com a resolução dos dados. Quando necessário, o cálculo usa uma projeção UTM local.

## Ambiente

A versão 0.6.1 foi testada em Windows com dados sintéticos no PyQGIS 4.2.1 (Qt 6) e 3.44.2 (Qt 5). A compatibilidade declarada começa no QGIS 3.44. Usa NumPy e GDAL/OGR do QGIS. O XLSX requer openpyxl. A aba Análises usa Matplotlib. A KDE, as comparações de perfis, a correlação, a sensibilidade, a heterogeneidade e a interpolação IDW usam SciPy. O ajuste das populações usa NumPy e dispensa scikit-learn. Contatos usa Shapely 2. A disponibilidade dessas bibliotecas depende da instalação do QGIS.

## Autoria e licença

Ivan Pereira Marques · 2026 · [GPL-3.0-only](LICENSE)
