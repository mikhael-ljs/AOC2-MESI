|Nº Entradas cache/Linhas|Tamanho Linha|Taxa de erro|Write-backs|Invalidações|
|-|-|-|-|-|
|16|64 bytes|6,25%|3|3|
|32|64 bytes|6,25%|3|3|
|64|64 bytes|6,25%|3|3|
|16|128 bytes|35,16%|40|42|
|32|128 bytes|35,16%|40|42|
|64|128 bytes|35,16%|40|42|





* A quantidade de entradas não provocou alterações nas métricas. Nas três configurações com linhas de 64 bytes, tivemos uma taxa de erro de 6,25%, três write-backs e três invalidações.



* Nas configurações com linhas de 128 bytes, independentemente da quantidade de entradas, a taxa de erro foi de 35,16%, com 40 write-backs e 42 invalidações.



* Isso mostra que, nos testes realizados, o tamanho da linha teve uma influência muito maior nos resultados do que a quantidade de entradas.



* Uma possível explicação para o aumento das invalidações/Write-backs e dos misses nas configurações com linhas de 128 bytes é a ocorrência do Falso compartilhamento.



* Isso acontece quando núcleos diferentes acessam dados distintos que pertencem à mesma linha de cache. Como o MESI mantém a coerência da linha inteira, uma escrita realizada por um núcleo pode invalidar a cópia dos outros, mesmo que eles estejam acessando palavras diferentes.



* Consequentemente, isso pode provocar novos misses e aumentar o tráfego de coerência.



* False sharing acontece quando núcleos diferentes acessam dados diferentes, mas esses dados estão na mesma linha de cache.
