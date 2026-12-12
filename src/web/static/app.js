/* enem-agent · interações da interface local */
(function () {
  "use strict";

  const $ = (seletor, raiz) => (raiz || document).querySelector(seletor);
  const $$ = (seletor, raiz) => Array.from((raiz || document).querySelectorAll(seletor));
  const numero = new Intl.NumberFormat("pt-BR");

  /* Confirmação de ações destrutivas */
  $$("[data-confirmar]").forEach((formulario) => {
    formulario.addEventListener("submit", (evento) => {
      if (!window.confirm(formulario.dataset.confirmar)) {
        evento.preventDefault();
      }
    });
  });

  /* Impressão do relatório */
  $$("[data-imprimir]").forEach((botao) => {
    botao.addEventListener("click", () => window.print());
  });

  /* Cronômetro da questão */
  const cronometro = $("#cronometro");
  if (cronometro) {
    const valor = $("#cronometro-valor");
    const ativo = cronometro.dataset.ativo === "1";
    const inicio = Number(cronometro.dataset.inicio || 0);
    const formatar = (total) => {
      total = Math.max(0, Math.floor(total));
      const horas = Math.floor(total / 3600);
      const minutos = Math.floor((total % 3600) / 60);
      const segundos = total % 60;
      const partes = [minutos, segundos].map((n) => String(n).padStart(2, "0"));
      return horas ? `${String(horas).padStart(2, "0")}:${partes.join(":")}` : partes.join(":");
    };
    if (ativo && valor) {
      const base = Date.now() - inicio * 1000;
      const atualizar = () => {
        valor.textContent = formatar((Date.now() - base) / 1000);
      };
      atualizar();
      window.setInterval(atualizar, 1000);
    }
  }

  /* Formulário de resposta */
  const formResposta = $("#form-resposta");
  if (formResposta) {
    const botao = $("#botao-responder");
    const opcoes = $$('input[name="alternativa"]', formResposta);

    const marcar = (opcao) => {
      $$(".alternativa", formResposta).forEach((rotulo) => {
        rotulo.classList.toggle("selecionada", rotulo.contains(opcao));
      });
      if (botao) botao.disabled = false;
    };

    opcoes.forEach((opcao) => {
      opcao.addEventListener("change", () => marcar(opcao));
    });

    document.addEventListener("keydown", (evento) => {
      if (evento.ctrlKey || evento.metaKey || evento.altKey) return;
      const alvo = evento.target;
      // Ignorar atalhos quando o foco está em campos de texto ou controles,
      // exceto rádios do próprio formulário de resposta.
      const isRadioInForm =
        alvo && alvo.tagName === "INPUT" && alvo.type === "radio" && alvo.form === formResposta;
      if (
        !isRadioInForm &&
        alvo &&
        ["INPUT", "TEXTAREA", "SELECT", "A", "BUTTON"].includes(alvo.tagName)
      ) {
        return;
      }
      const letra = evento.key.toUpperCase();
      if (["A", "B", "C", "D", "E"].includes(letra)) {
        const opcao = opcoes.find((item) => item.value === letra);
        if (opcao) {
          opcao.checked = true;
          marcar(opcao);
          evento.preventDefault();
        }
      }
      if (evento.key === "Enter") {
        // Enter submete o formulário de resposta (próxima etapa ou confirmação)
        if (formResposta && formResposta.contains(alvo)) {
          formResposta.requestSubmit();
        }
      }
    });
  }

  /* Página de geração: feedback de carregamento */
  const formGerar = $("#form-gerar");
  if (formGerar) {
    formGerar.addEventListener("submit", () => {
      const botao = $("#botao-gerar");
      const nota = $("#nota-geracao");
      if (botao) {
        botao.disabled = true;
        botao.textContent = "Gerando questões…";
      }
      if (nota) nota.textContent = "Aguarde: o provedor de IA está respondendo.";
    });
  }

  /* Formulário de simulado: contagem ao vivo + filtro de habilidades */
  const formSimulado = $("#form-simulado");
  if (formSimulado) {
    const ano = $("#filtro-ano");
    const area = $("#filtro-area");
    const nivel = $("#filtro-nivel");
    const habilidade = $("#filtro-habilidade");
    const quantidade = $("#filtro-quantidade");
    const quantidadeValor = $("#quantidade-valor");
    const quantidadeResumo = $("#quantidade-resumo");
    const contagem = $("#contagem-total");
    const tempo = $("#tempo-estimado");
    const resumoFiltros = $("#resumo-filtros");
    const figuras = formSimulado.querySelector('input[name="com_figuras"][type="checkbox"]');
    const figurasAtivas = () => Boolean(figuras && figuras.checked);
    // O servidor aceita no maximo 50; o slider nunca deve ultrapassar isso.
    const limiteQuantidade = Number(quantidade?.max) || 50;

    const opcoesOriginais = habilidade
      ? $$("option", habilidade)
          .filter((opcao) => opcao.value)
          .map((opcao) => ({
            valor: opcao.value,
            rotulo: opcao.dataset.rotulo || opcao.textContent.trim().split(" · ")[0],
            area: opcao.dataset.area || "",
            anos: (opcao.dataset.anos || "").split(",").filter(Boolean),
            totalPadrao: Number(opcao.dataset.total || 0),
            totalFiguras: Number(opcao.dataset.totalFiguras || 0),
          }))
      : [];

    const criarOpcao = (item, total) => {
      const opcao = document.createElement("option");
      opcao.value = item.valor;
      opcao.textContent = `${item.rotulo} · ${numero.format(total)} questão(ões)`;
      opcao.dataset.area = item.area;
      opcao.dataset.anos = item.anos.join(",");
      opcao.dataset.rotulo = item.rotulo;
      opcao.dataset.total = String(item.totalPadrao);
      opcao.dataset.totalFiguras = String(item.totalFiguras);
      return opcao;
    };

    const atualizarOpcoesFixas = () => {
      const comFiguras = figurasAtivas();
      [ano, area, nivel].forEach((select) => {
        if (!select) return;
        $$("option", select).forEach((opcao) => {
          if (!opcao.value) return;
          const total = Number(
            comFiguras ? opcao.dataset.totalFiguras : opcao.dataset.total
          );
          const rotulo = opcao.dataset.rotulo || opcao.textContent.split(" · ")[0];
          const sufixo = select === nivel ? "" : " questões";
          opcao.disabled = total === 0;
          opcao.textContent = `${rotulo} · ${numero.format(total)}${sufixo}`;
        });
        if (select.value) {
          const escolhida = $$("option", select).find(
            (opcao) => opcao.value === select.value
          );
          if (escolhida && escolhida.disabled) select.value = "";
        }
      });
    };

    const reconstruirHabilidades = () => {
      if (!habilidade) return;
      const anoEscolhido = ano ? ano.value : "";
      const areaEscolhida = area ? area.value : "";
      const comFiguras = figurasAtivas();
      const selecionada = habilidade.value;
      const disponiveis = opcoesOriginais.filter((item) => {
        const combinaAno = !anoEscolhido || item.anos.includes(anoEscolhido);
        const combinaArea = !areaEscolhida || item.area === areaEscolhida;
        const total = comFiguras ? item.totalFiguras : item.totalPadrao;
        return combinaAno && combinaArea && total > 0;
      });

      habilidade.innerHTML = "";
      const vazia = document.createElement("option");
      vazia.value = "";
      vazia.textContent = disponiveis.length
        ? "Todas as habilidades"
        : "Nenhuma habilidade para este filtro";
      habilidade.appendChild(vazia);

      const grupos = new Map();
      disponiveis.forEach((item) => {
        if (!grupos.has(item.area)) grupos.set(item.area, []);
        grupos.get(item.area).push(item);
      });
      grupos.forEach((itens, nomeArea) => {
        const grupo = document.createElement("optgroup");
        grupo.label = nomeArea;
        itens.forEach((item) => {
          const total = comFiguras ? item.totalFiguras : item.totalPadrao;
          const opcao = criarOpcao(item, total);
          if (item.valor === selecionada && (!areaEscolhida || item.area === areaEscolhida)) {
            opcao.selected = true;
          }
          grupo.appendChild(opcao);
        });
        habilidade.appendChild(grupo);
      });

      habilidade.disabled = disponiveis.length === 0;
      const ajuda = $("#ajuda-habilidade");
      if (ajuda) {
        ajuda.textContent = disponiveis.length
          ? "Escolher uma habilidade preenche a área automaticamente."
          : "Não há habilidade do INEP para o ano/área selecionados.";
      }
    };

    const atualizarResumo = () => {
      const partes = [];
      if (ano && ano.value) partes.push(`ENEM ${ano.value}`);
      if (area && area.value) partes.push(area.value);
      if (nivel && nivel.value) {
        const texto = nivel.options[nivel.selectedIndex]?.textContent || "";
        partes.push(texto.split(" · ")[0]);
      }
      if (habilidade && habilidade.value) {
        const opcao = habilidade.options[habilidade.selectedIndex];
        partes.push(opcao ? opcao.textContent.split(" · ")[0] : habilidade.value);
      }
      const qtd = quantidade ? Number(quantidade.value) : 10;
      partes.push(`${qtd} questões`);
      if (resumoFiltros) {
        resumoFiltros.innerHTML = "";
        partes.forEach((parte) => {
          const tag = document.createElement("span");
          tag.className = "tag";
          tag.textContent = parte;
          resumoFiltros.appendChild(tag);
        });
      }
    };

    let temporizador = null;
    const atualizarContagem = () => {
      if (!contagem) return;
      const parametros = new URLSearchParams();
      [ano, area, nivel, habilidade].forEach((campo) => {
        if (campo && campo.value) parametros.set(campo.name, campo.value);
      });
      if (quantidade) parametros.set("quantidade", quantidade.value);
      if (figurasAtivas()) parametros.set("com_figuras", "1");

      fetch(`/api/contagem?${parametros.toString()}`, {
        headers: { Accept: "application/json" },
      })
        .then((resposta) => (resposta.ok ? resposta.json() : Promise.reject(resposta)))
        .then((dados) => {
          const total = Number(dados.total || 0);
          contagem.textContent = numero.format(total);
          if (quantidade) {
            const pedida = Number(quantidade.value);
            const maximo = Math.max(1, Math.min(limiteQuantidade, total));
            quantidade.max = String(maximo);
            $$(".chip-quantidade").forEach((chip) => {
              const valor = Number(chip.dataset.quantidade);
              const indisponivel = total < 1 || valor > total;
              chip.disabled = indisponivel;
              chip.title = indisponivel
                ? total < 1
                  ? "Nenhuma questão disponível com estes filtros"
                  : `Só há ${numero.format(total)} ${total === 1 ? "questão" : "questões"} com estes filtros`
                : "";
            });
            const excedeu = total > 0 && pedida > maximo;
            if (excedeu) {
              quantidade.value = String(maximo);
              if (quantidadeValor) quantidadeValor.textContent = quantidade.value;
              if (quantidadeResumo) quantidadeResumo.textContent = quantidade.value;
              $$(".chip-quantidade").forEach((chip) => {
                chip.classList.toggle(
                  "ativo",
                  chip.dataset.quantidade === quantidade.value
                );
              });
              atualizarResumo();
            }
            const aviso = $("#quantidade-aviso");
            if (aviso) {
              aviso.hidden = !excedeu;
              aviso.textContent = excedeu
                ? `Você pediu ${numero.format(pedida)}, mas só há ${numero.format(total)} questão(ões) com estes filtros.`
                : "";
            }
          }
          const qtd = quantidade ? Number(quantidade.value) : 10;
          const minutos = Math.max(1, Math.round((Math.min(qtd, total) * 2)));
          if (tempo) tempo.textContent = total ? `~${minutos} min` : "—";
        })
        .catch(() => {
          contagem.textContent = "—";
          if (tempo) tempo.textContent = "—";
        });
    };

    const agendar = () => {
      window.clearTimeout(temporizador);
      temporizador = window.setTimeout(atualizarContagem, 260);
    };

    [ano, area, nivel].forEach((campo) => {
      if (!campo) return;
      campo.addEventListener("change", () => {
        reconstruirHabilidades();
        atualizarResumo();
        agendar();
      });
    });

    if (habilidade) {
      habilidade.addEventListener("change", () => {
        if (habilidade.value && area && !area.value) {
          const opcao = habilidade.options[habilidade.selectedIndex];
          if (opcao && opcao.dataset.area) area.value = opcao.dataset.area;
        }
        atualizarResumo();
        agendar();
      });
    }

    if (quantidade) {
      const sincronizarQuantidade = () => {
        if (quantidadeValor) quantidadeValor.textContent = quantidade.value;
        if (quantidadeResumo) quantidadeResumo.textContent = quantidade.value;
        $$(".chip-quantidade").forEach((chip) => {
          chip.classList.toggle("ativo", chip.dataset.quantidade === quantidade.value);
        });
        atualizarResumo();
        agendar();
      };
      quantidade.addEventListener("input", sincronizarQuantidade);
      $$(".chip-quantidade").forEach((chip) => {
        chip.addEventListener("click", () => {
          quantidade.value = chip.dataset.quantidade;
          sincronizarQuantidade();
        });
      });
      sincronizarQuantidade();
    }

    if (figuras) {
      figuras.addEventListener("change", () => {
        atualizarOpcoesFixas();
        reconstruirHabilidades();
        atualizarResumo();
        agendar();
      });
    }

    atualizarOpcoesFixas();
    reconstruirHabilidades();
    atualizarResumo();
    atualizarContagem();
  }
})();
