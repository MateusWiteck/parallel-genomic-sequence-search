#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <stdint.h>
#include <sys/time.h>
#include "mede_time.h"

#define SIZE 100 
#define MAX_LINHAS_arquivo1 1000
#define NOME_ARQ_SIZE   50
#define TAM_TABELA 2048
#define MASCARA (TAM_TABELA - 1)

typedef struct {
  uint64_t hash;
  int id;
} Slot;

Slot tabela_hash[TAM_TABELA];

FILE *f1;
FILE *f2;

const char *texto_por_id[MAX_LINHAS_arquivo1]; // id -> texto da linha
size_t     tamanho_por_id[MAX_LINHAS_arquivo1];  // id -> tamanho
int        n_ids = 0;
int        sequencia_ids[MAX_LINHAS_arquivo1]; // padrao buscado como sequencia de ids
int        falha[MAX_LINHAS_arquivo1];         // tabela de falhas
uint8_t    tamanho_existe[SIZE];               // filtro por tamanho

char       sequencia_busca[MAX_LINHAS_arquivo1][SIZE];
const char *arquivo2_mapeado;
long       arq2_size;

// funcao de hash FNV-1a
static inline uint64_t hash_linha(const char *s, size_t n) {
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= (unsigned char)s[i];
        h *= 1099511628211ULL;
    }
    return h;
}

void calcula_tabela_de_falha(int n_linhas)
{
  int i, k;

  falha[0] = 0;
  // printf("%d ", falha[0]);
  k = 0;
  for (i=1; i<n_linhas; i++)
  {
    while (k > 0 && sequencia_ids[i] != sequencia_ids[k])
      k = falha[k-1];
    if (sequencia_ids[i] == sequencia_ids[k])
      k++;
    falha[i] = k;
    // printf("%d ", falha[i]);
  }
}

void inicializa_tabela_hash() 
{
  int i;

  for (i=0; i<TAM_TABELA; i++)
    tabela_hash[i].id = -1;
}

int insere_linha(const char *s, size_t n) 
{
  uint64_t h;
  size_t i;
  int id;

  h = hash_linha(s, n);
  i = h & MASCARA;

  // slot ocupado
  while (tabela_hash[i].id != -1){
    id = tabela_hash[i].id;
    if (tabela_hash[i].hash == h){
      if (tamanho_por_id[id] == n && memcmp(texto_por_id[id], s, n) == 0)
        return id; // linha ja foi vista
    }
    // procura o proximo slot para ocupar
    i = (i+1) & MASCARA;
  }

  // slot vazio: linha nova
  id = n_ids; //proximo valor livre
  n_ids++;
  texto_por_id[id] = s;
  tamanho_por_id[id] = n;
  tabela_hash[i].hash = h;
  tabela_hash[i].id = id;
  tamanho_existe[n] = 1;
  return id;
}

int busca_id_linha(const char *s, size_t n)
{
  uint64_t h;
  size_t i;
  int id;

  if (n>=SIZE || !tamanho_existe[n]) return -1;

  h = hash_linha(s, n);
  i = h & MASCARA;

  // slot ocupado
  while (tabela_hash[i].id != -1){
    id = tabela_hash[i].id;
    if (tabela_hash[i].hash == h){
      if (tamanho_por_id[id] == n && memcmp(texto_por_id[id], s, n) == 0)
        return id; // linha esta no padrao buscado
    }
    // verifica com o proximo slot
    i = (i+1) & MASCARA;
  }
  // slot vazio: a linha nao esta no padrao buscado
  return -1;
}

int id_proxima_linha(long *i_seq)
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

  // Verificar se a linha na memoria mapeada esta na tabela hash
  return busca_id_linha(inicio, tamanho);
} 

int main(int argc, char *argv[])
{
    char arq1[NOME_ARQ_SIZE];
    char arq2[NOME_ARQ_SIZE];
    long ocorrencias;
    long i_seq;
    int id, j;
    long n_linhas_sequencia;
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

    inicializa_tabela_hash();

    // Leitura de uma linha de arq1
    n_linhas_sequencia=0;
    while (n_linhas_sequencia < MAX_LINHAS_arquivo1 &&
           fgets(sequencia_busca[n_linhas_sequencia], SIZE, f1) != NULL) {
      // Guarda o tamanho da linha
      size_t tamanho = strlen(sequencia_busca[n_linhas_sequencia]);

      //Desconsidera CRLF
      if (tamanho > 0 && sequencia_busca[n_linhas_sequencia][tamanho - 1] == '\n') {
        tamanho--;
        if (tamanho > 0 && sequencia_busca[n_linhas_sequencia][tamanho - 1] == '\r')
          tamanho--;
      }
      //guarda os tamanhos e a sequencia em ids
      sequencia_ids[n_linhas_sequencia] = insere_linha(sequencia_busca[n_linhas_sequencia], tamanho);
      // printf(" %d ", sequencia_ids[n_linhas_sequencia]);
      n_linhas_sequencia++;
    }
    if (n_linhas_sequencia == 0 || (n_linhas_sequencia == MAX_LINHAS_arquivo1 && fgetc(f1) != EOF)) {
      fprintf(stderr, "Padrao vazio ou acima do limite de linhas\n");
      if (arq2_size > 0)
        munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
      fclose(f1);
      fclose(f2);
      return 1;
    }
    
    // printf("\n n_ids: %d \n", n_ids);
    calcula_tabela_de_falha(n_linhas_sequencia);

    ocorrencias=0;
    i_seq=0;
    j=0;
    while(i_seq< arq2_size){
      id = id_proxima_linha(&i_seq);
      if (id == -1){ // essa linha nao esta na sequencia buscada
        j = 0;
        continue;
      }
      while (j>0 && id != sequencia_ids[j]) //consulta a tabela de falhas
        j = falha[j-1];
      if (id == sequencia_ids[j]) // encontrou a proxima linha da sequencia
        j++;
      if (j==n_linhas_sequencia){ //encontrou a sequencia completa
        ocorrencias++;
        j=0; //busca a proxima sequencia sem sobreposicao
      }
    }

    if (arq2_size > 0)
      munmap((void *)arquivo2_mapeado, (size_t)arq2_size);
    // Fecha os arquivos
    fclose(f1);
    fclose(f2);

    TIMER_STOP;
    printf("Tempo: %f \n", TIMER_ELAPSED);
    printf("=======================================\n");
    printf("Total de ocorrencias = %ld\n",ocorrencias);
    printf("=======================================\n");
    return 0;
    
}
