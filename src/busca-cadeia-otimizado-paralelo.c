#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <sys/time.h>
#include <sys/mman.h>
#include <omp.h>
#include "mede_time.h"

#define SIZE 100
#define MAX_LINHAS_arquivo1 1000
#define NOME_ARQ_SIZE 50

char sequencia_busca[MAX_LINHAS_arquivo1][SIZE];
size_t tamanhos_busca[MAX_LINHAS_arquivo1];
const char *arquivo2_mapeado;
long arq2_size;

typedef struct {
  size_t inicio;
  size_t fim;
} Ocorrencia;

typedef struct {
  Ocorrencia *itens;
  size_t quantidade;
  size_t capacidade;
} ListaOcorrencias;

int busca_linha(size_t *i_seq, size_t i_linha_seq_busca)
{
  // Verifica se ja esta no final do arquivo
  if (*i_seq >= (size_t)arq2_size)
    return 0;

  const char *inicio = arquivo2_mapeado + *i_seq;
  size_t restantes = (size_t)arq2_size - *i_seq;
  const char *newline = memchr(inicio, '\n', restantes);
  size_t tamanho = newline != NULL ? (size_t)(newline - inicio) : restantes;

  // Avanca alem da linha
  *i_seq += tamanho;
  if(newline != NULL) // Contar o \n 
    *i_seq += 1;
  if (newline != NULL && tamanho > 0 && inicio[tamanho - 1] == '\r')
    tamanho--;

  // Verificar se a linha na memoria mapeada = linha no vetor
  return tamanho == tamanhos_busca[i_linha_seq_busca] &&
         memcmp(sequencia_busca[i_linha_seq_busca], inicio, tamanho) == 0;
}

int adiciona_ocorrencia(ListaOcorrencias *lista, size_t inicio, size_t fim)
{
  // Alocacao dinamica
  if (lista->quantidade == lista->capacidade) {
    size_t nova_capacidade = lista->capacidade == 0 ? 16 : lista->capacidade * 2;
    if (nova_capacidade < lista->capacidade ||
        nova_capacidade > SIZE_MAX / sizeof(*lista->itens))
      return -1;

    Ocorrencia *novos_itens = realloc(lista->itens,
                                      nova_capacidade * sizeof(*lista->itens));
    if (novos_itens == NULL)
      return -1;
    lista->itens = novos_itens;
    lista->capacidade = nova_capacidade;
  }

  lista->itens[lista->quantidade++] = (Ocorrencia){inicio, fim};
  return 0;
}

/* Verifica um padrao inteiro (arquivo1) a partir de inicio;
 * retorna o final da ocorrencia caso o padrao seja encontrado
 */
int corresponde_padrao(size_t inicio, size_t num_linhas_arq1,
                       size_t *fim_ocorrencia)
{
  size_t idx = inicio;
  for (size_t linha = 0; linha < num_linhas_arq1; linha++) {
    if (!busca_linha(&idx, linha))
      return 0;
  }
  *fim_ocorrencia = idx;
  return 1;
}

size_t proximo_inicio_de_linha(size_t inicio)
{
  if (inicio == 0 || inicio >= (size_t)arq2_size || arquivo2_mapeado[inicio - 1] == '\n')
    return inicio;

  const char *newline = memchr(arquivo2_mapeado + inicio, '\n',
                              (size_t)arq2_size - inicio);
  return newline == NULL ? (size_t)arq2_size :
         (size_t)(newline - arquivo2_mapeado) + 1;
}

size_t conta_sequencial(size_t num_linhas_arq1)
{
  size_t proxima_linha, fim_ocorrencia;
  size_t ocorrencias = 0;
  size_t idx = 0;
  while (idx < (size_t)arq2_size) {
    proxima_linha = idx;
    if (corresponde_padrao(idx, num_linhas_arq1, &fim_ocorrencia)) {
      ocorrencias++;
      idx = fim_ocorrencia;
      continue;
    }

    // Vai para a proxima linha 
    (void)busca_linha(&proxima_linha, 0);
    idx = proxima_linha;
  }
  return ocorrencias;
}

int conta_paralelo(size_t num_linhas_arq1, size_t *ocorrencias)
{
  if (arq2_size == 0)
    return 0;

  // Conta sequencial para arquivos pequenos
  if (arq2_size < 32 * 1024) {
    *ocorrencias = conta_sequencial(num_linhas_arq1);
    return 0;
  }

  int max_threads = omp_get_max_threads();
  size_t n_blocos = (size_t)max_threads;
  ListaOcorrencias *candidatas =
      calloc(n_blocos, sizeof(*candidatas));
  if (candidatas == NULL)
    return -1;

  int erro_alocacao = 0;
  #pragma omp parallel for shared(candidatas, erro_alocacao, num_linhas_arq1, arq2_size, max_threads)
  for (int bloco = 0; bloco < max_threads; bloco++) {
    // Divide arquivo entre os blocos
    size_t id = (size_t)bloco;
    size_t bytes_base = (size_t)arq2_size / n_blocos;
    size_t bytes_resto = (size_t)arq2_size % n_blocos;
    size_t inicio_faixa = bytes_base * id + (id < bytes_resto ? id : bytes_resto);
    size_t fim_faixa = inicio_faixa + bytes_base + (id < bytes_resto ? 1 : 0);
    
    // Inicia busca
    size_t inicio_candidato = proximo_inicio_de_linha(inicio_faixa);
    ListaOcorrencias *lista = &candidatas[bloco];

    while (inicio_candidato < fim_faixa && inicio_candidato < (size_t)arq2_size) {
      size_t proxima_linha = inicio_candidato;
      size_t fim_ocorrencia;
      int primeira_linha = busca_linha(&proxima_linha, 0);

      // Adiciona as ocorrencias do bloco na lista
      if (primeira_linha && corresponde_padrao(inicio_candidato, num_linhas_arq1,
                                               &fim_ocorrencia) &&
          adiciona_ocorrencia(lista, inicio_candidato, fim_ocorrencia) != 0) {
        #pragma omp atomic write
        // Trata falha na adicao de ocorrencia
        erro_alocacao = 1;
        break;
      }

      inicio_candidato = proxima_linha;
    }
  }

  if (erro_alocacao) {
    for (int i = 0; i < max_threads; i++)
      free(candidatas[i].itens);
    free(candidatas);
    return -1;
  }

  // Verifica candidatas pela linha inicial
  size_t sum_ocorrencias = 0;
  size_t proximo_inicio_aceitavel = 0;
  for (int i = 0; i < max_threads; i++) {
    ListaOcorrencias *lista = &candidatas[i];
    for (size_t j = 0; j < lista->quantidade; j++) {
      Ocorrencia candidata = lista->itens[j];
      //Desconsiderar overlaps
      if (candidata.inicio >= proximo_inicio_aceitavel) {
        sum_ocorrencias++;
        proximo_inicio_aceitavel = candidata.fim;
      }
    }
    free(lista->itens);
  }

  free(candidatas);
  *ocorrencias = sum_ocorrencias;
  return 0;
}

int main(int argc, char *argv[])
{
    char arq1[NOME_ARQ_SIZE];
    char arq2[NOME_ARQ_SIZE];
    size_t ocorrencias;
    size_t linha;
    TIMER_CLEAR;

    FILE *f1;
    FILE *f2;
    
    // Abrir o arquivo da sequencia de cadeias buscada 
    if (argc == 3) {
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
    if (fseek(f2, 0L, SEEK_END) != 0 || (arq2_size = ftell(f2)) < 0) {
      perror("Tamanho do arquivo2");
      fclose(f1);
      fclose(f2);
      return 1;
    }
    arquivo2_mapeado = NULL;
    if (arq2_size > 0) {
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
      if (arq2_size > 0)
        munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
      fclose(f1);
      fclose(f2);
      return 1;
    }

    ocorrencias=0;
    // Conta ocorrencias
    if (conta_paralelo(linha, &ocorrencias) != 0) {
      fprintf(stderr, "Nao foi possivel alocar memoria para as ocorrencias\n");
      if (arq2_size > 0)
        munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
      fclose(f1);
      fclose(f2);
      return 1;
    }

    if (arq2_size > 0)
      munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
    // Fecha os arquivos
    fclose(f1);
    fclose(f2);

    TIMER_STOP;
    printf("Tempo: %f \n", TIMER_ELAPSED);
    printf("=======================================\n");
    printf("Total de ocorrencias = %zu\n", ocorrencias);
    printf("=======================================\n");
    return 0;
}
