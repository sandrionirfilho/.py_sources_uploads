const telas = ["caminhos", "servidores", "escuta", "logs", "versoes"];
const nomes = ["Produtos", "Servidores", "Escuta", "Logs", "Versões"];
const estado = {
  tela: "caminhos",
  tema: "claro",
  fontes: [],
  arquivos: [],
  servidores: [],
  selCaminhos: new Set(),
  selServidores: new Set(),
  fonte: null,
  servidor: null,
  confirma: null,
  avisos: 0,
  mostrar: 0,
  perguntou: false,
  downloadAberto: false,
  erroVisto: "",
  assinaturaFontes: "",
  assinaturaServidores: "",
  marcaPendente: 0,
  marcaAte: 0,
};

const $ = (id) => document.getElementById(id);

async function api(caminho, corpo, silencioso) {
  const opcoes = corpo === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  };
  const resposta = await fetch(caminho, opcoes);
  const dados = await resposta.json();
  if (dados && dados.confirmar) {
    const sim = await dialogar(dados.confirmar.titulo, dados.confirmar.texto, true);
    if (!sim) return { ok: false, cancelado: true };
    return api(caminho, { ...corpo, confirmar: true }, silencioso);
  }
  if (!silencioso && dados && dados.ok === false && dados.erro) {
    await dialogar("Aviso", dados.erro, false);
  }
  return dados;
}

function dialogar(titulo, texto, confirma) {
  $("modal-titulo").textContent = titulo;
  $("modal-texto").textContent = texto;
  $("modal-cancelar").classList.toggle("oculta", !confirma);
  $("modal-ok").textContent = confirma ? "OK" : "OK";
  $("modal").classList.remove("oculta");
  return new Promise((resolver) => {
    estado.confirma = resolver;
  });
}

function fecharModal(valor) {
  $("modal").classList.add("oculta");
  const resolver = estado.confirma;
  estado.confirma = null;
  if (resolver) resolver(valor);
}

$("modal-ok").onclick = () => fecharModal(true);
$("modal-cancelar").onclick = () => fecharModal(false);
document.addEventListener("keydown", (evento) => {
  if (evento.key !== "Escape") return;
  if (!$("download").classList.contains("oculta")) {
    evento.preventDefault();
    return;
  }
  if (!$("modal").classList.contains("oculta")) fecharModal(false);
});

function mostrar(tela) {
  estado.tela = tela;
  for (const nome of telas) {
    $("tela-" + nome).classList.toggle("oculta", nome !== tela);
  }
  document.querySelectorAll("#nav button").forEach((botao) => {
    if (botao.dataset.tela === tela) botao.setAttribute("aria-current", "true");
    else botao.removeAttribute("aria-current");
  });
  if (tela === "arquivos" || tela === "caminhos") carregarArquivos();
  esticarVisiveis();
  if (tela === "logs") lerLog();
  if (tela === "versoes") carregarVersoes();
}

function montarNav() {
  const nav = $("nav");
  telas.forEach((tela, indice) => {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.textContent = nomes[indice];
    botao.dataset.tela = tela;
    botao.onclick = () => mostrar(tela);
    nav.appendChild(botao);
  });
}

function tema(nome) {
  estado.tema = nome;
  document.documentElement.dataset.tema = nome;
  document.querySelectorAll("[data-tema-btn]").forEach((botao) => {
    if (botao.dataset.temaBtn === nome) botao.setAttribute("aria-current", "true");
    else botao.removeAttribute("aria-current");
  });
}

document.querySelectorAll("[data-tema-btn]").forEach((botao) => {
  botao.onclick = async () => {
    tema(botao.dataset.temaBtn);
    await api("/api/tema", { tema: botao.dataset.temaBtn });
  };
});

function grade(host, colunas, linhas, opcoes) {
  const chaves = colunas.map((coluna) => coluna[0]);
  host._ordem = host._ordem || [];
  host._filtros = host._filtros || {};
  const filtradas = linhas.filter((linha) => chaves.every((chave) => {
    const filtro = (host._filtros[chave] || "").toLocaleLowerCase("pt");
    if (!filtro) return true;
    return String(linha[chave] ?? "").toLocaleLowerCase("pt").includes(filtro);
  }));
  for (const [chave, desc] of host._ordem) {
    filtradas.sort((a, b) => {
      const esquerda = String(a[chave] ?? "");
      const direita = String(b[chave] ?? "");
      const numeroEsquerda = Number(esquerda.replace(/\./g, "").replace(",", "."));
      const numeroDireita = Number(direita.replace(/\./g, "").replace(",", "."));
      const ambos = esquerda !== "" && direita !== "" && Number.isFinite(numeroEsquerda) && Number.isFinite(numeroDireita);
      const cmp = ambos ? numeroEsquerda - numeroDireita : esquerda.localeCompare(direita, "pt");
      return desc ? -cmp : cmp;
    });
  }
  const tabela = document.createElement("table");
  const larguras = opcoes.larguras || null;
  if (larguras) {
    tabela.className = "fixa";
    const grupo = document.createElement("colgroup");
    let soma = 0;
    colunas.forEach(([chave], indice) => {
      const col = document.createElement("col");
      const px = larguras[chave] || 80;
      soma += px;
      if (indice === colunas.length - 1) col.style.minWidth = px + "px";
      else col.style.width = px + "px";
      grupo.appendChild(col);
    });
    tabela.style.minWidth = soma + "px";
    tabela.dataset.outros = String(soma - (larguras[colunas[colunas.length - 1][0]] || 80));
    tabela.dataset.minima = String(larguras[colunas[colunas.length - 1][0]] || 80);
    tabela.appendChild(grupo);
  }
  const cabeca = document.createElement("thead");
  const filtros = document.createElement("tr");
  filtros.className = "filtros";
  const titulos = document.createElement("tr");
  titulos.className = "titulos";
  for (const [chave, titulo] of colunas) {
    const celulaFiltro = document.createElement("th");
    if (chave !== "barra") {
      const campo = document.createElement("input");
      campo.value = host._filtros[chave] || "";
      campo.placeholder = titulo;
      campo.setAttribute("aria-label", titulo);
      campo.oninput = () => {
        host._filtros[chave] = campo.value;
        grade(host, colunas, linhas, opcoes);
      };
      celulaFiltro.appendChild(campo);
    }
    if (larguras && chave === colunas[colunas.length - 1][0]) celulaFiltro.style.minWidth = (larguras[chave] || 80) + "px";
    filtros.appendChild(celulaFiltro);
    const celula = document.createElement("th");
    celula.className = "titulo";
    const ordem = host._ordem.find((item) => item[0] === chave);
    const seta = !ordem ? "" : ordem[1] ? " ↓" : " ↑";
    const marca = opcoes.checkbox ? opcoes.checkbox(chave) : null;
    if (marca) {
      celula.classList.add("check");
      const campo = document.createElement("input");
      campo.type = "checkbox";
      campo.checked = !!marca.coluna;
      campo.indeterminate = !!marca.parcial;
      campo.title = "Marcar a coluna";
      campo.setAttribute("aria-label", "Marcar a coluna " + titulo);
      campo.onclick = (evento) => evento.stopPropagation();
      campo.onchange = () => marca.aoColuna(campo.checked);
      celula.append(campo, document.createTextNode(titulo + seta));
    } else {
      celula.textContent = titulo + seta;
    }
    if (larguras && chave === colunas[colunas.length - 1][0]) celula.style.minWidth = (larguras[chave] || 80) + "px";
    celula.onclick = (evento) => {
      if (evento.target.closest("input")) return;
      const atual = host._ordem.findIndex((item) => item[0] === chave);
      if (evento.ctrlKey) {
        if (atual < 0) host._ordem.push([chave, false]);
        else if (!host._ordem[atual][1]) host._ordem[atual][1] = true;
        else host._ordem.splice(atual, 1);
      } else if (atual === 0 && host._ordem.length === 1) {
        if (!host._ordem[0][1]) host._ordem = [[chave, true]];
        else host._ordem = [];
      } else {
        host._ordem = [[chave, false]];
      }
      grade(host, colunas, linhas, opcoes);
    };
    titulos.appendChild(celula);
  }
  cabeca.append(filtros, titulos);
  const corpo = document.createElement("tbody");
  filtradas.forEach((linha) => {
    const tr = document.createElement("tr");
    const id = opcoes.id(linha);
    if (opcoes.selecao && opcoes.selecao.has(id)) tr.classList.add("sel");
    if (linha.aviso) tr.classList.add("aviso");
    tr.onclick = (evento) => {
      if (evento.target.closest("input,select,button")) return;
      if (!opcoes.selecao) return;
      if (evento.ctrlKey) {
        if (opcoes.selecao.has(id)) opcoes.selecao.delete(id);
        else opcoes.selecao.add(id);
        opcoes.ancora = id;
      } else if (evento.shiftKey && opcoes.ancora) {
        const ids = filtradas.map(opcoes.id);
        const a = ids.indexOf(opcoes.ancora);
        const b = ids.indexOf(id);
        if (a >= 0 && b >= 0) {
          const [ini, fim] = a < b ? [a, b] : [b, a];
          for (let i = ini; i <= fim; i += 1) opcoes.selecao.add(ids[i]);
        }
      } else {
        opcoes.selecao.clear();
        opcoes.selecao.add(id);
        opcoes.ancora = id;
      }
      if (opcoes.aoSelecionar) opcoes.aoSelecionar(linha);
      grade(host, colunas, linhas, opcoes);
    };
    for (const [chave, titulo] of colunas) {
      const td = document.createElement("td");
      const marca = opcoes.checkbox ? opcoes.checkbox(chave) : null;
      if (marca) {
        td.className = "check";
        const campo = document.createElement("input");
        campo.type = "checkbox";
        campo.checked = !!marca.lido(linha);
        campo.title = titulo;
        campo.setAttribute("aria-label", titulo + " em " + (linha.nome || ""));
        campo.onclick = (evento) => evento.stopPropagation();
        campo.onchange = () => marca.aoMudar(linha, campo.checked);
        td.appendChild(campo);
      } else {
        const texto = linha[chave] ?? "";
        td.textContent = texto;
        if (texto !== "") td.title = String(texto);
      }
      if (larguras && chave === colunas[colunas.length - 1][0]) td.style.minWidth = (larguras[chave] || 80) + "px";
      tr.appendChild(td);
    }
    corpo.appendChild(tr);
  });
  tabela.append(cabeca, corpo);
  host.replaceChildren(tabela);
  esticarGrade(host);
}

function esticarGrade(host) {
  const tabela = host.querySelector("table.fixa");
  if (!tabela || host.clientWidth <= 0) return;
  const outros = Number(tabela.dataset.outros || 0);
  const minima = Number(tabela.dataset.minima || 80);
  const ultima = Math.max(minima, host.clientWidth - outros);
  const col = tabela.querySelector("col:last-child");
  if (col) col.style.width = ultima + "px";
  tabela.style.width = Math.max(outros + minima, host.clientWidth) + "px";
}

function esticarVisiveis() {
  document.querySelectorAll(".grade").forEach((host) => {
    if (host.closest(".oculta")) return;
    esticarGrade(host);
  });
}

window.addEventListener("resize", esticarVisiveis);

function pintarCaminhos() {
  grade($("grade-caminhos"), [["produto", "Produto"], ["pasta", "Pasta"]], estado.fontes, {
    id: (linha) => linha.id,
    selecao: estado.selCaminhos,
    larguras: { produto: 220, pasta: 520 },
    aoSelecionar: (linha) => {
      estado.fonte = Number(linha.id);
      $("cam-produto").value = linha.produto;
      $("cam-pasta").value = linha.pasta;
      $("esc-produto").textContent = `${linha.produto}  ·  ${linha.pasta}`;
      carregarArquivos();
    },
  });
}

function pintarArquivos() {
  grade($("grade-arquivos"), [["marca", ""], ["versao", "Versão"], ["arquivo", "Arquivo"], ["tamanho", "Tamanho"]], estado.arquivos, {
    id: (linha) => linha.id,
    larguras: { marca: 80, versao: 140, arquivo: 360, tamanho: 140 },
  });
}

function temProduto(linha, produto) {
  const chave = produto.toLocaleLowerCase("pt");
  return (linha.produtos || []).some((nome) => String(nome).toLocaleLowerCase("pt") === chave);
}

function produtosEmOrdem() {
  const vistos = new Set();
  const nomes = [];
  for (const fonte of estado.fontes) {
    const nome = String(fonte.produto || "").trim();
    const chave = nome.toLocaleLowerCase("pt");
    if (!nome || vistos.has(chave)) continue;
    vistos.add(chave);
    nomes.push(nome);
  }
  nomes.sort((a, b) => a.localeCompare(b, "pt", { sensitivity: "base" }));
  return nomes;
}

async function marcarSoftware(produto, marcado, ids) {
  estado.marcaPendente += 1;
  const chaves = new Set(ids.map(String));
  const alvo = produto.toLocaleLowerCase("pt");
  for (const linha of estado.servidores) {
    if (!chaves.has(String(linha.id))) continue;
    const lista = (linha.produtos || []).filter((nome) => String(nome).toLocaleLowerCase("pt") !== alvo);
    if (marcado) lista.push(produto);
    lista.sort((a, b) => a.localeCompare(b, "pt", { sensitivity: "base" }));
    linha.produtos = lista;
  }
  pintarServidores();
  const dados = await api("/api/servidores/marcar", {
    indices: [...chaves].map((item) => Number(item)),
    produto,
    marcado,
  });
  estado.marcaPendente -= 1;
  if (!dados || dados.ok === false) {
    estado.assinaturaServidores = "";
    estado.marcaAte = 0;
    return;
  }
  estado.marcaAte = Date.now() + 1200;
}

function pintarServidores() {
  const produtos = produtosEmOrdem();
  const colunas = [["nome", "Nome"], ["endereco", "IP / Hostname"]];
  const larguras = { nome: 180, endereco: 240 };
  const linhas = estado.servidores.map((linha) => {
    const copia = { ...linha };
    for (const produto of produtos) copia["p:" + produto] = temProduto(linha, produto) ? "sim" : "não";
    return copia;
  });
  for (const produto of produtos) {
    colunas.push(["p:" + produto, produto]);
    larguras["p:" + produto] = Math.max(120, Math.min(220, 48 + produto.length * 8));
  }
  grade($("grade-servidores"), colunas, linhas, {
    id: (linha) => linha.id,
    selecao: estado.selServidores,
    larguras,
    checkbox: (chave) => {
      if (!chave.startsWith("p:")) return null;
      const produto = chave.slice(2);
      const alguns = estado.servidores.some((linha) => temProduto(linha, produto));
      const todos = estado.servidores.length > 0 && estado.servidores.every((linha) => temProduto(linha, produto));
      return {
        lido: (linha) => temProduto(linha, produto),
        coluna: todos,
        parcial: alguns && !todos,
        aoMudar: (linha, marcado) => {
          const id = String(linha.id);
          const ids = estado.selServidores.has(id) ? [...estado.selServidores] : [id];
          marcarSoftware(produto, marcado, ids);
        },
        aoColuna: (marcado) => marcarSoftware(produto, marcado, estado.servidores.map((linha) => linha.id)),
      };
    },
    aoSelecionar: (linha) => {
      estado.servidor = Number(linha.id);
      $("srv-nome").value = linha.nome;
      $("srv-endereco").value = linha.endereco;
    },
  });
}

async function carregarArquivos() {
  if (estado.fonte === null) {
    estado.arquivos = [];
    pintarArquivos();
    return;
  }
  const dados = await api("/api/caminhos/arquivos?indice=" + encodeURIComponent(estado.fonte), undefined, true);
  if (!dados || !dados.ok) return;
  estado.arquivos = dados.linhas || [];
  pintarArquivos();
}

$("cam-adicionar").onclick = async () => {
  const dados = await api("/api/caminhos/adicionar", { produto: $("cam-produto").value, pasta: $("cam-pasta").value });
  if (dados && dados.ok && dados.indice !== undefined) {
    estado.fonte = dados.indice;
    estado.selCaminhos.clear();
    estado.selCaminhos.add(String(dados.indice));
  }
};
$("cam-salvar").onclick = () => {
  if (estado.fonte === null) return dialogar("Aviso", "Selecione um produto na lista.", false);
  return api("/api/caminhos/salvar", { indice: estado.fonte, produto: $("cam-produto").value, pasta: $("cam-pasta").value });
};
$("cam-remover").onclick = () => {
  if (estado.fonte === null) return;
  return api("/api/caminhos/remover", { indice: estado.fonte });
};
function temJanela() {
  return !!(window.pywebview && window.pywebview.api);
}

$("cam-procurar").onclick = async () => {
  if (temJanela()) {
    const pasta = await pywebview.api.escolher_pasta($("cam-pasta").value || "");
    if (pasta) $("cam-pasta").value = pasta;
    return;
  }
  await dialogar("Pasta", "Informe o caminho no campo Pasta.", false);
};

$("srv-adicionar").onclick = async () => {
  const dados = await api("/api/servidores/adicionar", {
    nome: $("srv-nome").value,
    endereco: $("srv-endereco").value,
  });
  if (dados && dados.ok) {
    $("srv-nome").value = "";
    $("srv-endereco").value = "";
    estado.servidor = null;
    estado.selServidores.clear();
  }
};
$("srv-salvar").onclick = () => {
  if (estado.servidor === null) return dialogar("Aviso", "Selecione um servidor na lista.", false);
  const atual = estado.servidores[estado.servidor];
  return api("/api/servidores/salvar", {
    indice: estado.servidor,
    nome: $("srv-nome").value,
    endereco: $("srv-endereco").value,
    produtos: atual ? [...(atual.produtos || [])] : [],
  });
};
$("srv-remover").onclick = () => {
  if (estado.servidor === null) return;
  return api("/api/servidores/remover", { indice: estado.servidor });
};

$("srv-exportar").onclick = async () => {
  const dados = await api("/api/servidores/exportar", {});
  if (!dados || !dados.ok || !dados.texto) return;
  if (temJanela()) {
    await pywebview.api.salvar_texto(dados.texto, "servidores.json");
    return;
  }
  const blob = new Blob([dados.texto], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "servidores.json";
  link.click();
  URL.revokeObjectURL(link.href);
};

$("srv-importar").onclick = async () => {
  if (temJanela()) {
    const texto = await pywebview.api.ler_arquivo();
    if (!texto) return;
    await api("/api/servidores/importar", { texto });
    return;
  }
  $("srv-arquivo").click();
};

$("srv-arquivo").onchange = async () => {
  const arquivo = $("srv-arquivo").files && $("srv-arquivo").files[0];
  $("srv-arquivo").value = "";
  if (!arquivo) return;
  const texto = await arquivo.text();
  await api("/api/servidores/importar", { texto });
};

$("esc-ligar").onclick = () => api("/api/escuta/ligar", {});
$("esc-parar").onclick = () => api("/api/escuta/parar", {});
$("esc-disparar").onclick = () => {
  if (estado.fonte === null) return dialogar("Aviso", "Selecione o produto em Produtos. O comando usa esse produto.", false);
  return api("/api/escuta/disparar", { indice: estado.fonte });
};
$("srv-forcar").onclick = () => api("/api/escuta/disparar-marcados", {});

async function lerLog() {
  const dados = await api("/api/logs", undefined, true);
  if (!dados || !dados.ok) return;
  const campo = $("log-texto");
  const noFim = campo.scrollTop + campo.clientHeight >= campo.scrollHeight - 8;
  if (campo.value !== (dados.texto || "")) campo.value = dados.texto || "";
  if (noFim) campo.scrollTop = campo.scrollHeight;
}

async function carregarVersoes() {
  const dados = await api("/api/versoes", undefined, true);
  if (!dados || !dados.ok) return;
  $("ver-atual").textContent = "Atual  v" + dados.atual;
  $("ver-silencio").checked = !!dados.silenciosa;
  const lista = $("ver-lista");
  lista.innerHTML = "";
  for (const item of dados.historico || []) {
    const artigo = document.createElement("article");
    artigo.className = "cartao" + (item.atual ? " atual" : "");
    const titulo = document.createElement("strong");
    titulo.textContent = "v" + item.versao;
    const data = document.createElement("span");
    data.className = "nota";
    data.textContent = item.data;
    const texto = document.createElement("p");
    texto.textContent = item.texto;
    artigo.append(titulo, data, texto);
    lista.appendChild(artigo);
  }
}

$("ver-silencio").onchange = () => api("/api/versoes/silencio", { ligada: $("ver-silencio").checked });
$("ver-buscar").onclick = () => {
  estado.perguntou = false;
  return api("/api/atualizacao/consultar", { avisar: true });
};

function fecharDownload() {
  estado.downloadAberto = false;
  $("download").classList.add("oculta");
}

function pintarDownload(info) {
  const estadoAtual = info && info.estado;
  if (estadoAtual !== "baixando" && estadoAtual !== "abrindo") {
    if (estado.downloadAberto && estadoAtual !== "erro") fecharDownload();
    return;
  }
  if (estadoAtual === "baixando") estado.fechandoDownload = false;
  estado.downloadAberto = true;
  $("download").classList.remove("oculta");
  const total = Number(info.total || 0);
  const recebido = Number(info.recebido || 0);
  const pct = total ? Math.round((100 * recebido) / total) : 0;
  const mb = (valor) => (valor / (1024 * 1024)).toFixed(1);
  $("dl-linha").textContent = estadoAtual === "abrindo" ? `Abrindo ${info.arquivo || ""}` : `Baixando v${info.versao || ""}`;
  $("dl-volume").textContent = `${mb(recebido)} / ${mb(total)} MB (${pct}%)`;
  $("dl-barra").value = estadoAtual === "abrindo" ? 1 : (total ? Math.min(1, recebido / total) : 0);
  $("dl-tempo").textContent = `Decorrido ${info.decorrido || "0s"}  ·  Estimado ${info.estimado || "—"}`;
  const velocidade = Number(info.velocidade || 0);
  $("dl-vel").textContent = `${velocidade.toFixed(1).replace(".", ",")} MB/s`;
  if (estadoAtual === "abrindo" && !estado.fechandoDownload) {
    estado.fechandoDownload = true;
    setTimeout(fecharDownload, 500);
  }
}

async function pulsar() {
  try {
    const dados = await fetch("/api/estado").then((resposta) => resposta.json());
    if (!dados || !dados.ok) return;
    if (dados.tema && dados.tema !== estado.tema) tema(dados.tema);
    $("status-texto").textContent = dados.status || "";
    $("status-dot").classList.toggle("ruim", dados.status_ok === false);
    $("versao").textContent = "v" + (dados.versao || "");
    $("titulo-app").textContent = dados.app || "Sources Uploads";
    $("subtitulo").textContent = `${dados.empresa || ""} · ${dados.setor || ""}`;
    $("esc-detalhe").textContent = dados.escuta || "";
    const fontes = JSON.stringify(dados.fontes || []);
    if (fontes !== estado.assinaturaFontes) {
      estado.assinaturaFontes = fontes;
      estado.fontes = dados.fontes || [];
      if (!(document.activeElement && document.activeElement.closest("#grade-caminhos"))) pintarCaminhos();
      if (!(document.activeElement && document.activeElement.closest("#grade-servidores")) && !estado.marcaPendente) pintarServidores();
      if (estado.fonte === null && estado.fontes.length) {
        estado.fonte = Number(estado.fontes[0].id);
        estado.selCaminhos.add(estado.fontes[0].id);
        $("cam-produto").value = estado.fontes[0].produto;
        $("cam-pasta").value = estado.fontes[0].pasta;
        $("esc-produto").textContent = `${estado.fontes[0].produto}  ·  ${estado.fontes[0].pasta}`;
        carregarArquivos();
      }
    }
    const listaServidores = JSON.stringify(dados.servidores || []);
    if (Date.now() >= estado.marcaAte && !estado.marcaPendente && listaServidores !== estado.assinaturaServidores) {
      estado.assinaturaServidores = listaServidores;
      estado.servidores = dados.servidores || [];
      if (!(document.activeElement && document.activeElement.closest("#grade-servidores"))) pintarServidores();
    }
    if (estado.tela === "logs") lerLog();
    const atualizacao = dados.atualizacao || {};
    if (atualizacao.estado === "disponivel" && !estado.perguntou && !estado.confirma && !estado.downloadAberto) {
      estado.perguntou = true;
      api("/api/atualizacao/baixar", {});
    }
    pintarDownload(atualizacao);
    if (atualizacao.estado === "erro" && atualizacao.mensagem && atualizacao.mensagem !== estado.erroVisto) {
      estado.erroVisto = atualizacao.mensagem;
      fecharDownload();
      if (!estado.confirma) await dialogar("Atualização", atualizacao.mensagem, false);
    }
    for (const aviso of dados.avisos || []) {
      if (aviso.id > estado.avisos) {
        estado.avisos = aviso.id;
        if (!estado.confirma) await dialogar(aviso.titulo || "Aviso", aviso.texto || "", false);
      }
    }
  } catch (erro) {
    $("status-texto").textContent = "Sem ligação com o serviço local";
  }
}

async function inicio() {
  montarNav();
  tema("claro");
  mostrar("caminhos");
  await pulsar();
  setInterval(pulsar, 700);
}

inicio();
