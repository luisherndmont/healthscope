// ------------------------------------------------------------------
// Constantes y estado. `estado` es la única fuente de verdad: los filtros lo cambian
// y todo lo demás (URL, cabecera, tarjetas, gráficos, artículos) se pinta a partir de él.
// ------------------------------------------------------------------
const CAUSA_INICIAL = "051";
const SEXOS = ["Total", "Hombres", "Mujeres"];
const ANIO_MIN = 1981;
const ANIO_MAX = 2024;
// Rango inicial de los filtros: desde 2002. Con 1981 el Alzheimer sale con +26.062 % (la tasa
// parte de 0,08) y cruza el salto de clasificación de 1999, y es lo primero que se ve.
// El rango completo (1981–2024) sigue disponible en el deslizador. Ver docs/decisiones.md, nº 24.
const ANIO_INICIAL = 2002;
const ANIO_CIE10 = 1999;
const TEXTO_CIE10 = "1999: cambio CIE-9 → CIE-10";

const estado = {
  causa: CAUSA_INICIAL,
  sexo: "Total",
  desde: ANIO_INICIAL,
  hasta: ANIO_MAX,
  comparar: false,
  anioMapa: null,                 // null: el mapa sigue al último año del rango (ver mapa.js)
  medida: "tasa_estandarizada"   // tasa que se dibuja al comparar; no va en la URL
};

// Catálogo de /causas: código -> causa. `catalogoCargado` distingue «aún no» de «no existe»
const causas = new Map();
let catalogoCargado = false;

// ------------------------------------------------------------------
// Utilidades
// ------------------------------------------------------------------

// Formato español. "always" pone el punto de miles también en 3.767, igual que en los gráficos
const ENTERO = new Intl.NumberFormat("es-ES", { useGrouping: "always" });
const DOS_DECIMALES = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: "always" });
const DOS_CIFRAS = new Intl.NumberFormat("es-ES", { maximumSignificantDigits: 2 });
const PORCENTAJE = new Intl.NumberFormat("es-ES", {
  style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: "exceptZero", useGrouping: "always"
});

// Las tasas muy pequeñas se escriben con dos cifras significativas: 0,0021 y no 0,00
function formatearTasa(tasa) {
  return tasa > 0 && tasa < 0.1 ? DOS_CIFRAS.format(tasa) : DOS_DECIMALES.format(tasa);
}

// "1990–2000", o solo "1990" si el rango es de un año
function escribirRango(desde, hasta) {
  return desde === hasta ? String(desde) : desde + "–" + hasta;
}

// El INE escribe "II.Tumores": se añade el espacio que falta tras el número romano
function escribirCapitulo(nombre) {
  return nombre.replace(/^([IVX-]+)\.(?=\S)/, "$1. ");
}

function porId(id) {
  return document.getElementById(id);
}

// Crea un elemento con texto. Usa textContent, así que el texto de la API nunca se lee como HTML
function crear(etiqueta, clase = "", texto = "") {
  const elemento = document.createElement(etiqueta);
  if (clase) elemento.className = clase;
  elemento.textContent = texto;
  return elemento;
}

// Crea un icono a partir de los dibujos definidos en index.html
function crearIcono(id) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const uso = document.createElementNS("http://www.w3.org/2000/svg", "use");
  svg.setAttribute("class", "icono");
  svg.setAttribute("aria-hidden", "true");
  uso.setAttribute("href", "#" + id);
  svg.append(uso);
  return svg;
}

// Muestra un mensaje en una caja. Con `reintentar` es un error con botón; sin él, un estado vacío
function mostrarAviso(caja, mensaje, reintentar) {
  caja.className = reintentar ? "error" : "vacio";
  caja.replaceChildren(crear("p", "", mensaje));
  if (reintentar) {
    const boton = crear("button", "boton", "Reintentar");
    boton.type = "button";
    boton.addEventListener("click", reintentar);
    caja.append(boton);
  }
  caja.hidden = false;
}

// ------------------------------------------------------------------
// Peticiones a la API, con memoria
// ------------------------------------------------------------------
const memoria = new Map();   // dirección -> promesa con la respuesta

// Pide datos. Si la misma dirección ya se pidió, devuelve lo guardado sin llamar al servidor
function pedir(ruta, parametros = {}) {
  const consulta = new URLSearchParams(parametros).toString();
  const url = consulta ? ruta + "?" + consulta : ruta;
  if (!memoria.has(url)) {
    const promesa = descargar(url);
    promesa.catch(() => memoria.delete(url));   // un fallo no se guarda: se podrá reintentar
    memoria.set(url, promesa);
  }
  return memoria.get(url);
}

// fetch no falla con códigos 4xx/5xx, así que se comprueba a mano
async function descargar(url) {
  let respuesta;
  try {
    respuesta = await fetch(url);
  } catch {
    throw new Error("No hay conexión con el servidor.");
  }
  if (!respuesta.ok) {
    // La API explica sus fallos en "detail"; si no lo hace, mostramos el código
    const cuerpo = await respuesta.json().catch(() => null);
    const detalle = cuerpo?.detail;
    throw new Error(typeof detalle === "string"
      ? detalle
      : "El servidor respondió con el código " + respuesta.status + ".");
  }
  return respuesta.json();
}

// ------------------------------------------------------------------
// Estado en la URL: permite compartir un enlace con la misma vista
// ------------------------------------------------------------------

// Lee los filtros de la URL. Lo que falta o no es válido se sustituye por el valor inicial
function leerEstadoDeURL() {
  const parametros = new URLSearchParams(location.search);
  const leerAnio = (clave, inicial) => {
    const anio = Number.parseInt(parametros.get(clave), 10);
    return Number.isNaN(anio) ? inicial : Math.min(Math.max(anio, ANIO_MIN), ANIO_MAX);
  };
  const [desde, hasta] = [leerAnio("desde", ANIO_INICIAL), leerAnio("hasta", ANIO_MAX)].sort((a, b) => a - b);
  const sexo = parametros.get("sexo");
  return {
    causa: parametros.get("causa") || CAUSA_INICIAL,
    sexo: SEXOS.includes(sexo) ? sexo : "Total",
    desde, hasta,
    comparar: parametros.get("comparar") === "1",
    anioMapa: normalizarAnioMapa(leerAnio("anioMapa", hasta), hasta)
  };
}

// Escribe los filtros en la URL sin recargar ni llenar el historial
function guardarEstadoEnURL() {
  const { causa, sexo, desde, hasta, comparar } = estado;
  const parametros = new URLSearchParams({ causa, sexo, desde, hasta, anioMapa: anioDelMapa() });
  if (comparar) parametros.set("comparar", "1");
  history.replaceState(null, "", "?" + parametros + location.hash);
}

// ------------------------------------------------------------------
// Cambios de filtro
// ------------------------------------------------------------------
let temporizador = 0;

// Punto de entrada único de los filtros. `espera` agrupa los cambios seguidos del deslizador
function cambiarFiltros(cambios, espera = 0) {
  const cambiaCausa = "causa" in cambios && cambios.causa !== estado.causa;
  Object.assign(estado, cambios);
  pintarFiltros();
  pintarCabecera();
  if (cambiaCausa) {
    vaciarLiteratura();
    actualizarLiteratura();
  }
  clearTimeout(temporizador);
  temporizador = setTimeout(() => {
    guardarEstadoEnURL();
    paneles.forEach(cargarPanel);
    cargarMapa();
  }, espera);
}

// Pone cada control en la posición que dice `estado`
function pintarFiltros() {
  const { sexo, desde, hasta, comparar, medida } = estado;
  document.querySelector(`input[name="sexo"][value="${sexo}"]`).checked = true;
  document.querySelector(`input[name="medida"][value="${medida}"]`).checked = true;
  porId("comparar").checked = comparar;
  porId("campo-sexo").disabled = comparar;
  porId("campo-medida").hidden = !comparar;

  porId("desde").value = desde;
  porId("hasta").value = hasta;
  porId("texto-anios").textContent = escribirRango(desde, hasta);
  const fraccion = anio => (anio - ANIO_MIN) / (ANIO_MAX - ANIO_MIN);
  porId("deslizador").style.setProperty("--inicio", fraccion(desde));
  porId("deslizador").style.setProperty("--fin", fraccion(hasta));

  pintarControlesMapa();
  if (porId("combo-panel").hidden) restaurarBuscador();
}

// Nombre, código y capítulo de la enfermedad, y resumen de la selección
function pintarCabecera() {
  const causa = causas.get(estado.causa);
  if (!causa && porId("nombre-causa").querySelector(".esqueleto") && !catalogoCargado) return;   // aún cargando
  const nombre = causa?.nombre ?? (catalogoCargado ? "Causa no encontrada" : "Causa " + estado.causa);
  porId("nombre-causa").textContent = nombre;
  document.title = nombre + " · HealthScope";

  const etiquetas = ["Causa " + estado.causa + (causa ? " del INE" : ""), causa && escribirCapitulo(causa.grupo_nombre),
    describirSexo() + " · " + escribirRango(estado.desde, estado.hasta)];
  porId("etiquetas-causa").replaceChildren(...etiquetas.filter(Boolean).map(texto => crear("li", "", texto)));
}

function describirSexo() {
  return estado.comparar ? "Hombres y mujeres" : estado.sexo;
}

// Deslizador doble: un extremo nunca puede cruzar al otro
function moverDeslizador(evento) {
  const valor = Number(evento.target.value);
  const cambio = evento.target.id === "desde"
    ? { desde: Math.min(valor, estado.hasta) }
    : { hasta: Math.max(valor, estado.desde) };
  cambiarFiltros(cambio, 250);
}

// ------------------------------------------------------------------
// Buscador de enfermedades (patrón «combobox» de ARIA): el foco se queda siempre en el
// campo de texto y aria-activedescendant indica qué opción está marcada
// ------------------------------------------------------------------
const buscador = porId("buscador");
let opcionActiva = null;

// "Úlcera" -> "ulcera": se busca sin tildes ni mayúsculas
function normalizar(texto) {
  return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function crearOpcion(causa) {
  const opcion = crear("div", "combo-opcion");
  opcion.id = "causa-" + causa.codigo;
  opcion.setAttribute("role", "option");
  opcion.dataset.codigo = causa.codigo;
  opcion.dataset.busqueda = normalizar(causa.codigo + " " + causa.nombre);
  opcion.append(crear("span", "combo-codigo", causa.codigo), crear("span", "", causa.nombre));
  if (causa.tiene_literatura) opcion.append(crear("span", "combo-marca", "Con artículos"));
  opcion.addEventListener("click", () => {
    elegirCausa(opcion);
    if (esTactil) buscador.blur();   // en el móvil, esconde el teclado para ver el resultado
  });
  return opcion;
}

// Un grupo por capítulo, en el orden en que los da la API
function crearOpciones(datos) {
  const grupos = new Map();
  for (const causa of datos) {
    if (!grupos.has(causa.grupo_codigo)) {
      const titulo = crear("div", "combo-grupo-titulo", escribirCapitulo(causa.grupo_nombre));
      titulo.id = "grupo-" + causa.grupo_codigo;
      const grupo = crear("div");
      grupo.setAttribute("role", "group");
      grupo.setAttribute("aria-labelledby", titulo.id);
      grupo.append(titulo);
      grupos.set(causa.grupo_codigo, grupo);
    }
    grupos.get(causa.grupo_codigo).append(crearOpcion(causa));
  }
  porId("lista-causas").replaceChildren(...grupos.values());
}

function opcionesVisibles() {
  return [...document.querySelectorAll(".combo-opcion:not([hidden])")];
}

function marcarOpcion(opcion) {
  opcionActiva?.classList.remove("activa");
  opcionActiva = opcion ?? null;
  if (!opcionActiva) {
    buscador.removeAttribute("aria-activedescendant");
    return;
  }
  opcionActiva.classList.add("activa");
  buscador.setAttribute("aria-activedescendant", opcionActiva.id);
  mostrarEnLista(opcionActiva);
}

// Desplaza solo la lista (no la página) para que la opción se vea bajo el título del grupo
function mostrarEnLista(opcion) {
  const lista = porId("combo-panel").getBoundingClientRect();
  const caja = opcion.getBoundingClientRect();
  const titulo = opcion.parentElement.firstElementChild.offsetHeight;
  if (caja.top < lista.top + titulo) porId("combo-panel").scrollTop += caja.top - lista.top - titulo;
  if (caja.bottom > lista.bottom) porId("combo-panel").scrollTop += caja.bottom - lista.bottom + 8;
}

// Deja a la vista las causas que contienen todas las palabras escritas
function filtrarOpciones(texto) {
  const palabras = normalizar(texto).split(/\s+/).filter(Boolean);
  for (const opcion of document.querySelectorAll(".combo-opcion")) {
    opcion.hidden = !palabras.every(palabra => opcion.dataset.busqueda.includes(palabra));
  }
  for (const grupo of porId("lista-causas").children) {
    grupo.hidden = !grupo.querySelector(".combo-opcion:not([hidden])");
  }
  const total = opcionesVisibles().length;
  porId("combo-vacio").hidden = total > 0;
  porId("combo-estado").textContent = total === 1 ? "1 enfermedad" : total + " enfermedades";
}

function abrirLista(texto = "") {
  porId("combo-panel").hidden = false;
  buscador.setAttribute("aria-expanded", "true");
  filtrarOpciones(texto);
  for (const opcion of opcionesVisibles()) {
    opcion.setAttribute("aria-selected", String(opcion.dataset.codigo === estado.causa));
  }
  // Al escribir se marca el primer resultado; al abrir sin escribir, la causa actual
  marcarOpcion(texto ? opcionesVisibles()[0] : porId("causa-" + estado.causa));
}

function cerrarLista() {
  porId("combo-panel").hidden = true;
  buscador.setAttribute("aria-expanded", "false");
  marcarOpcion(null);
  porId("combo-estado").textContent = "";
  restaurarBuscador();
}

// Vuelve a escribir en el campo el nombre de la causa elegida
function restaurarBuscador() {
  buscador.value = causas.get(estado.causa)?.nombre ?? "";
  buscador.title = buscador.value;
}

function elegirCausa(opcion) {
  const codigo = opcion.dataset.codigo;
  if (codigo !== estado.causa) cambiarFiltros({ causa: codigo });
  cerrarLista();
}

function teclaEnBuscador(evento) {
  const abierta = !porId("combo-panel").hidden;
  const paso = { ArrowDown: 1, ArrowUp: -1 }[evento.key];
  if (paso) {
    evento.preventDefault();
    if (!abierta) return abrirLista();
    const visibles = opcionesVisibles();
    const siguiente = visibles.indexOf(opcionActiva) + paso;
    marcarOpcion(visibles.at(siguiente % visibles.length));
  } else if (evento.key === "Enter") {
    evento.preventDefault();
    if (abierta && opcionActiva) elegirCausa(opcionActiva);
  } else if (evento.key === "Escape" && abierta) {
    cerrarLista();
    buscador.select();
  }
}

function prepararBuscador() {
  buscador.addEventListener("focus", () => buscador.select());
  buscador.addEventListener("click", () => { if (porId("combo-panel").hidden) abrirLista(); });
  buscador.addEventListener("input", () => abrirLista(buscador.value));
  buscador.addEventListener("keydown", teclaEnBuscador);
  buscador.addEventListener("blur", cerrarLista);
  // Pulsar en la lista no debe quitar el foco al campo, porque eso la cerraría antes del clic
  porId("combo-panel").addEventListener("mousedown", evento => evento.preventDefault());
}

// Si el catálogo falla, los gráficos siguen funcionando con la causa de la URL
async function cargarCausas() {
  porId("aviso-causas").hidden = true;
  try {
    const { datos } = await pedir("/causas");
    datos.forEach(causa => causas.set(causa.codigo, causa));
    catalogoCargado = true;
    crearOpciones(datos);
    buscador.disabled = false;
    restaurarBuscador();
  } catch (error) {
    console.error(error);
    porId("nombre-causa").textContent = "";
    mostrarAviso(porId("aviso-causas"), "No se pudo cargar la lista de enfermedades. " + error.message, cargarCausas);
  }
  pintarCabecera();
  actualizarLiteratura();
}

// ------------------------------------------------------------------
// Tarjetas de resumen. Cada tarjeta recibe filas {sexo, valor, nota}: una sola en la vista
// normal y dos (hombres y mujeres) al comparar.
// ------------------------------------------------------------------
function crearFilaComparada({ sexo, valor, nota }) {
  const fila = crear("div", "tarjeta-fila");
  const linea = crear("p", "tarjeta-fila-linea");
  linea.append(crear("span", "clave clave-" + sexo), crear("span", "", sexo), crear("span", "tarjeta-valor", valor));
  fila.append(linea);
  if (nota) fila.append(crear("p", "tarjeta-nota", nota));
  return fila;
}

function pintarTarjeta(id, filas, pie, aviso) {
  const nodos = [];
  if (filas.length > 1) {
    nodos.push(...filas.map(crearFilaComparada), crear("p", "tarjeta-pie", pie));
  } else {
    const [{ sexo, valor, nota }] = filas;
    nodos.push(crear("p", "tarjeta-valor", valor));
    if (nota) nodos.push(crear("p", "tarjeta-nota", nota));
    nodos.push(crear("p", "tarjeta-pie", sexo + " · " + pie));
  }
  if (aviso) nodos.push(crear("p", "tarjeta-aviso", aviso));
  porId(id).querySelector(".tarjeta-datos").replaceChildren(...nodos);
}

function vaciarTarjetas(panel, motivo) {
  panel.tarjetas.forEach(tarjeta => {
    tarjeta.querySelector(".tarjeta-datos").replaceChildren(crear("p", "tarjeta-valor", "—"), crear("p", "tarjeta-pie", motivo));
  });
}

// Tarjetas que salen de /mortalidad: último año y año con más defunciones
function resumirDefunciones(respuestas) {
  const datos = respuestas[0].datos;
  pintarTarjeta("tarjeta-defunciones", respuestas.map(respuesta => ({
    sexo: respuesta.sexo,
    valor: ENTERO.format(respuesta.datos.at(-1).defunciones)
  })), datos.at(-1).anio + " · número de defunciones");

  pintarTarjeta("tarjeta-maximo", respuestas.map(respuesta => {
    const maximo = respuesta.datos.reduce((mayor, fila) => fila.defunciones > mayor.defunciones ? fila : mayor);
    return maximo.defunciones > 0
      ? { sexo: respuesta.sexo, valor: String(maximo.anio), nota: ENTERO.format(maximo.defunciones) + " defunciones" }
      : { sexo: respuesta.sexo, valor: "—", nota: "0 defunciones en todos los años" };
  }), escribirRango(datos[0].anio, datos.at(-1).anio));
}

function avisarPocas(fila) {
  return fila.pocas_defunciones ? "⚠ " + fila.anio + ": pocas defunciones (" + fila.defunciones + ")" : "";
}

// Variación relativa entre el primer y el último año: (final - inicial) / inicial
function calcularVariacion({ sexo, datos }) {
  const primero = datos[0];
  const ultimo = datos.at(-1);
  if (primero === ultimo) return { sexo, valor: "—", nota: "El rango tiene un solo año" };
  if (primero.tasa_estandarizada === 0) {
    return { sexo, valor: "—", nota: "La tasa de " + primero.anio + " es 0: no se puede calcular" };
  }
  const nota = ["de " + formatearTasa(primero.tasa_estandarizada) + " a " + formatearTasa(ultimo.tasa_estandarizada),
    avisarPocas(primero), avisarPocas(ultimo)].filter(Boolean).join(" · ");
  return { sexo, valor: PORCENTAJE.format(ultimo.tasa_estandarizada / primero.tasa_estandarizada - 1), nota };
}

// Tarjetas que salen de /tasas: tasa del último año y variación en el rango
function resumirTasas(respuestas) {
  const { datos, unidad, umbral_defunciones } = respuestas[0];
  const [primero, ultimo] = [datos[0].anio, datos.at(-1).anio];

  pintarTarjeta("tarjeta-tasa", respuestas.map(respuesta => ({
    sexo: respuesta.sexo,
    valor: formatearTasa(respuesta.datos.at(-1).tasa_estandarizada),
    nota: avisarPocas(respuesta.datos.at(-1))
  })), ultimo + " · " + unidad);

  const cruza1999 = primero < ANIO_CIE10 && ultimo >= ANIO_CIE10;
  pintarTarjeta("tarjeta-variacion", respuestas.map(calcularVariacion), escribirRango(primero, ultimo) + " · " + unidad,
    cruza1999 ? "⚠ " + TEXTO_CIE10 + " (posible ruptura de la serie)" : "");

  // El umbral lo da la API: la nota general siempre, la del gráfico solo si hay marcadores huecos
  const aviso = "Los marcadores huecos indican años con menos de " + umbral_defunciones +
    " defunciones: la tasa es poco fiable.";
  porId("nota-umbral").querySelector("p").textContent = aviso;
  porId("nota-umbral").hidden = false;
  porId("nota-tasas").textContent = aviso;
  porId("nota-tasas").hidden = !respuestas.some(respuesta => respuesta.datos.some(fila => fila.pocas_defunciones));
}

// ------------------------------------------------------------------
// Gráficos (Plotly)
// ------------------------------------------------------------------

// Se cumple cuando Plotly termina de descargarse, tanto si lo consigue como si falla
const plotlyListo = new Promise(resolver => {
  porId("script-plotly").addEventListener("load", resolver);
  porId("script-plotly").addEventListener("error", resolver);
});

const esTactil = window.matchMedia("(pointer: coarse)").matches;

const OPCIONES = {
  responsive: true,
  displaylogo: false,
  locale: "es",
  displayModeBar: esTactil ? false : "hover",
  modeBarButtonsToRemove: ["select2d", "lasso2d", "zoomIn2d", "zoomOut2d", "autoScale2d"]
};

// Color y marcador de cada sexo al comparar (el marcador ayuda si no se distinguen los colores)
const ESTILO_SEXO = {
  Hombres: { variableColor: "--hombres", simbolo: "circle" },
  Mujeres: { variableColor: "--mujeres", simbolo: "diamond" }
};

// Traduce los pocos textos de Plotly que ve el usuario
function traducirPlotly() {
  Plotly.register({
    moduleType: "locale", name: "es", format: {},
    dictionary: {
      "Download plot as a PNG": "Descargar como PNG",
      "Download plot as a png": "Descargar como PNG",
      "Zoom": "Ampliar",
      "Pan": "Desplazar",
      "Reset axes": "Restablecer ejes",
      "Double-click to zoom back out": "Doble clic para volver a la vista completa"
    }
  });
}

// Lee un color de las variables CSS: así los gráficos siguen también el modo oscuro
function color(variable) {
  return getComputedStyle(document.documentElement).getPropertyValue(variable).trim();
}

// Marca de 1999, redactada como observación. Va encima del gráfico para no tapar los datos
function crearMarca1999(desde, hasta) {
  if (desde > ANIO_CIE10 || hasta < ANIO_CIE10) return {};
  const posicion = (ANIO_CIE10 - desde) / (hasta - desde || 1);
  return {
    shapes: [{
      type: "line", xref: "x", yref: "paper", x0: ANIO_CIE10, x1: ANIO_CIE10, y0: 0, y1: 1,
      line: { color: color("--marca"), width: 1, dash: "dot" }
    }],
    annotations: [{
      xref: "x", yref: "paper", x: ANIO_CIE10, y: 1, yanchor: "bottom", showarrow: false,
      xanchor: posicion < 0.3 ? "left" : posicion > 0.7 ? "right" : "center",
      text: TEXTO_CIE10 + "<br>(posible ruptura de la serie)",
      font: { size: 11, color: color("--texto-suave") }
    }]
  };
}

// Escala vertical desde 0. Con valores muy pequeños se fuerza a contar de uno en uno
function crearEscalaY(maximo, sonEnteros) {
  if (maximo === 0) return { range: [0, 1], dtick: 1 };
  return sonEnteros && maximo <= 5 ? { rangemode: "tozero", dtick: 1 } : { rangemode: "tozero" };
}

// Diseño común a los dos gráficos
function crearDiseno(tituloEjeY, series, sonEnteros) {
  const { desde, hasta } = series.rango;
  const maximo = Math.max(...series.lineas.flatMap(linea => linea.y));
  const ejes = { gridcolor: color("--rejilla"), linecolor: color("--rejilla"), zeroline: false, fixedrange: esTactil };
  const margenX = 0.3 + (hasta - desde) * 0.02;
  return {
    separators: ",.",   // coma decimal, punto de miles
    margin: { t: 44, r: 12, b: 48, l: 56 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", size: 12, color: color("--texto-suave") },
    hovermode: "x unified",
    hoverlabel: { bgcolor: color("--superficie"), bordercolor: color("--borde"), font: { color: color("--texto") } },
    dragmode: esTactil ? false : "zoom",   // en el móvil, arrastrar debe mover la página
    xaxis: {
      ...ejes, title: { text: "Año" }, showgrid: false, tickformat: "d",
      range: [desde - margenX, hasta + margenX], ...(hasta - desde <= 6 ? { dtick: 1 } : {})
    },
    yaxis: {
      ...ejes, title: { text: tituloEjeY, standoff: 12 }, automargin: true,
      separatethousands: true, exponentformat: "none", ...crearEscalaY(maximo, sonEnteros)
    },
    modebar: { bgcolor: "rgba(0,0,0,0)", color: color("--marca"), activecolor: color("--texto") },
    legend: { orientation: "h", x: 0, y: -0.2, yanchor: "top" },
    ...crearMarca1999(desde, hasta)
  };
}

// Una línea con marcadores, huecos en los años con pocas defunciones.
// La leyenda usa una serie vacía aparte: así su marcador es siempre el relleno.
function crearSerie({ datos, clave, nombre, variableColor, simbolo, textos }) {
  const tono = color(variableColor);
  const fondo = color("--superficie");
  const borde = { color: tono, width: 1.5 };
  const comun = {
    name: nombre, legendgroup: nombre, type: "scatter", mode: "lines+markers",
    line: { color: tono, width: 2 }, cliponaxis: false
  };
  return [{
    ...comun,
    x: datos.map(fila => fila.anio),
    y: datos.map(fila => fila[clave]),
    // Hueco = relleno del color del fondo, para que la línea no se vea a través del marcador
    marker: { size: 7, symbol: simbolo, line: borde, color: datos.map(fila => fila.pocas_defunciones ? fondo : tono) },
    customdata: textos,
    hovertemplate: "<b>%{customdata}</b>",
    showlegend: false
  }, {
    ...comun, x: [null], y: [null], marker: { size: 7, symbol: simbolo, line: borde, color: tono }, hoverinfo: "skip", showlegend: true
  }];
}

function crearSerieTasa({ datos }, clave, nombre, estilo) {
  const textos = datos.map(fila => formatearTasa(fila[clave]) +
    (fila.pocas_defunciones ? " ⚠ pocas defunciones (" + fila.defunciones + ")" : ""));
  return crearSerie({ datos, clave, nombre, textos, ...estilo });
}

function dibujar(grafico, lineas, respuestas, tituloEjeY, sonEnteros, conLeyenda) {
  const datos = respuestas[0].datos;
  const series = { lineas: lineas.filter(linea => !linea.showlegend), rango: { desde: datos[0].anio, hasta: datos.at(-1).anio } };
  const diseno = { ...crearDiseno(tituloEjeY, series, sonEnteros), showlegend: conLeyenda };
  return Plotly.react(grafico, lineas, diseno, OPCIONES);
}

// Vista normal: bruta y estandarizada. Al comparar: la tasa elegida, una línea por sexo
function dibujarTasas(grafico, respuestas) {
  const { unidad } = respuestas[0];
  const lineas = respuestas.length > 1
    ? respuestas.flatMap(respuesta => crearSerieTasa(respuesta, estado.medida, respuesta.sexo, ESTILO_SEXO[respuesta.sexo]))
    : [
      ...crearSerieTasa(respuestas[0], "tasa_bruta", "Tasa bruta", { variableColor: "--azul", simbolo: "circle" }),
      ...crearSerieTasa(respuestas[0], "tasa_estandarizada", "Tasa estandarizada por edad", { variableColor: "--naranja", simbolo: "circle" })
    ];
  return dibujar(grafico, lineas, respuestas, unidad.charAt(0).toUpperCase() + unidad.slice(1), false, true);
}

function dibujarDefunciones(grafico, respuestas) {
  const comparando = respuestas.length > 1;
  const lineas = respuestas.flatMap(({ sexo, datos }) => crearSerie({
    datos, clave: "defunciones",
    nombre: comparando ? sexo : "Defunciones",
    textos: datos.map(fila => ENTERO.format(fila.defunciones)),
    ...(comparando ? ESTILO_SEXO[sexo] : { variableColor: "--azul", simbolo: "circle" })
  }));
  return dibujar(grafico, lineas, respuestas, "Número de defunciones", true, comparando);
}

// ------------------------------------------------------------------
// Paneles: cada uno une una petición, sus tarjetas y su gráfico.
// Son independientes: si uno falla, el otro se pinta igual.
// ------------------------------------------------------------------
function crearPanel(nombre, ruta, resumir, dibujarGrafico) {
  return {
    ruta, resumir, dibujarGrafico,
    titulo: porId("grafico-" + nombre).getAttribute("aria-label"),
    grafico: porId("grafico-" + nombre),
    aviso: porId("aviso-" + nombre),
    estado: porId("estado-" + nombre),
    tarjetas: document.querySelectorAll(`[data-panel="${nombre}"]`),
    respuestas: null,    // últimos datos pintados, para repintar sin volver a pedirlos
    ultimaPeticion: 0    // si el usuario cambia rápido de filtro, solo pintamos la última
  };
}

const paneles = [
  crearPanel("tasas", "/tasas", resumirTasas, dibujarTasas),
  crearPanel("defunciones", "/mortalidad", resumirDefunciones, dibujarDefunciones)
];

// Atenúa (o deja de atenuar) el gráfico y las tarjetas del panel
function marcarCargando(panel, cargando) {
  for (const elemento of [panel.grafico, ...panel.tarjetas]) {
    elemento.classList.toggle("cargando", cargando);
    elemento.setAttribute("aria-busy", String(cargando));
  }
}

// Quita el gráfico del todo: si no, al volver a cargar reaparecería uno de otra selección
function ocultarGrafico(panel) {
  if (window.Plotly) Plotly.purge(panel.grafico);
  panel.grafico.replaceChildren();
  panel.grafico.hidden = true;
  panel.estado.textContent = "";
}

// Escribe bajo el título qué se está viendo, y lo mismo como descripción del gráfico
function describirPanel(panel) {
  const datos = panel.respuestas[0].datos;
  const todoCero = panel.respuestas.every(respuesta => respuesta.datos.every(fila => fila.defunciones === 0));
  const texto = describirSexo() + " · " + escribirRango(datos[0].anio, datos.at(-1).anio) + (todoCero ? " · 0 defunciones en todos los años" : "");
  panel.estado.textContent = texto;
  panel.grafico.setAttribute("aria-label", panel.titulo + ". " + texto);
}

// Una petición por sexo visible: una normalmente, dos al comparar
function pedirSeries(ruta) {
  const { causa, sexo, desde, hasta, comparar } = estado;
  const sexos = comparar ? ["Hombres", "Mujeres"] : [sexo];
  return Promise.all(sexos.map(uno => pedir(ruta, { causa, sexo: uno, desde, hasta })));
}

async function cargarPanel(panel) {
  const idPeticion = ++panel.ultimaPeticion;
  const esAntigua = () => idPeticion !== panel.ultimaPeticion;
  const { desde, hasta } = estado;
  let hayDatos = false;

  panel.aviso.hidden = true;
  panel.grafico.hidden = false;
  marcarCargando(panel, true);

  try {
    const respuestas = await pedirSeries(panel.ruta);
    if (esAntigua()) return;

    if (respuestas.some(respuesta => !respuesta.datos?.length)) {
      panel.respuestas = null;
      ocultarGrafico(panel);
      vaciarTarjetas(panel, "Sin datos en el rango elegido");
      mostrarAviso(panel.aviso, "No hay datos de esta causa en el periodo " + escribirRango(desde, hasta) + ".");
    } else {
      panel.resumir(respuestas);
      hayDatos = true;
      await plotlyListo;
      if (esAntigua()) return;
      if (!window.Plotly) throw new Error("No se pudo descargar la librería de gráficos.");
      await panel.dibujarGrafico(panel.grafico, respuestas);
      if (esAntigua()) return;
      panel.respuestas = respuestas;
      describirPanel(panel);
    }
  } catch (error) {
    if (esAntigua()) return;
    console.error(error);
    panel.respuestas = null;
    ocultarGrafico(panel);
    // Si lo que falla es solo el gráfico, las tarjetas conservan sus cifras
    if (!hayDatos) vaciarTarjetas(panel, "Dato no disponible");
    // Sin Plotly no basta con repetir la petición: hay que recargar la página para descargarlo
    const reintentar = () => window.Plotly ? cargarPanel(panel) : location.reload();
    mostrarAviso(panel.aviso, "No se pudo mostrar el gráfico. " + error.message, reintentar);
  }
  marcarCargando(panel, false);
}

// Redibuja lo que ya está en pantalla (cambio de tema o de tasa comparada)
function repintarGrafico(panel) {
  if (panel.respuestas) panel.dibujarGrafico(panel.grafico, panel.respuestas);
}

// ------------------------------------------------------------------
// Literatura: tarjetas de artículos
// ------------------------------------------------------------------

// "A; B; C" -> ["A", "B", "C"]. Admite null
function separar(texto) {
  return (texto ?? "").split(";").map(parte => parte.trim()).filter(Boolean);
}

function abreviarAutores(texto) {
  const autores = separar(texto);
  return autores.slice(0, 3).join(", ") + (autores.length > 3 ? " et al." : "");
}

// Familia de color de cada tipo de publicación de PubMed; el resto queda en gris
function claseDeTipo(tipo) {
  if (/review|meta-analysis/i.test(tipo)) return "chip chip-revision";
  if (/trial/i.test(tipo)) return "chip chip-ensayo";
  if (/editorial|comment|letter|news/i.test(tipo)) return "chip chip-opinion";
  return "chip";
}

// Primera fila: posición (solo en «relevantes»), año y tipos de publicación
function crearCabeceraArticulo(articulo, origen) {
  const fila = crear("div", "chips");
  if (origen === "relevancia") fila.append(crear("span", "chip chip-posicion", "#" + articulo.posicion));
  if (articulo.anio) fila.append(crear("span", "chip chip-anio", String(articulo.anio)));
  fila.append(...separar(articulo.tipo).map(tipo => crear("span", claseDeTipo(tipo), tipo)));
  return fila;
}

// Qué fecha es la que da la API, según fecha_origen
const ETIQUETAS_FECHA = {
  electronica: "Publicado en línea: ",
  revista: "Número de la revista: "
};

// Revista, fecha con su etiqueta (si la hay) y autores
function crearMeta({ revista, fecha, fecha_origen, autores }) {
  const meta = crear("div", "articulo-meta");
  if (revista) meta.append(crear("p", "articulo-revista", revista));
  if (fecha) meta.append(crear("p", "articulo-fecha", (ETIQUETAS_FECHA[fecha_origen] ?? "") + fecha));
  if (autores) meta.append(crear("p", "", abreviarAutores(autores)));
  return meta;
}

// Hasta 5 términos MeSH (el vocabulario con el que PubMed clasifica los artículos)
function crearMesh(mesh) {
  const lista = crear("ul", "chips");
  lista.setAttribute("aria-label", "Términos MeSH");
  lista.append(...separar(mesh).slice(0, 5).map(termino => crear("li", "chip chip-mesh", termino)));
  return lista;
}

function crearEnlacePubMed(pmid, idTitulo) {
  const enlace = crear("a", "boton boton-principal", "Abrir en PubMed");
  enlace.href = "https://pubmed.ncbi.nlm.nih.gov/" + encodeURIComponent(pmid) + "/";
  enlace.target = "_blank";
  enlace.rel = "noopener noreferrer";
  enlace.setAttribute("aria-describedby", idTitulo);
  enlace.append(crear("span", "solo-lector", " (se abre en una pestaña nueva)"), crearIcono("icono-abrir"));
  return enlace;
}

// Botón que despliega y recoge el abstract
function crearBotonResumen(resumen, idTitulo) {
  const boton = crear("button", "boton", "Ver resumen");
  boton.type = "button";
  boton.setAttribute("aria-expanded", "false");
  boton.setAttribute("aria-controls", resumen.id);
  boton.setAttribute("aria-describedby", idTitulo);
  boton.addEventListener("click", () => {
    resumen.hidden = !resumen.hidden;
    boton.setAttribute("aria-expanded", String(!resumen.hidden));
    boton.textContent = resumen.hidden ? "Ver resumen" : "Ocultar resumen";
  });
  return boton;
}

function crearArticulo(articulo, origen) {
  // El origen va en el id porque un mismo artículo puede salir en las dos pestañas
  const id = origen + "-" + articulo.pmid;
  const tarjeta = crear("li", "tarjeta articulo");
  const titulo = crear("h3", "", articulo.titulo);
  titulo.id = "titulo-" + id;
  titulo.lang = "en";
  tarjeta.append(crearCabeceraArticulo(articulo, origen), titulo, crearMeta(articulo));
  if (articulo.mesh) tarjeta.append(crearMesh(articulo.mesh));

  const acciones = crear("div", "articulo-acciones");
  tarjeta.append(acciones);
  if (articulo.abstract) {
    const resumen = crear("p", "articulo-resumen", articulo.abstract);
    resumen.id = "resumen-" + id;
    resumen.lang = "en";
    resumen.hidden = true;
    acciones.append(crearBotonResumen(resumen, titulo.id));
    tarjeta.append(resumen);
  }
  acciones.append(crearEnlacePubMed(articulo.pmid, titulo.id));
  return tarjeta;
}

function crearEsqueletoArticulo() {
  const tarjeta = crear("li", "tarjeta articulo-esqueleto");
  tarjeta.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 4; i++) tarjeta.append(crear("span", "esqueleto"));
  return tarjeta;
}

// ------------------------------------------------------------------
// Literatura: carga y pestañas
// ------------------------------------------------------------------
const pestanas = [...document.querySelectorAll('[role="tab"]')];
let literaturaVisible = false;

function origenActivo() {
  return pestanas.find(pestana => pestana.getAttribute("aria-selected") === "true").dataset.origen;
}

// Al cambiar de causa: fuera los artículos de la anterior, esqueletos mientras llegan los nuevos
function vaciarLiteratura() {
  for (const { dataset } of pestanas) {
    const panel = porId("panel-" + dataset.origen);
    delete panel.dataset.causa;
    panel.querySelector(".estado").textContent = "Cargando artículos…";
    panel.querySelector('[role="alert"]').hidden = true;
    panel.querySelector(".articulos").replaceChildren(...Array.from({ length: 4 }, crearEsqueletoArticulo));
  }
}

// Decide si hay que pedir artículos: solo con la sección a la vista y si la causa los tiene.
// Si el catálogo ha fallado no lo sabemos, así que en ese caso sí se pregunta a la API
function actualizarLiteratura() {
  const sinArticulos = catalogoCargado && !causas.get(estado.causa)?.tiene_literatura;
  const esperandoCatalogo = !catalogoCargado && porId("aviso-causas").hidden;
  porId("literatura-vacia").hidden = !sinArticulos;
  porId("literatura-contenido").hidden = sinArticulos;
  if (literaturaVisible && !sinArticulos && !esperandoCatalogo) cargarArticulos(origenActivo());
}

// Carga una pestaña ("relevancia" o "reciente") una vez por causa; si falla, se puede repetir
async function cargarArticulos(origen) {
  const { causa } = estado;
  const panel = porId("panel-" + origen);
  if (panel.dataset.causa === causa) return;   // ya cargada o en camino
  panel.dataset.causa = causa;

  const texto = panel.querySelector(".estado");
  const aviso = panel.querySelector('[role="alert"]');
  const lista = panel.querySelector(".articulos");
  aviso.hidden = true;

  try {
    const { datos, mensaje } = await pedir("/literatura", { causa, origen });
    if (panel.dataset.causa !== causa) return;   // el usuario ya ha cambiado de enfermedad
    lista.replaceChildren(...datos.map(articulo => crearArticulo(articulo, origen)));
    texto.textContent = datos.length ? datos.length + (datos.length === 1 ? " artículo" : " artículos") : "";
    if (!datos.length) mostrarAviso(aviso, mensaje);
  } catch (error) {
    if (panel.dataset.causa !== causa) return;
    console.error(error);
    delete panel.dataset.causa;
    lista.replaceChildren();
    texto.textContent = "";
    mostrarAviso(aviso, "No se pudieron cargar los artículos. " + error.message, () => cargarArticulos(origen));
  }
}

// Pestañas accesibles: solo la activa recibe el foco con Tab; entre ellas se usan las flechas
function activarPestana(activa) {
  for (const pestana of pestanas) {
    const seleccionada = pestana === activa;
    pestana.setAttribute("aria-selected", String(seleccionada));
    pestana.tabIndex = seleccionada ? 0 : -1;
    porId(pestana.getAttribute("aria-controls")).hidden = !seleccionada;
  }
  actualizarLiteratura();
}

function teclaEnPestana(evento) {
  const actual = pestanas.indexOf(evento.currentTarget);
  const destinos = {
    ArrowRight: (actual + 1) % pestanas.length,
    ArrowLeft: (actual - 1 + pestanas.length) % pestanas.length,
    Home: 0,
    End: pestanas.length - 1
  };
  if (!(evento.key in destinos)) return;
  evento.preventDefault();
  const destino = pestanas[destinos[evento.key]];
  destino.focus();
  activarPestana(destino);
}

// Avisa cuando la sección está a punto de verse (200 px antes) para pedir los artículos
function vigilarLiteratura() {
  new IntersectionObserver(([entrada]) => {
    literaturaVisible = entrada.isIntersecting;
    actualizarLiteratura();
  }, { rootMargin: "200px" }).observe(porId("literatura"));
}

// ------------------------------------------------------------------
// Navegación: resalta la sección que se está viendo
// ------------------------------------------------------------------
const secciones = [...document.querySelectorAll("[data-seccion]")];

function resaltarSeccion() {
  const linea = window.innerHeight * 0.4;
  const alFinal = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
  const actual = alFinal
    ? secciones.at(-1)
    : secciones.findLast(seccion => seccion.getBoundingClientRect().top <= linea) ?? secciones[0];
  for (const enlace of document.querySelectorAll(".navegacion a")) {
    if (enlace.hash !== "#" + actual.id) {
      enlace.removeAttribute("aria-current");
    } else if (!enlace.hasAttribute("aria-current")) {
      enlace.setAttribute("aria-current", "true");
      // En móviles estrechos los enlaces no caben: se desplaza la fila hasta el activo
      enlace.parentElement.scrollLeft = enlace.offsetLeft - enlace.parentElement.clientWidth / 2;
    }
  }
}

// ------------------------------------------------------------------
// Arranque
// ------------------------------------------------------------------
function conectarFiltros() {
  for (const id of ["desde", "hasta"]) {
    Object.assign(porId(id), { min: ANIO_MIN, max: ANIO_MAX });
    porId(id).addEventListener("input", moverDeslizador);
  }
  document.querySelectorAll('input[name="sexo"]').forEach(opcion => {
    opcion.addEventListener("change", () => cambiarFiltros({ sexo: opcion.value }));
  });
  document.querySelectorAll('input[name="medida"]').forEach(opcion => {
    opcion.addEventListener("change", () => {
      estado.medida = opcion.value;
      repintarGrafico(paneles[0]);
    });
  });
  porId("comparar").addEventListener("change", evento => cambiarFiltros({ comparar: evento.target.checked }));
  porId("filtros").addEventListener("submit", evento => evento.preventDefault());
  porId("boton-filtros").addEventListener("click", evento => {
    const abierto = porId("mas-filtros").classList.toggle("abierto");
    evento.currentTarget.setAttribute("aria-expanded", String(abierto));
  });
}

function iniciar() {
  conectarFiltros();
  prepararBuscador();
  prepararMapa();
  pestanas.forEach(pestana => {
    pestana.addEventListener("click", () => activarPestana(pestana));
    pestana.addEventListener("keydown", teclaEnPestana);
  });

  plotlyListo.then(() => { if (window.Plotly) traducirPlotly(); });
  // Si el sistema cambia entre modo claro y oscuro, se repintan los gráficos con los colores nuevos
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => paneles.forEach(repintarGrafico));

  // Botones atrás/adelante del navegador: se recupera la selección que tenía esa dirección
  window.addEventListener("popstate", () => {
    const anterior = leerEstadoDeURL();
    if (Object.keys(anterior).some(clave => anterior[clave] !== estado[clave])) cambiarFiltros(anterior);
  });

  window.addEventListener("scroll", () => requestAnimationFrame(resaltarSeccion), { passive: true });
  resaltarSeccion();

  vaciarLiteratura();
  cambiarFiltros(leerEstadoDeURL());
  cargarCausas();
  vigilarLiteratura();
}

iniciar();
