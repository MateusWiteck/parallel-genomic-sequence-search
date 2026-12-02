"""Gera o relatorio do projeto (DOCX e, com LibreOffice, PDF) respondendo aos itens do enunciado.

Os numeros das secoes de resultados saem dos arquivos gerados pelos scripts de benchmark:
  benchmarks/assignment-scaling.csv   (make benchmark-search)
  benchmarks/all_tests/results.csv    (make benchmark-all-tests)

Uso:
  python report/gerar_relatorio.py --maquina "descricao da maquina" [--saida report/relatorio.docx] [--sem-pdf]

Requer: pip install python-docx reportlab pypdfium2   (e LibreOffice para exportar o PDF)
"""
import argparse
import io
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import pypdfium2
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.graphics import renderPDF

import figuras as fg

AUTORES = ["Mariana Dutra", "Mateus Witeck", "Vinícius Viana"]  # ordem alfabetica
SERIF = "Times New Roman"
MONO = "Consolas"
VERDE = "DDF3E3"
LARGURA = Cm(16)  # largura util (A4 com margens 3 cm / 2 cm)


# ---------------------------------------------------------------- utilidades docx
def png_de(drawing, escala=3.0):
    pdf = renderPDF.drawToString(drawing)
    pagina = pypdfium2.PdfDocument(pdf)[0]
    img = pagina.render(scale=escala).to_pil()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def runs(par, texto, tamanho=None, cor=None):
    """Mini-marcacao: **negrito**, *italico*, `codigo` (codigo pode ficar dentro de negrito/italico)."""
    negrito = italico = codigo = False
    for parte in re.split(r"(\*\*|`|\*)", texto):
        if parte == "`":
            codigo = not codigo; continue
        if not codigo and parte == "**":
            negrito = not negrito; continue
        if not codigo and parte == "*":
            italico = not italico; continue
        if not parte:
            continue
        r = par.add_run(parte)
        r.bold, r.italic = negrito or None, italico or None
        if codigo:
            r.font.name = MONO
            r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
            r.font.size = Pt((tamanho or 12) - 1.5)
        elif tamanho:
            r.font.size = Pt(tamanho)
        if cor:
            r.font.color.rgb = RGBColor.from_string(cor)


class Relatorio:
    def __init__(self):
        self.doc = Document()
        self.n_fig = 0
        self.n_tab = 0
        self.titulos = []
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21)
        sec.top_margin, sec.left_margin, sec.bottom_margin, sec.right_margin = Cm(3), Cm(3), Cm(2), Cm(2)
        st = self.doc.styles["Normal"]
        st.font.name = SERIF
        st.font.size = Pt(12)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), SERIF)
        pf = st.paragraph_format
        pf.space_after = Pt(6)
        pf.line_spacing = 1.25
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for nome, tam, antes in (("Heading 1", 13, 18), ("Heading 2", 12, 12)):
            h = self.doc.styles[nome]
            h.font.name = SERIF
            h.font.size = Pt(tam)
            h.font.bold = True
            h.font.italic = False
            h.font.color.rgb = RGBColor(0, 0, 0)
            rf = h.element.rPr.rFonts
            for att in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if rf.get(qn(att)) is not None:
                    del rf.attrib[qn(att)]
            rf.set(qn("w:eastAsia"), SERIF)
            h.element.rPr.rFonts.set(qn("w:ascii"), SERIF)
            h.element.rPr.rFonts.set(qn("w:hAnsi"), SERIF)
            h.paragraph_format.space_before = Pt(antes)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
            h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        lb = self.doc.styles["List Bullet"]
        lb.font.name = SERIF
        lb.font.size = Pt(12)
        lb.paragraph_format.space_after = Pt(3)
        lb.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        self._rodape()

    def _rodape(self):
        p = self.doc.sections[0].footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run()
        for tipo, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if tipo:
                e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tipo)
            else:
                e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
            r._element.append(e)
        r.font.size = Pt(10)

    # ---- blocos de texto
    def p(self, texto, alin=None, tam=None, cor=None, antes=None, depois=None, recuo=None):
        par = self.doc.add_paragraph()
        runs(par, texto, tam, cor)
        if alin is not None:
            par.alignment = alin
        if antes is not None:
            par.paragraph_format.space_before = Pt(antes)
        if depois is not None:
            par.paragraph_format.space_after = Pt(depois)
        if recuo is not None:
            par.paragraph_format.left_indent = Cm(recuo)
        return par

    def h1(self, t):
        self.titulos.append((1, t))
        self.doc.add_heading(t, level=1)

    def h2(self, t):
        self.titulos.append((2, t))
        self.doc.add_heading(t, level=2)

    def sumario(self, entradas):
        """entradas: lista de (nivel, titulo, pagina)."""
        cab = self.p("Sumário", alin=WD_ALIGN_PARAGRAPH.CENTER, tam=13, depois=14)
        cab.runs[0].bold = True
        for nivel, titulo, pagina in entradas:
            par = self.doc.add_paragraph()
            pf = par.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.space_after = Pt(3 if nivel == 2 else 4)
            pf.space_before = Pt(0 if nivel == 2 else 6)
            pf.left_indent = Cm(0 if nivel == 1 else 0.7)
            pf.tab_stops.add_tab_stop(LARGURA, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            r = par.add_run(f"{titulo}	{pagina}")
            r.bold = nivel == 1 or None

    def item(self, texto):
        par = self.doc.add_paragraph(style="List Bullet")
        runs(par, texto)

    def quebra(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---- figuras e tabelas
    def codigo(self, caminho, inicio, fim, legenda, incluir_fim=True):
        """Listagem em tabela 1x1 com fundo escuro e cores do VS Code."""
        self.n_cod = getattr(self, "n_cod", 0) + 1
        primeira, linhas = trecho(caminho, inicio, fim, incluir_fim)
        cap = self.p(f"**Listagem {self.n_cod}** – {legenda} (`{caminho}`, linhas {primeira}–{primeira + len(linhas) - 1}).",
                     alin=WD_ALIGN_PARAGRAPH.CENTER, tam=10, depois=3)
        cap.paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        t.columns[0].width = LARGURA
        tb = OxmlElement("w:tblBorders")
        for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{lado}"); e.set(qn("w:val"), "nil"); tb.append(e)
        t._tbl.tblPr.append(tb)
        c = t.cell(0, 0)
        c.width = LARGURA
        sombrear(c, VS_FUNDO)
        bordas(c)
        mar = OxmlElement("w:tcMar")
        for lado, v in (("top", 90), ("left", 140), ("bottom", 90), ("right", 140)):
            e = OxmlElement(f"w:{lado}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
        c._element.get_or_add_tcPr().append(mar)
        ordena_tcpr(c)
        trPr = t.rows[0]._tr.get_or_add_trPr(); trPr.append(OxmlElement("w:cantSplit"))
        larg_num = len(str(primeira + len(linhas)))
        for k, linha in enumerate(linhas):
            par = c.paragraphs[0] if k == 0 else c.add_paragraph()
            pf = par.paragraph_format
            pf.space_before = pf.space_after = Pt(0)
            pf.line_spacing = 1.0
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pecas = [(str(primeira + k).rjust(larg_num) + "  ", VS["linha"])] + colore_c(linha)
            for txt, cor in pecas:
                r = par.add_run(txt)
                r.font.name = MONO
                r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
                r.font.size = Pt(8.5)
                r.font.color.rgb = RGBColor.from_string(cor)
        self.p("", depois=4)

    def figura(self, drawing, legenda, largura=None):
        self.n_fig += 1
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.paragraph_format.space_after = Pt(2)
        par.add_run().add_picture(png_de(drawing), width=largura or LARGURA)
        self.p(f"**Figura {self.n_fig}** – {legenda}", alin=WD_ALIGN_PARAGRAPH.CENTER, tam=10, depois=10)
        return self.n_fig

    def tabela(self, dados, larguras_cm, legenda, fonte=None, tam=9.5, verdes=(), alinhar_dir=0, linha_total=None):
        self.n_tab += 1
        cap = self.p(f"**Tabela {self.n_tab}** – {legenda}", alin=WD_ALIGN_PARAGRAPH.CENTER, tam=10, depois=3)
        cap.paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=len(dados), cols=len(dados[0]))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        layout = OxmlElement("w:tblLayout"); layout.set(qn("w:type"), "fixed")
        t._tbl.tblPr.append(layout)
        tb = OxmlElement("w:tblBorders")
        for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{lado}"); e.set(qn("w:val"), "nil"); tb.append(e)
        t._tbl.tblPr.append(tb)
        tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(int(sum(larguras_cm) / 2.54 * 1440))); tw.set(qn("w:type"), "dxa")
        for velho in t._tbl.tblPr.findall(qn("w:tblW")):
            t._tbl.tblPr.remove(velho)
        t._tbl.tblPr.append(tw)
        for j, w in enumerate(larguras_cm):
            t.columns[j].width = Cm(w)
        for i, row in enumerate(t.rows):
            trPr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for i, linha in enumerate(dados):
            for j, valor in enumerate(linha):
                c = t.cell(i, j)
                c.width = Cm(larguras_cm[j])
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                par = c.paragraphs[0]
                par.paragraph_format.space_after = Pt(1)
                par.paragraph_format.space_before = Pt(1)
                par.paragraph_format.line_spacing = 1.0
                par.paragraph_format.keep_with_next = i < len(dados) - 1
                par.alignment = WD_ALIGN_PARAGRAPH.RIGHT if (alinhar_dir and j >= alinhar_dir) else WD_ALIGN_PARAGRAPH.LEFT
                runs(par, f"**{valor}**" if i == 0 and valor else str(valor), tamanho=tam)
                if (i, j) in verdes:
                    sombrear(c, VERDE)
                bordas(c, topo=(i == 0 and "12") or (linha_total is not None and i == linha_total and "6"),
                       base=(i == 0 and "6") or (i == len(dados) - 1 and "12"))
                ordena_tcpr(c)
        if fonte:
            self.p(fonte, tam=9, cor="5B6472", antes=3, depois=10)
        else:
            self.p("", depois=4)
        return self.n_tab


ORDEM_TCPR = ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar",
              "textDirection", "tcFitText", "vAlign", "hideMark"]


def ordena_tcpr(celula):
    tcPr = celula._element.get_or_add_tcPr()
    filhos = list(tcPr)
    for f in filhos:
        tcPr.remove(f)
    pos = lambda e: ORDEM_TCPR.index(e.tag.split("}")[1]) if e.tag.split("}")[1] in ORDEM_TCPR else 99
    for f in sorted(filhos, key=pos):
        tcPr.append(f)


# cores do tema padrao do VS Code (Dark Modern) para C
VS_FUNDO = "1F1F1F"
VS = dict(texto="CCCCCC", controle="C586C0", palavra="569CD6", tipo="4EC9B0", funcao="DCDCAA", variavel="9CDCFE",
          string="CE9178", numero="B5CEA8", comentario="6A9955", operador="D4D4D4", linha="6E7681")
CONTROLE = {"if", "else", "while", "for", "do", "return", "break", "continue", "switch", "case", "goto"}
TIPOS = {"size_t", "Ocorrencia", "ListaOcorrencias", "FILE", "uint64_t", "int64_t"}


def colore_c(linha):
    """Divide uma linha de C em (texto, cor) seguindo as cores do VS Code."""
    from pygments.lexers import CLexer
    from pygments.token import Token
    toks = [(tt, v.rstrip("\n")) for tt, v in CLexer().get_tokens(linha) if v.rstrip("\n")]
    saida = []
    for i, (tt, v) in enumerate(toks):
        prox = next((w for _, w in toks[i + 1:] if w.strip()), "")
        if tt in Token.Comment.Preproc or tt in Token.Comment.PreprocFile:
            cor = VS["controle"] if v.strip().startswith("#") else VS["palavra"]
        elif tt in Token.Comment:
            cor = VS["comentario"]
        elif tt in Token.Literal.String:
            cor = VS["string"]
        elif tt in Token.Literal.Number:
            cor = VS["numero"]
        elif tt in Token.Keyword:
            cor = VS["controle"] if v in CONTROLE else (VS["tipo"] if v in TIPOS else VS["palavra"])
        elif tt in Token.Name:
            cor = VS["tipo"] if v in TIPOS else (VS["funcao"] if prox == "(" else VS["variavel"])
        elif tt in Token.Operator or tt in Token.Punctuation:
            cor = VS["operador"]
        else:
            cor = VS["texto"]
        saida.append((v, cor))
    return saida


def trecho(caminho, inicio, fim, incluir_fim=True):
    """Linhas de `caminho` da que contem `inicio` ate a primeira seguinte que contem `fim`. Devolve (n_primeira, linhas)."""
    linhas = (fg.ROOT / caminho).read_text(encoding="utf-8").replace("\r\n", "\n").expandtabs(4).split("\n")
    a = next(i for i, l in enumerate(linhas) if inicio in l)
    b = next(i for i in range(a + 1, len(linhas)) if fim in linhas[i])
    sel = linhas[a:b + 1 if incluir_fim else b]
    while sel and not sel[-1].strip():
        sel.pop()
    recuo = min(len(l) - len(l.lstrip()) for l in sel if l.strip())
    return a + 1, [l[recuo:] for l in sel]


def sombrear(celula, cor):
    tcPr = celula._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), cor)
    tcPr.append(shd)


def bordas(celula, topo=None, base=None):
    tcPr = celula._element.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for lado, esp in (("top", topo), ("left", None), ("bottom", base), ("right", None)):
        e = OxmlElement(f"w:{lado}")
        if esp:
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), esp); e.set(qn("w:color"), "000000")
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    tcPr.append(b)


def n(v, casas=3):
    return f"{v:.{casas}f}".replace(".", ",")


def milhar(v):
    return f"{v:,}".replace(",", ".")


# ---------------------------------------------------------------- conteudo
def monta(maquina, sumario=None):
    est, ocorr = fg.le_escala()
    fixt, esperado = fg.le_fixtures()
    t = lambda g, p, th: est.get((g, p, th))
    ms = lambda k: f"{n(est[k][0], 4)} ± {n(est[k][1], 4)}" if k in est else "—"
    ref = t("size-200000x", "reference", 1)
    pp4 = t("size-200000x", "parallel", 4)
    s200 = t("size-200000x", "sequential-optimized", 1)
    h200 = t("size-200000x", "sequential-hash", 1)
    o4 = t("size-200000x", "parallel-optimized", 4)
    p1, p8 = t("threads-200000x", "parallel", 1), t("threads-200000x", "parallel", 8)
    o1, o8 = t("threads-200000x", "parallel-optimized", 1), t("threads-200000x", "parallel-optimized", 8)

    R = Relatorio()
    C = WD_ALIGN_PARAGRAPH.CENTER

    # ---- cabecalho
    R.p("Busca de sequências genômicas: otimização sequencial e paralelização com OpenMP",
        alin=C, tam=16, antes=0, depois=10).runs[0].bold = True
    R.p(", ".join(AUTORES), alin=C, tam=12, depois=2)
    R.p("PCS3868 – Sistemas de Computação de Alto Desempenho · Escola Politécnica da Universidade de São Paulo",
        alin=C, tam=10, cor="5B6472", depois=2)
    R.p(f"{date.today():%d/%m/%Y}", alin=C, tam=10, cor="5B6472", depois=14)

    resumo = ("**Resumo.** Este relatório descreve três implementações para contar, sem sobreposição, as ocorrências de uma "
              "sequência de linhas (arquivo1) em um arquivo de sequências genômicas (arquivo2): a paralelização do programa fornecido, "
              "uma nova versão sequencial e a paralelização dessa nova versão, todas em C com OpenMP. A nova versão sequencial substitui "
              "a leitura linha a linha por mapeamento do arquivo em memória e localiza candidatos com busca vetorizada de substrings")
    if ref and s200 and o4:
        resumo += (f". Na maior entrada (200.000 × arquivo2-0), a versão sequencial otimizada foi {n(ref[0] / s200[0], 1)} vezes mais "
                   f"rápida que o programa fornecido e a versão paralela otimizada, com 4 threads, {n(ref[0] / o4[0], 1)} vezes")
        if pp4:
            resumo += f", enquanto a paralelização direta do programa fornecido obteve {n(ref[0] / pp4[0], 2)} vezes"
    resumo += (". Os resultados mostram que o custo dominante do programa original é a entrada e saída por linha, e que a "
               "paralelização só é efetiva quando o percurso do arquivo está dentro da região paralela.")
    R.p(resumo, tam=11, recuo=0.8)
    R.p("**Palavras-chave:** busca de padrões; OpenMP; mmap; paralelismo de dados; lei de Amdahl.", tam=11, recuo=0.8, depois=12)
    R.quebra()
    R.sumario(sumario or [])
    R.quebra()

    # ---- 1 introducao
    R.h1("Introdução")
    R.p("O problema consiste em contar quantas vezes uma sequência de *k* linhas, armazenada no arquivo1, aparece de forma contígua "
        "no arquivo2, em que cada linha é uma cadeia de bases nitrogenadas. Ocorrências sobrepostas não são contadas: após uma "
        "ocorrência, a busca prossegue a partir da linha seguinte ao seu término. O programa de referência (`busca-cadeia.c`) define "
        "o resultado correto, e todas as versões aqui descritas reproduzem a sua contagem.")
    R.p("Cada seção numerada responde à questão de mesmo número do enunciado: a Seção 1, a paralelização do programa fornecido; "
        "a Seção 2, a nova versão sequencial; a Seção 3, a paralelização dessa versão; a Seção 4, as tabelas e os gráficos de tempo "
        "(questões 4a e 4b); e a Seção 5, a análise do desempenho. As soluções implementadas e testadas que não foram adotadas "
        "estão no Apêndice A.")
    R.p("Nos diagramas de fluxo deste relatório, a cor de cada bloco indica a natureza da etapa, conforme a legenda abaixo; "
        "os números ao lado dos blocos são citados no texto.")
    par = R.doc.add_paragraph(); par.alignment = C
    par.add_run().add_picture(png_de(fg.legenda_cores()), width=Cm(13))

    # ---- 2 item 1
    R.h1("1 Questão 1 – Paralelização do programa fornecido")
    R.h2("1.1 Programa de referência")
    R.p("O programa fornecido lê o arquivo2 linha a linha com `fgets`. A cada posição, tenta casar as *k* linhas do padrão; se a "
        "tentativa falha após ter casado ao menos uma linha, retorna com `fseek` à segunda linha da tentativa. O laço depende da "
        "posição corrente do arquivo e, portanto, não pode ser dividido entre threads na forma original. A estratégia adotada "
        "torna cada tentativa independente das demais.")
    R.h2("1.2 Estratégia e implementação")
    R.figura(fg.fluxo([
        dict(kind="io", n=1, title="Abrir arquivos e ler arquivo1", lines=["padrão em memória, sem \\r\\n (até 1000 linhas)"]),
        dict(kind="io", n=2, title="fread de arquivo2 inteiro", lines=["um único buffer do tamanho do arquivo"]),
        dict(kind="seq", n=3, title="Indexar linhas (2 passadas)", lines=["conta '\\n'; troca '\\n' por '\\0' e guarda o início de cada linha"]),
        dict(par=True, n=4, title="Testar cada posição inicial", tag="#pragma omp parallel for", h=122,
             lanes=[("Thread 0", ["posições 0 … N/4−1", "strcmp das k linhas", "→ matches[i]"]),
                    ("Thread 1", ["N/4 … N/2−1", "strcmp das k linhas", "→ matches[i]"]),
                    ("Thread 2", ["N/2 … 3N/4−1", "strcmp das k linhas", "→ matches[i]"]),
                    ("Thread 3", ["3N/4 … N−1", "strcmp das k linhas", "→ matches[i]"])]),
        dict(kind="seq", n=5, title="Contagem sem sobreposição", lines=["matches[i] = 1 → conta e salta k linhas; senão i++"]),
        dict(kind="seq", n=6, title="Liberar memória e imprimir"),
    ], gap=12, bh=36), "Fluxo da paralelização do programa fornecido. Apenas o bloco 4 é paralelo; N é o número de posições iniciais.",
        largura=Cm(14.5))
    R.p("**Leitura e indexação (blocos 1–3).** O arquivo2 é lido integralmente para a memória e cada linha passa a ser uma cadeia "
        "C apontada por `linhas_arquivo2[i]`. Com isso, uma tentativa pode começar em qualquer linha sem depender da anterior, e o "
        "`fseek` é eliminado.")
    R.p("**Região paralela (bloco 4).** Cada iteração do `#pragma omp parallel for` verifica se o padrão começa na linha *i* e "
        "registra o resultado em `matches[i]`. Não há condição de corrida: texto e padrão são apenas lidos, e cada iteração escreve "
        "em uma posição exclusiva do vetor. O escalonamento estático atribui a cada thread um intervalo contíguo de linhas.")
    R.p("**Contagem sem sobreposição (bloco 5).** O vetor `matches` contém todas as ocorrências, inclusive as sobrepostas. A regra "
        "do enunciado é aplicada em seguida por uma varredura sequencial que, ao encontrar uma ocorrência, avança *k* posições. "
        "Essa etapa tem dependência entre iterações e por isso permanece sequencial.")
    R.h2("1.3 Fronteiras entre threads")
    R.p("A divisão do trabalho é feita por índice de linha, e não por bytes, e cada iteração lê as *k* linhas de que precisa, ainda "
        "que pertençam ao intervalo de outra thread. Assim, nenhuma linha é cortada e nenhuma ocorrência que atravesse a fronteira "
        "é perdida, o que atende aos testes adicionais 1 e 2 (Seção 4.3). A implementação usa apenas `#pragma omp parallel for` "
        "com escalonamento padrão, disponível desde o OpenMP 2.0.")

    # ---- 3 item 2
    R.h1("2 Questão 2 – Nova versão sequencial")
    R.h2("2.1 Proposta e justificativa")
    R.p("No programa fornecido, a maior parte do tempo é consumida pela camada de entrada e saída: uma chamada a `fgets` por linha "
        "e um `fseek`, que descarta o buffer da biblioteca padrão, a cada tentativa que falha no meio. As comparações de cadeias são "
        "baratas em relação a esse custo. A nova versão mantém o critério de contagem e atua em quatro pontos:")
    R.item("**Acesso ao arquivo2 por `mmap`.** O arquivo é mapeado no espaço de endereçamento do processo, sem cópia para um buffer "
           "e sem uma chamada de biblioteca por linha; retornar a uma linha anterior torna-se uma atribuição de índice.")
    R.item("**Salto aos candidatos com `memmem`.** Em vez de examinar todas as linhas, a busca localiza a próxima ocorrência da "
           "primeira linha do padrão. A implementação da glibc percorre vários bytes por instrução, de modo que regiões sem "
           "candidatos são atravessadas sem tratamento individual de linhas.")
    R.item("**Comparação de tamanho antes do conteúdo.** O tamanho de cada linha do padrão, já sem `\\r\\n`, é calculado uma única "
           "vez; uma linha do texto só é comparada com `memcmp` quando tem o mesmo tamanho.")
    R.item("**Arquivos pequenos (até 32 KB)** são lidos com `fread` para um buffer local, evitando o custo fixo do mapeamento.")
    R.p("Essas escolhas também favorecem a hierarquia de memória. O arquivo é percorrido uma única vez, de forma sequencial, o que "
        "permite ao processador antecipar as próximas linhas de cache (*prefetch*) e ao sistema operacional aproveitar o cache de "
        "páginas. Por não haver cópia para um buffer, cada byte do arquivo atravessa a hierarquia de memória uma só vez, ao passo que "
        "a solução do item 1 copia o arquivo inteiro e ainda cria um vetor de ponteiros proporcional ao número de linhas. Por fim, o "
        "padrão (no máximo 1.000 linhas) e os seus tamanhos ocupam poucos kilobytes e permanecem nos níveis mais rápidos de cache "
        "durante toda a busca.")
    R.h2("2.2 Implementação")
    R.figura(fg.fluxo([
        dict(kind="io", n=1, title="Abrir arquivos; tamanho com fstat", lines=["≤ 32 KB → fread;  maior → mmap (PROT_READ, MAP_PRIVATE)"]),
        dict(kind="io", n=2, title="Ler arquivo1 e guardar o tamanho de cada linha", lines=["tamanhos_busca[] já sem \\r\\n"]),
        dict(kind="seq", n=3, title="memmem: próxima ocorrência da 1ª linha do padrão", lines=["não achou → fim;  não está no início de uma linha → avança 1 byte"]),
        dict(kind="seq", n=4, title="Conferir a 1ª linha e as k−1 seguintes", lines=["memchr acha o fim da linha; compara tamanho e depois memcmp"]),
        dict(kind="seq", n=5, title="Decisão", lines=["todas casaram → ocorrencias++ e continua após a ocorrência", "falhou → continua a partir da linha seguinte ao candidato"]),
        dict(kind="seq", n=6, title="munmap e imprimir"),
    ], side=[(4, 2, "próximo candidato")]), "Fluxo da nova versão sequencial.", largura=Cm(14.5))
    R.h2("2.3 Preservação do resultado")
    R.p("Toda ocorrência começa obrigatoriamente por uma linha igual à primeira linha do padrão. A função `memmem` retorna a "
        "primeira posição em que esse texto aparece; o teste do caractere anterior garante que se trata de um início de linha, e a "
        "comparação de tamanho garante que a linha inteira é igual, e não apenas um prefixo. Quando a tentativa falha, a busca "
        "recomeça na linha seguinte ao candidato, exatamente onde o programa fornecido recomeçaria após o `fseek`; quando é bem-"
        "sucedida, recomeça após o fim da ocorrência, o que impede a sobreposição.")
    R.codigo("src/busca-cadeia-otimizado.c", "while (i_seq < arq2_size) {", "if ((size_t)arq2_size > sizeof pequeno)",
             "Laço principal da nova versão sequencial", incluir_fim=False)

    # ---- 4 item 3
    R.h1("3 Questão 3 – Paralelização da nova versão sequencial")
    R.h2("3.1 Estratégia")
    R.p("A versão sequencial percorre o texto da esquerda para a direita e decide onde continuar com base no que acabou de "
        "encontrar, o que impede a divisão direta do laço. A solução separa as duas tarefas: a **localização** das ocorrências é "
        "feita em paralelo, cada thread em uma parte do arquivo; o **descarte das sobrepostas** é feito depois, sequencialmente, "
        "sobre a lista de ocorrências encontradas, que é muito menor que o arquivo.")
    R.h2("3.2 Implementação")
    R.figura(fg.fluxo([
        dict(kind="io", n=1, title="Abrir arquivos, mmap de arquivo2, ler arquivo1", lines=["igual à versão sequencial (tamanhos_busca[])"]),
        dict(kind="seq", n=2, title="Arquivo pequeno (< 32 KB)?", lines=["sim → busca sequencial (não vale criar threads)"]),
        dict(par=True, n=3, title="Um bloco de bytes por thread", tag="#pragma omp parallel for", h=130,
             lanes=[("Bloco 0", ["alinha início à linha", "testa cada linha que", "começa no bloco", "→ lista (início, fim)"]),
                    ("Bloco 1", ["alinha início à linha", "pode ler além do", "fim do bloco", "→ lista (início, fim)"]),
                    ("Bloco 2", ["alinha início à linha", "testa cada linha que", "começa no bloco", "→ lista (início, fim)"]),
                    ("Bloco 3", ["alinha início à linha", "pode ler além do", "fim do bloco", "→ lista (início, fim)"])]),
        dict(kind="seq", n=4, title="Fusão sequencial das listas, em ordem", lines=["início ≥ fim da última aceita → conta;  senão descarta (sobreposta)"]),
        dict(kind="seq", n=5, title="munmap e imprimir"),
    ], gap=12, bh=38), "Fluxo da paralelização da nova versão. O bloco 3 concentra quase todo o trabalho e é paralelo.", largura=Cm(14.5))
    R.p("**Divisão (bloco 3).** O arquivo mapeado é dividido em partes de mesmo tamanho em bytes, uma por thread. Como o corte pode "
        "cair no meio de uma linha, cada thread avança o seu início até o primeiro início de linha (`proximo_inicio_de_linha`). "
        "Cada thread testa todas as linhas que começam no seu bloco e, ao encontrar uma ocorrência, registra o seu início e o seu fim "
        "em uma lista própria (`adiciona_ocorrencia`), um vetor que dobra de capacidade quando cheio. Como nenhuma estrutura escrita "
        "é compartilhada, não há necessidade de sincronização.")
    R.codigo("src/busca-cadeia-otimizado-paralelo.c", "#pragma omp parallel for", "if (erro_alocacao) {",
             "Divisão em blocos e busca de cada thread", incluir_fim=False)
    R.p("A região paralela usa `#pragma omp parallel for` sobre os blocos, com uma iteração por thread, e "
        "`#pragma omp atomic write` para sinalizar falha de alocação. A diretiva `atomic write` exige OpenMP 3.1 (GCC 4.7 ou "
        "posterior); é o único recurso posterior ao OpenMP 2.0 usado no projeto e deve ser conferido na máquina remota.")
    R.p("**Fusão (bloco 4).** Cada thread registra todas as ocorrências que começam no seu bloco, inclusive as sobrepostas, pois só "
        "poderia decidir quais descartar conhecendo o que a precede. A fusão percorre as listas na ordem dos blocos e aplica a mesma "
        "regra gulosa da versão sequencial. O trabalho sequencial passa a ser proporcional ao número de ocorrências, e não ao "
        "tamanho do arquivo.")
    R.codigo("src/busca-cadeia-otimizado-paralelo.c", "// Verifica candidatas pela linha inicial", "free(candidatas);",
             "Fusão sequencial das listas de ocorrências")
    R.h2("3.3 Fronteiras entre blocos")
    R.p("O ajuste do início de cada bloco é feito pela função da Listagem 4: se o byte anterior não é uma quebra de linha, o bloco "
        "começa logo após a próxima quebra.")
    R.codigo("src/busca-cadeia-otimizado-paralelo.c", "size_t proximo_inicio_de_linha", "}",
             "Alinhamento do início de um bloco ao início de uma linha")
    R.figura(fg.figura_fronteiras(), "Tratamento das duas situações dos testes adicionais na fronteira entre blocos.")
    R.item("**Teste adicional 1** (resultado esperado: 15). O corte cai no meio da linha 96, cujo final coincide com a primeira linha "
           "do padrão. Como o bloco seguinte só começa na linha 97 e a thread 0 compara a linha 96 inteira, esse trecho nunca é "
           "tratado como uma linha.")
    R.item("**Teste adicional 2** (resultado esperado: 23). A ocorrência começa no fim de um bloco e termina no início do seguinte. "
           "A thread que contém a linha inicial continua a leitura além do seu bloco até completar o padrão; assim, as ocorrências "
           "que atravessam fronteiras são contadas.")

    # ---- 5 testes
    R.quebra()
    R.h1("4 Questão 4 – Tempos de execução: tabelas e gráficos")
    R.h2("4.1 Metodologia experimental")
    R.p(f"**Ambiente.** {maquina}")
    R.p("**Compilação e execução.** Todas as versões foram compiladas com `gcc -O3 -Wall -Wextra`, acrescido de `-fopenmp` nas "
        "versões paralelas. O número de threads foi fixado por `OMP_NUM_THREADS`, com `OMP_DYNAMIC=FALSE`. As versões paralelas "
        "usam 4 threads, exceto nos experimentos de variação do número de threads.")
    R.p("**Entradas.** O padrão é o arquivo1 fornecido (três linhas). O arquivo2 é o arquivo2-0 (64 linhas) replicado 1, 1.000, "
        "100.000 e 200.000 vezes; a maior entrada tem cerca de 940 MB.")
    R.p("**Medição.** Cada configuração foi executada 10 vezes. O tempo é o do processo completo, medido externamente pelo script "
        "de benchmark, e inclui a leitura dos arquivos. São reportados a média e o desvio padrão amostral. Antes das medições, o "
        "script verifica que todas as versões produzem a mesma contagem que o programa fornecido.")
    R.p("Os dados vêm de `benchmarks/assignment-scaling.csv` (`make benchmark-search`) e `benchmarks/all_tests/results.csv` "
        "(`make benchmark-all-tests`), e este relatório é gerado por `report/gerar_relatorio.py`.", tam=11)

    R.h2("4.2 Comparação das soluções por etapa")
    R.p(f"A Tabela {R.n_tab + 1} resume como cada solução executa cada etapa, indica em verde as etapas paralelas e apresenta o tempo obtido na "
        "maior entrada.")
    dados = [
        ["Etapa", "Fornecida", "Item 1", "Item 2", "Item 3"],
        ["Acesso ao arquivo2", "`fgets` por linha", "`fread` do arquivo inteiro", "`mmap` (`fread` se ≤ 32 KB)", "`mmap`"],
        ["Preparação", "—", "índice de linhas (2 passadas)", "tamanhos das linhas do padrão", "tamanhos das linhas do padrão"],
        ["Busca", "ingênua, com `fseek`", "paralela: `strcmp` por posição", "`memmem` e `memcmp`", "paralela: um bloco por thread"],
        ["Sobreposição", "na própria busca", "varredura de `matches`", "na própria busca", "fusão das listas"],
    ]
    tempos, speed = ["Tempo, 200.000× (s)"], ["Speedup"]
    for prog, th in (("reference", 1), ("parallel", 4), ("sequential-optimized", 1), ("parallel-optimized", 4)):
        v = t("size-200000x", prog, th)
        tempos.append(n(v[0]) if v else "—")
        speed.append(f"{n(ref[0] / v[0], 2)}×" if v and ref else "—")
    dados += [tempos, speed]
    R.tabela(dados, [3.2, 3.0, 3.3, 3.2, 3.3], "Funcionamento de cada solução por etapa e resultado na entrada 200.000×.",
             fonte="Item 1 e item 3 com 4 threads. Speedup em relação ao programa fornecido. Células em verde: etapas paralelas.",
             tam=9, verdes={(3, 2), (3, 4)}, linha_total=5)

    R.h2("4.3 Corretude")
    pares = sorted(esperado) or ["arquivo1 / arquivo2-0", "arquivo1-t1 / arquivo2-t1", "arquivo1-t2 / arquivo2-t2"]
    dados = [["Par de arquivos", "Esperado", "Item 1", "Item 2", "Item 3"]]
    for par_ in pares:
        linha = [par_, str(esperado.get(par_, "—"))]
        for k in ("parallel", "sequential-optimized", "parallel-optimized"):
            r = fixt.get((par_, k))
            linha.append("—" if r is None else ("correto" if r["ok"] else "**incorreto**"))
        dados.append(linha)
    R.tabela(dados, [6.1, 2.1, 2.6, 2.6, 2.6], "Resultado de cada versão nos pares de teste de `test/` (versões paralelas com 4 threads).",
             fonte="“—”: versão não executada neste conjunto. Nas entradas ampliadas, todas as versões produziram a mesma contagem que o "
                   "programa fornecido.")

    R.h2("4.4 Questão 4a – Variação do tamanho do arquivo2 (4 threads)")
    dados = [["Versão", "Threads"] + [f"{milhar(s)}×" for s in fg.TAMANHOS]]
    principais = [x for x in fg.PROGRAMAS if x[0] != "sequential-hash"]
    for k, nome, item, _ in principais:
        th = 4 if k.startswith("parallel") else 1
        dados.append([nome + (f" ({item.lower()})" if item != "—" else ""), str(th)] + [ms((f"size-{s}x", k, th)) for s in fg.TAMANHOS])
    dados.append(["Ocorrências", ""] + [milhar(ocorr[(f"size-{s}x", "reference", 1)]) if (f"size-{s}x", "reference", 1) in ocorr else "—"
                                        for s in fg.TAMANHOS])
    R.tabela(dados, [4.1, 1.7, 2.55, 2.55, 2.55, 2.55], "Tempo de execução (s) em função do tamanho do arquivo2: média ± desvio padrão de 10 execuções.",
             tam=8.5, alinhar_dir=1, linha_total=len(dados) - 1)
    series = []
    for k, *_ in principais:
        th = 4 if k.startswith("parallel") else 1
        series.append((k, [(i, est[(f"size-{s}x", k, th)][0]) for i, s in enumerate(fg.TAMANHOS) if (f"size-{s}x", k, th) in est]))
    R.figura(fg.grafico_linhas(series, fg.TAMANHOS, "tamanho do arquivo2 (vezes arquivo2-0)", "tempo (s), escala logarítmica",
                               fmt_x=lambda s: f"{milhar(s)}×"),
             "Tempo médio em função do tamanho do arquivo2, em escala logarítmica. Versões paralelas com 4 threads.")

    R.h2("4.5 Questão 4b – Variação do número de threads (entrada 200.000×)")
    dados = [["Versão (entrada 200.000×)"] + [f"{x} thread{'s' if x > 1 else ''}" for x in fg.THREADS]]
    for k in ("parallel", "parallel-optimized"):
        dados.append([fg.NOME[k] + ": tempo (s)"] + [ms(("threads-200000x", k, x)) for x in fg.THREADS])
        b1 = t("threads-200000x", k, 1)
        dados.append([fg.NOME[k] + ": speedup"] + [f"{n(b1[0] / t('threads-200000x', k, x)[0], 2)}×"
                                                   if b1 and t("threads-200000x", k, x) else "—" for x in fg.THREADS])
    R.tabela(dados, [5.6, 2.6, 2.6, 2.6, 2.6], "Tempo (s) e speedup em relação a 1 thread, entrada 200.000×: média ± desvio padrão de 10 execuções.",
             tam=8.5, alinhar_dir=1)
    series = []
    for k in ("parallel", "parallel-optimized"):
        b1 = t("threads-200000x", k, 1)
        series.append((k, [(i, b1[0] / est[("threads-200000x", k, x)][0]) for i, x in enumerate(fg.THREADS)
                           if b1 and ("threads-200000x", k, x) in est]))
    R.figura(fg.grafico_linhas(series, fg.THREADS, "número de threads", "speedup em relação a 1 thread", log_y=False,
                               ideal=fg.THREADS if any(pts for _, pts in series) else None, altura=190),
             "Speedup de cada versão paralela em relação a ela própria com 1 thread. A linha tracejada indica o speedup ideal.")

    # ---- 6 discussao
    R.h1("5 Questão 5 – Análise de desempenho")
    if ref and pp4:
        R.p(f"**Paralelização do programa fornecido.** O speedup é praticamente nulo: na entrada 200.000×, {n(pp4[0])} s com 4 threads "
            f"contra {n(ref[0])} s do programa fornecido"
            + (f", e apenas {n(p1[0] / p8[0], 2)} vezes de 1 para 8 threads" if p1 and p8 else "") + ". A região paralela é barata, "
            "pois a maioria das comparações falha no primeiro caractere; o tempo concentra-se nas etapas sequenciais que a própria "
            "paralelização introduziu: leitura do arquivo inteiro, duas passadas de indexação (cerca de 19 milhões de ponteiros na "
            "maior entrada) e contagem final. Pela lei de Amdahl [1], com fração paralela pequena o speedup máximo é próximo de 1.")
    if ref and s200:
        R.p(f"**Nova versão sequencial.** A versão é {n(ref[0] / s200[0], 1)} vezes mais rápida que a fornecida sem usar threads, o que "
            "confirma que o gargalo do programa original era a entrada e saída por linha e o retrocesso com `fseek`, e não a "
            "comparação. Com o mapeamento em memória, o custo dominante passa a ser o percurso do próprio arquivo: carregar as "
            "páginas e localizar as quebras de linha.")
    if s200 and o4:
        R.p(f"**Paralelização da nova versão.** É a versão mais rápida: {n(o4[0])} s com 4 threads, {n(s200[0] / o4[0], 2)} vezes a "
            f"versão sequencial otimizada e {n(ref[0] / o4[0], 1)} vezes a fornecida"
            + (f"; de 1 para 8 threads, o ganho é de {n(o1[0] / o8[0], 2)} vezes" if o1 and o8 else "") + ". Diferentemente do item 1, "
            "quase todo o trabalho está dentro da região paralela, e a parte sequencial (fusão) depende apenas do número de "
            "ocorrências. O ganho fica abaixo do ideal porque o percurso é limitado pela largura de banda da memória e pelas faltas "
            "de página do mapeamento, compartilhadas por todas as threads, além do custo fixo de criação das threads.")
    R.p("**Entradas pequenas.** Nas entradas de 1× e 1.000×, os tempos são da ordem de milissegundos e dominados por custos fixos "
        "(criação do processo, abertura dos arquivos, criação de threads e mapeamento). Nessa faixa as versões paralelas não trazem "
        "ganho, motivo pelo qual a versão otimizada usa o caminho sequencial abaixo de 32 KB.")

    # ---- 7 conclusao
    R.h1("6 Conclusão")
    concl = ("A paralelização direta do programa fornecido mostrou-se pouco efetiva, porque exige etapas sequenciais de leitura e "
             "indexação que dominam o tempo. A maior redução veio da reformulação sequencial, que eliminou a entrada e saída por linha "
             "com `mmap` e passou a saltar diretamente aos candidatos com `memmem`. A paralelização dessa versão por blocos do arquivo, "
             "com fusão sequencial das ocorrências, preservou a regra de não sobreposição, tratou corretamente as fronteiras entre "
             "blocos e obteve o menor tempo entre as versões avaliadas")
    concl += f" ({n(ref[0] / o4[0], 1)} vezes mais rápida que o programa fornecido na maior entrada)." if ref and o4 else "."
    concl += (" A alternativa com tabela hash e KMP (Apêndice A.1), embora melhor no pior caso, não compensou o seu custo por linha "
              "no padrão avaliado. Como trabalho futuro, a busca com `memmem` pode ser incorporada à versão paralela dentro de cada bloco.")
    R.p(concl)

    # ---- referencias
    R.h1("Referências")
    for ref_txt in [
        "[1] AMDAHL, G. M. Validity of the single processor approach to achieving large scale computing capabilities. "
        "*AFIPS Spring Joint Computer Conference*, 1967, p. 483–485.",
        "[2] KNUTH, D. E.; MORRIS, J. H.; PRATT, V. R. Fast pattern matching in strings. *SIAM Journal on Computing*, "
        "v. 6, n. 2, 1977, p. 323–350.",
        "[3] OPENMP ARCHITECTURE REVIEW BOARD. *OpenMP Application Programming Interface*. Disponível em: openmp.org.",
        "[4] FOWLER, G.; NOLL, L. C.; VO, K.-P. *The FNV Non-Cryptographic Hash Algorithm*. IETF Internet-Draft "
        "draft-eastlake-fnv.",
        "[5] KERRISK, M. *The Linux man-pages project*: mmap(2), memmem(3). Disponível em: man7.org.",
    ]:
        R.p(ref_txt, tam=11, alin=WD_ALIGN_PARAGRAPH.LEFT, depois=4)

    # ---- apendice A: solucoes testadas e nao adotadas
    R.quebra()
    R.h1("Apêndice A – Soluções testadas e não adotadas")
    R.p("Este apêndice descreve as implementações que foram desenvolvidas e testadas durante o projeto, mas não fazem parte da "
        "entrega principal, e explica por que não foram adotadas.")
    R.h2("A.1 Questão 2 – Versão sequencial com tabela hash e KMP (melhora não obtida)")
    R.p("Implementada em `src/busca-cadeia-otimizado-hash.c`. Cada linha distinta do padrão recebe um identificador por meio de "
        "uma tabela hash com função FNV-1a [4] e sondagem linear (2.048 posições), e a sequência de identificadores é procurada "
        "no texto pelo algoritmo de Knuth, Morris e Pratt [2], que nunca retrocede no texto. Cada linha do arquivo2 é examinada "
        "uma única vez, e linhas cujo tamanho não ocorre no padrão são descartadas sem cálculo de hash.")
    R.p("**Por que deveria melhorar.** A busca ingênua pode reexaminar uma mesma linha até *k* vezes quando há muitos casamentos "
        "parciais, com custo O(*n*·*k*); o KMP limita o custo a O(*n*).")
    if s200 and h200 and h200[0] < s200[0]:
        txt = (f"**Resultado.** Nestas medições, a versão foi mais rápida que a escolhida ({n(h200[0])} s contra {n(s200[0])} s na "
               "entrada 200.000×), o que indica que a escolha deve ser reavaliada.")
    elif s200 and h200:
        txt = (f"**Resultado.** A melhora esperada não ocorreu: na entrada 200.000×, a versão levou {n(h200[0])} s, contra "
               f"{n(s200[0])} s da versão escolhida ({n(h200[0] / s200[0], 2)} vezes o tempo).")
    else:
        txt = ("**Resultado.** A melhora esperada não ocorreu nas medições preliminares da equipe, em que a versão foi mais lenta "
               "que a escolhida; a versão foi incluída no script de benchmark para as medições finais.")
    R.p(txt)
    R.p("**Causas.** No arquivo de teste, o padrão tem três linhas e quase não há casamentos parciais, que é justamente a situação em "
        "que o KMP é vantajoso. Em contrapartida, a versão calcula um hash para cada linha de tamanho compatível e não consegue "
        "saltar regiões do texto como o `memmem`. Ela permanece adequada a entradas adversas, com muitos prefixos repetidos do "
        "padrão, mas não ao caso avaliado.")
    if any(("size-%dx" % s_, "sequential-hash", 1) in est for s_ in fg.TAMANHOS):
        dados = [["Versão", "Threads"] + [f"{milhar(s_)}×" for s_ in fg.TAMANHOS]]
        for k in ("sequential-optimized", "sequential-hash"):
            dados.append([fg.NOME[k], "1"] + [ms((f"size-{s_}x", k, 1)) for s_ in fg.TAMANHOS])
        R.tabela(dados, [4.1, 1.7, 2.55, 2.55, 2.55, 2.55], "Tempo (s) da versão com hash e KMP comparada à versão sequencial adotada: "
                 "média ± desvio padrão de 10 execuções.", tam=8.5, alinhar_dir=1)

    R.h2("A.2 Questão 3 – Paralelização alternativa da versão sequencial")
    R.p("Uma segunda paralelização da versão sequencial (sem `memmem`) foi escrita de forma independente, com a mesma estratégia "
        "da Seção 3: blocos de bytes alinhados ao início de linha, registro de todas as ocorrências que começam em cada bloco "
        "(início e fim) e fusão sequencial com descarte das sobrepostas. As diferenças são de implementação: região "
        "`#pragma omp parallel` com o bloco calculado a partir de `omp_get_thread_num`, vetores separados para início e fim e "
        "ausência do caminho sequencial para arquivos pequenos.")
    R.p("A versão produziu a mesma contagem que a adotada nos seis pares de teste e em 650 casos gerados aleatoriamente (com finais "
        "de linha LF e CRLF, incluindo arquivos acima de 32 KB), com 1, 2, 3, 4 e 8 threads. A tabela a seguir compara os tempos, "
        "medidos em outra máquina (notebook com Windows 10, Intel Core i5-8300H de 4 núcleos e 8 threads, GCC 13.2 MinGW, "
        "`mmap` emulado com `MapViewOfFile`), como mediana de 5 execuções intercaladas.")
    R.tabela([
        ["Entrada", "Versão", "1 thread", "2 threads", "4 threads", "8 threads"],
        ["200.000×", "Adotada (Seção 3)", "1,992", "1,120", "0,742", "0,575"],
        ["", "Alternativa", "2,093", "1,121", "0,704", "0,554"],
        ["Caso extremo¹", "Adotada (Seção 3)", "11,707", "7,054", "3,360", "2,570"],
        ["", "Alternativa", "11,602", "7,029", "3,336", "2,556"],
    ], [2.8, 3.6, 2.4, 2.4, 2.4, 2.4], "Tempo (s) das duas paralelizações da versão sequencial, em máquina diferente da usada na Seção 4.",
        fonte="¹ Arquivo2 de 10 MB sem ocorrências e padrão de 50 KB construído para maximizar os casamentos parciais.",
        tam=9, alinhar_dir=2)
    R.p("As diferenças ficam entre 1 % e 5 %, dentro da variação entre execuções. Como o desempenho é equivalente, foi mantida a "
        "versão da Seção 3, que já estava integrada aos scripts de benchmark e trata arquivos pequenos sem criar threads.")
    return R.doc, R.titulos


def soffice():
    for c in (shutil.which("soffice"), "C:/Program Files/LibreOffice/program/soffice.exe", "/usr/bin/soffice",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if c and Path(c).exists():
            return c
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maquina", default="Máquina não informada (use --maquina para descrever onde os testes foram executados).")
    ap.add_argument("--saida", default=str(fg.ROOT / "report/relatorio.docx"))
    ap.add_argument("--sem-pdf", action="store_true", help="não exporta o PDF com o LibreOffice")
    a = ap.parse_args()
    saida = Path(a.saida)
    so = soffice()
    # 1a passada: descobre os titulos; 2a: sumario com o mesmo tamanho para medir as paginas; 3a: versao final
    _, titulos = monta(a.maquina)
    paginas = ["—"] * len(titulos)
    if so is not None:
        with tempfile.TemporaryDirectory() as tmp:
            rascunho = Path(tmp) / "rascunho.docx"
            monta(a.maquina, [(nv, tt, "00") for nv, tt in titulos])[0].save(rascunho)
            pdf = converte_pdf(so, rascunho, Path(tmp))
            paginas = paginas_dos_titulos(pdf, [tt for _, tt in titulos])
    doc, _ = monta(a.maquina, [(nv, tt, pg) for (nv, tt), pg in zip(titulos, paginas)])
    doc.save(saida)
    print("gerado:", saida)
    if so is None:
        print("LibreOffice não encontrado; sumário sem páginas e PDF não gerado.")
    elif not a.sem_pdf:
        print("gerado:", converte_pdf(so, saida, saida.parent))


def converte_pdf(so, docx, pasta):
    subprocess.run([so, "--headless", "--convert-to", "pdf", "--outdir", str(pasta), str(docx)], check=True, capture_output=True)
    return pasta / (docx.stem + ".pdf")


def paginas_dos_titulos(pdf, titulos):
    """Pagina (1 = primeira) em que cada titulo aparece, procurando em ordem a partir da pagina seguinte ao sumario."""
    limpa = lambda x: re.sub(r"\s+", "", x)
    doc = pypdfium2.PdfDocument(str(pdf))
    textos = [limpa(doc[i].get_textpage().get_text_range()) for i in range(len(doc))]
    atual = next((i for i, tx in enumerate(textos) if "Sumário" in tx), 0) + 1
    res = []
    for tt in titulos:
        alvo = limpa(tt)
        achou = next((i for i in range(atual, len(textos)) if alvo in textos[i]), None)
        if achou is None:
            res.append("—")
        else:
            res.append(str(achou + 1))
            atual = achou
    return res


if __name__ == "__main__":
    main()
