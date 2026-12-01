#define _GNU_SOURCE
#include <sys/stat.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <sys/mman.h>
#include "mede_time.h"

#define SIZE 100 
#define MAX_LINHAS_arquivo1 1000
#define NOME_ARQ_SIZE   50
#define TRUE 1 
#define FALSE 0
    FILE *f1;
    FILE *f2;
char sequencia_busca[MAX_LINHAS_arquivo1][SIZE];
size_t tamanhos_busca[MAX_LINHAS_arquivo1];
const char *arquivo2_mapeado;
long arq2_size;
int busca_linha(long *i_seq,long i_linha_seq_busca)
{
  const char *inicio = arquivo2_mapeado + *i_seq;
  size_t restantes = (size_t)(arq2_size - *i_seq);
  const char *newline = memchr(inicio, '\n', restantes);
  size_t tamanho = newline != NULL ? (size_t)(newline - inicio) : restantes;

  // Avanca alem da linha
  *i_seq += (long)tamanho;
  if(newline != NULL) // Contar o \n 
    *i_seq += 1;
  if (newline != NULL && tamanho > 0 && inicio[tamanho - 1] == '\r')
    tamanho--;

  // Verificar se a linha na memoria mapeada = linha no vetor
  return tamanho == tamanhos_busca[i_linha_seq_busca] &&
         memcmp(sequencia_busca[i_linha_seq_busca], inicio, tamanho) == 0;
} 
int main(int argc, char *argv[])
{
    char arq1[NOME_ARQ_SIZE];
    char arq2[NOME_ARQ_SIZE];
    long ocorrencias;
    long i_seq;
    long linha;
    TIMER_CLEAR;

    // Abrir o arquivo da sequencia de cadeias buscada 
    if (argc == 3){
    	f1 = fopen(argv[1], "r");
    	f2 = fopen(argv[2], "r");
    }

    else{
    	printf("Digite o nome do arquivo 1(seqs a serem buscadas): ");
    	scanf("%s",&arq1);
    	printf("Digite o nome do arquivo 2 (em que as seqs serao buscadas):");
    	scanf("%s",&arq2);
    	f1 = fopen(arq1, "r");
    	f2 = fopen(arq2, "r");
    }

    // Verificacao do nome do arquivo
    if(f1 == NULL){
    	printf("Arquivo 1  nao encontrado\n");
    	exit(1);
    }
    if(f2 == NULL){
    	printf("Arquivo 2  nao encontrado\n");
    	exit(1);
    }


    // Leitura do arquivo 1 linha por linha e busca pela sequencia lida
    // Leitura do arquivo 2 linha por linha ao buscar a sequencia lida do arquivo 1
    TIMER_START;
printf("INICIO\n");
fflush(stdout);
    // Obtem o tamanho e mapeia arquivo2 sem copiar o arquivo inteiro
    struct stat info;
    char pequeno[32768];
    if (fstat(fileno(f2), &info) < 0) {
      perror("fstat");
      return 1;
    }
    arq2_size = info.st_size;
    printf("INICIO\n");
    fflush(stdout);
    if ((size_t)arq2_size <= sizeof pequeno) {
      if (fread(pequeno, 1, arq2_size, f2) != (size_t)arq2_size)
        return 1;
      arquivo2_mapeado = pequeno;
    } else {
      arquivo2_mapeado = mmap(NULL, (size_t)arq2_size, PROT_READ,
                             MAP_PRIVATE, fileno(f2), 0);
      if (arquivo2_mapeado == MAP_FAILED) {
        perror("mmap");
        fclose(f1);
        fclose(f2);
        return 1;
      }
    }

  // Leitura de uma linha de arq1
    linha=0;
    while (linha < MAX_LINHAS_arquivo1 &&
           fgets(sequencia_busca[linha], SIZE, f1) != NULL) {
      // Guarda o tamanho da linha
      size_t tamanho = strlen(sequencia_busca[linha]);

      //Desconsidera CRLF
      if (tamanho > 0 && sequencia_busca[linha][tamanho - 1] == '\n') {
        tamanho--;
        if (tamanho > 0 && sequencia_busca[linha][tamanho - 1] == '\r')
          tamanho--;
      }
      tamanhos_busca[linha] = tamanho;
      linha++;
    }
    if (linha == 0 || (linha == MAX_LINHAS_arquivo1 && fgetc(f1) != EOF)) {
      fprintf(stderr, "Padrao vazio ou acima do limite de linhas\n");
      if ((size_t)arq2_size > sizeof pequeno)
        munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
      fclose(f1);
      fclose(f2);
      return 1;
    }
    ocorrencias=0;
    i_seq=0;
    while (i_seq < arq2_size) {
      // Localiza a primeira cadeia e verifica os limites da linha.
      if (tamanhos_busca[0] > 0) {
        const char *inicio = memmem(arquivo2_mapeado + i_seq, arq2_size - i_seq,
                                    sequencia_busca[0], tamanhos_busca[0]);
        if (inicio == NULL)
          break;
        i_seq = inicio - arquivo2_mapeado;
        if (i_seq > 0 && inicio[-1] != '\n') {
          i_seq++;
          continue;
        }
      }
      if (!busca_linha(&i_seq, 0))
        continue;
      long fim = i_seq;
      long j = 1;
      while (j < linha && fim < arq2_size && busca_linha(&fim, j))
        j++;
      if (j == linha) {
        ocorrencias++;
        i_seq = fim;
      }
    }
    if ((size_t)arq2_size > sizeof pequeno)
      munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
    // Fecha os arquivos
    fclose(f1);
    fclose(f2);

    TIMER_STOP;
    printf("Tempo: %f \n", TIMER_ELAPSED);
    printf("=======================================\n");
    printf("Total de ocorrencias = %d\n",ocorrencias);
    printf("=======================================\n");
    return 0;
    
}
